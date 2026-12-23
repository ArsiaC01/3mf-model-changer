"""Convert Bambu Studio projects to standard 3MF models."""

import sys
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from bambu_project import read_settings
from filament_import import export_standard_3mf


class Editor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3MF Model Exporter")
        self.setMinimumWidth(460)
        self.source = None

        self.filename = QLabel("No project open")
        self.filename.setWordWrap(True)
        self.filename.setTextFormat(Qt.PlainText)
        open_button = QPushButton("&Open project…")
        open_button.clicked.connect(self.choose_project)
        source_row = QHBoxLayout()
        source_row.addWidget(self.filename, 1)
        source_row.addWidget(open_button)

        self.status = QLabel("Open a Bambu Studio project to export its geometry and colors as a standard 3MF.")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        self.export_button = QPushButton("&Export standard 3MF…")
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export_model)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)
        layout.addLayout(source_row)
        layout.addWidget(self.status)
        layout.addWidget(self.export_button, alignment=Qt.AlignRight)

    def choose_project(self):
        start = str(self.source.parent) if self.source else str(Path.cwd())
        filename, _ = QFileDialog.getOpenFileName(self, "Open a Bambu Studio project", start, "3MF projects (*.3mf)")
        if filename:
            self.open_project(filename)

    def open_project(self, filename):
        try:
            with ZipFile(filename) as archive:
                read_settings(archive)
        except (BadZipFile, OSError, RuntimeError, ValueError) as error:
            QMessageBox.warning(self, "Could not open project", str(error))
            return
        self.source = Path(filename)
        self.filename.setText(self.source.name)
        self.filename.setToolTip(str(self.source))
        self.export_button.setEnabled(True)
        self.status.setText("Export a model-only copy with the project settings and toolpaths removed.")

    def export_model(self):
        suggested = self.source.with_name(f"{self.source.stem}_Standard.3mf")
        filename, _ = QFileDialog.getSaveFileName(self, "Export standard 3MF", str(suggested), "3MF files (*.3mf)")
        if not filename:
            return
        destination = Path(filename)
        if destination.suffix.lower() != ".3mf":
            destination = Path(f"{destination}.3mf")
            if destination.exists():
                QMessageBox.warning(self, "File exists", "Choose a different filename or include the .3mf extension to confirm replacement.")
                return
        try:
            export_standard_3mf(self.source, destination)
        except (BadZipFile, OSError, RuntimeError, ValueError) as error:
            QMessageBox.warning(self, "Could not export model", str(error))
            return
        self.status.setText(f"Saved {destination.name}.")


def main():
    application = QApplication(sys.argv[:1])
    editor = Editor()
    editor.show()
    if len(sys.argv) > 1:
        editor.open_project(sys.argv[1])
    return application.exec_()


if __name__ == "__main__":
    sys.exit(main())
