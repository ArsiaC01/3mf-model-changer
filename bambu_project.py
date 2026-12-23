"""Read Bambu Studio settings and safely write model copies."""

import json
import tempfile
from contextlib import contextmanager
from pathlib import Path


PROJECT_SETTINGS = "Metadata/project_settings.config"


def read_settings(archive):
    if archive.namelist().count(PROJECT_SETTINGS) != 1:
        raise ValueError("Choose a Bambu Studio project with one project settings entry.")
    settings = json.loads(archive.read(PROJECT_SETTINGS).decode("utf-8-sig"))
    if not isinstance(settings, dict):
        raise ValueError("The Bambu Studio project settings are invalid.")
    return settings


@contextmanager
def output_archive(source, destination):
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or (
        destination.exists() and source.samefile(destination)
    ):
        raise ValueError("Choose a different path to keep the original project.")
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temporary:
        temp_path = Path(temporary.name)
    try:
        yield temp_path
        temp_path.replace(destination)
    finally:
        temp_path.unlink(missing_ok=True)
