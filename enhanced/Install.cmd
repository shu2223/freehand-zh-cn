@echo off
setlocal
set "DEST=%LOCALAPPDATA%\Freehand-Exec\app"
where git >nul 2>&1 || goto missing
where uv >nul 2>&1 || goto missing
echo Building Freehand Enhanced from a pinned Microsoft FreeHand commit and the local patches.
echo A separate profile in %%USERPROFILE%%\.freehand-exec will be used. No sign-in will be copied.
uv run --no-project --python 3.11 python -I "%~dp0prepare.py" "%DEST%" --install
if errorlevel 1 goto failed
echo Installed in "%DEST%". Start with start-desktop.cmd there, or use the existing Freehand icons.
choice /C YN /M "Back up and switch current-user Freehand desktop and Start menu shortcuts to Enhanced"
if not "%errorlevel%"=="1" goto done
powershell.exe -NoProfile -NonInteractive -File "%DEST%\scripts\desktop-shortcuts.ps1"
if errorlevel 1 goto failed
:done
pause
exit /b 0
:missing
echo Install Git for Windows and uv first. See enhanced\README.md.
:failed
echo Setup did not finish. Review the error above. No existing source directory is overwritten.
pause
exit /b 1
