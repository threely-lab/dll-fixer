@echo off
REM Run the Tauri app in development mode.
cd /d "%~dp0\..\app"
call npm install
call npm run tauri dev
