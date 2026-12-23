@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Patch.ps1" -Action Restore %*
set "rc=%errorlevel%"
echo.
pause
exit /b %rc%
