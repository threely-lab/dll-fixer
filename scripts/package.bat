@echo off
REM Build the Tauri 2 desktop bundle on Windows.
REM Prerequisites: Node 22, Rust stable, WebView2 runtime on the target machine.
cd /d "%~dp0\..\app"
call npm install
call npm run tauri build
echo.
echo Installers are under app\src-tauri\target\release\bundle\
