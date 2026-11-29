@echo off
setlocal
cd /d "%~dp0.."
python -m pip install pyinstaller
rem Build the windowed EXE and bundle the offline resources directory beside it.
pyinstaller --noconfirm --windowed --name DLLFixer --add-data "resources;resources" src\main.py
endlocal
