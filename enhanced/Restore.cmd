@echo off
setlocal
set "SCRIPT=%LOCALAPPDATA%\Freehand-Exec\app\scripts\desktop-shortcuts.ps1"
if not exist "%SCRIPT%" goto missing
powershell.exe -NoProfile -NonInteractive -File "%SCRIPT%" -Restore
if errorlevel 1 goto failed
echo Finished. Enhanced files, settings and conversations were kept.
pause
exit /b 0
:missing
echo Cannot find the enhanced installation. See enhanced\README.md for manual restore.
:failed
pause
exit /b 1
