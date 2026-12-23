@echo off
setlocal

if not exist "%~dp0.venv\Scripts\pythonw.exe" (
    echo The app's Python environment is missing. See README.md for setup.
    pause
    exit /b 1
)

start "" /d "%~dp0." "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app.py" %*
