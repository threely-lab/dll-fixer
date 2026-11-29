@echo off
setlocal
cd /d "%~dp0.."
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name DLLFixer src\main.py
endlocal
