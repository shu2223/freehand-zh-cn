@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Patch.ps1" -Action Install %*
set "rc=%errorlevel%"
echo.
pause
exit /b %rc%
