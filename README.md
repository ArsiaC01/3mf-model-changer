# 3MF Model Exporter

A small PyQt5 app that turns a Bambu Studio project into a standard 3MF model with geometry and colors. The copy omits Bambu-specific metadata, printer and slicing settings, and toolpaths.

## Set up and run from source on Windows

Install 64-bit [Python 3.14](https://www.python.org/downloads/windows/) with the Windows Python launcher (`py`). Open PowerShell in the project folder, then create a virtual environment and install the app's dependencies.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Double-click `Launch.bat` or run the app from PowerShell.

```powershell
.\.venv\Scripts\python.exe app.py
```

## Build a single Windows executable

Run these commands on Windows from the project folder after completing the setup above.

```powershell
.\.venv\Scripts\python.exe -m pip install PyInstaller
.\.venv\Scripts\python.exe -m PyInstaller --clean --onefile --windowed --name 3MFModelExporter app.py
```

Open `dist\3MFModelExporter.exe` and try the export steps below with a Bambu Studio project. That single file bundles Python and the app's dependencies. You can run it on another compatible Windows PC without installing Python or PyQt5. See the [PyInstaller packaging guide](https://pyinstaller.org/en/stable/operating-mode.html) for details on the bundle.

If the executable closes immediately, rebuild with `--console` in place of `--windowed` and run `.\dist\3MFModelExporter.exe` from PowerShell to see startup errors.

## Export a model

1. Choose **Open project** and select a Bambu Studio `.3mf`.
2. Choose **Export standard 3MF** and save a new file.
3. Import the copy into your slicer. In Bambu Studio, a multicolor import can open **Simplify Colors**. Choose **Next** to reach **Filament Matching**.

The exporter supports whole-face paint and colored parts. It shows an error for paint that subdivides a mesh face.
