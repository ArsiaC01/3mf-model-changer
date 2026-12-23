"""Export Bambu Studio's painted whole faces as standard 3MF model colours."""

import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from bambu_project import output_archive, read_settings


CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
MATERIAL = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
PRODUCTION = "http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
MODEL_PATH = "3D/3dmodel.model"

# Bambu stores whole-face paint as a filament slot code. Other codes
# describe subdivided faces, which need a mesh subdivision pass to export.
PAINT_SLOTS = {
    code: index for index, code in enumerate(
        ["4", "8", *(f"{i:X}C" for i in range(15)), *(f"{i:X}FC" for i in range(15))]
    )
}

CONTENT_TYPES = b"""<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>"""
RELATIONSHIPS = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rel-1" Target="/3D/3dmodel.model"
    Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>"""


def attributes(element, *keys):
    return {key: element.attrib[key] for key in keys if key in element.attrib}


def filament_slot(element, fallback):
    metadata = element.find('metadata[@key="extruder"]')
    if metadata is not None:
        value = int(metadata.get("value", "0"))
        if value > 0:
            return value - 1
    return fallback


class ModelExport:
    def __init__(self, source, palette):
        self.source = source
        self.palette = palette
        self.objects = {}
        self.converted = {}
        self.next_id = 2

        original = ET.fromstring(source.read(MODEL_PATH))
        self.model = ET.Element("model", {"xmlns": CORE, "xmlns:m": MATERIAL,
                                         "unit": original.get("unit", "millimeter"), "requiredextensions": "m"})
        title = original.find('{*}metadata[@name="Title"]')
        if title is not None:
            ET.SubElement(self.model, "metadata", name="Title").text = title.text
        self.resources = ET.SubElement(self.model, "resources")
        group = ET.SubElement(self.resources, "m:colorgroup", id="1")
        for color in palette:
            ET.SubElement(group, "m:color", color=color)

        config_path = "Metadata/model_settings.config"
        config = ET.fromstring(source.read(config_path)) if config_path in source.namelist() else ET.Element("config")
        settings = {obj.get("id"): obj for obj in config.findall("object")}
        build = ET.SubElement(self.model, "build")
        for item in original.findall("{*}build/{*}item"):
            object_id = item.attrib["objectid"]
            config_object = settings.get(object_id, ET.Element("object"))
            parts = {part.get("id"): part for part in config_object.findall("part")}
            slot = filament_slot(config_object, 0)
            new_id = self.add_object(MODEL_PATH, object_id, slot, parts, ())
            if new_id is not None:
                ET.SubElement(build, "item", objectid=new_id, **attributes(item, "transform", "printable"))
        if not len(build):
            raise ValueError("No model geometry was found in the project.")

    def add_object(self, path, object_id, slot, parts, parents):
        # Part settings are scoped to one original build object.
        key = (path, object_id)
        cache_key = (key, slot, tuple(parts.items()))
        if cache_key in self.converted:
            return self.converted[cache_key]
        if key in parents:
            raise ValueError("The project contains a circular model component reference.")
        if path not in self.objects:
            root = ET.fromstring(self.source.read(path))
            self.objects[path] = {obj.attrib["id"]: obj for obj in root.findall("{*}resources/{*}object")}
        original = self.objects[path][object_id]
        part = parts.get(object_id)
        if part is not None:
            if part.get("subtype", "normal_part") != "normal_part":
                return None
            slot = filament_slot(part, slot)

        mesh = original.find("{*}mesh")
        components = original.findall("{*}components/{*}component")
        if mesh is None and not components:
            return None
        obj = ET.Element("object", type="model", **attributes(original, "name"))
        if mesh is None:
            children = ET.SubElement(obj, "components")
            for component in components:
                reference = component.get(f"{{{PRODUCTION}}}path")
                component_path = path
                if reference:
                    component_path = (
                        reference.lstrip("/") if reference.startswith("/")
                        else posixpath.normpath(posixpath.join(posixpath.dirname(path), reference))
                    )
                target = self.add_object(component_path, component.attrib["objectid"], slot, parts, (*parents, key))
                if target is not None:
                    ET.SubElement(children, "component", objectid=target, **attributes(component, "transform"))
            if not len(children):
                return None
        else:
            self.add_mesh(obj, mesh, slot)
        new_id = str(self.next_id)
        self.next_id += 1
        obj.set("id", new_id)
        self.resources.append(obj)
        self.converted[cache_key] = new_id
        return new_id

    def add_mesh(self, obj, original, slot):
        obj.set("pid", "1")
        obj.set("pindex", str(slot))
        mesh = ET.SubElement(obj, "mesh")
        vertices = ET.SubElement(mesh, "vertices")
        for vertex in original.findall("{*}vertices/{*}vertex"):
            ET.SubElement(vertices, "vertex", **attributes(vertex, "x", "y", "z"))
        triangles = ET.SubElement(mesh, "triangles")
        for triangle in original.findall("{*}triangles/{*}triangle"):
            code = triangle.get("paint_color") or triangle.get("mmu_segmentation")
            if code and code not in PAINT_SLOTS:
                raise ValueError("This model has paint that crosses individual mesh faces. Export supports whole-face paint.")
            index = PAINT_SLOTS[code] if code else slot
            if not 0 <= index < len(self.palette):
                raise ValueError("A painted face refers to a missing filament slot.")
            colour = str(index)
            ET.SubElement(triangles, "triangle", **attributes(triangle, "v1", "v2", "v3"),
                          pid="1", p1=colour, p2=colour, p3=colour)


def export_standard_3mf(source, destination):
    with ZipFile(source) as archive:
        palette = read_settings(archive).get("filament_colour")
        if not isinstance(palette, list) or not palette or not all(
            isinstance(color, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", color) for color in palette
        ):
            raise ValueError("The project does not contain a valid filament colour palette.")
        try:
            export = ModelExport(archive, palette)
        except (KeyError, ET.ParseError) as error:
            raise ValueError("The project is missing a model resource or contains invalid model XML.") from error
    with output_archive(source, destination) as temporary:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", CONTENT_TYPES)
            archive.writestr("_rels/.rels", RELATIONSHIPS)
            archive.writestr(MODEL_PATH, ET.tostring(export.model, encoding="utf-8", xml_declaration=True))
