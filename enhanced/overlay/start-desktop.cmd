@echo off
setlocal
set "FREEHAND_HOME=%USERPROFILE%\.freehand-exec"
set "FREEHAND_SESSION="
set "FREEHAND_BIN=%~dp0dist\runtime\Scripts\freehand.exe"
if not exist "%FREEHAND_BIN%" exit /b 2
start "" "%LOCALAPPDATA%\Programs\freehand-desktop\Freehand.exe" --user-data-dir="%FREEHAND_HOME%\electron"
