@echo off
setlocal
set "FREEHAND_HOME=%USERPROFILE%\.freehand-exec"
set "FREEHAND_SESSION="
set "FREEHAND_BIN=%~dp0dist\runtime\Scripts\freehand.exe"
if not exist "%FREEHAND_BIN%" exit /b 2
"%FREEHAND_BIN%" %*
