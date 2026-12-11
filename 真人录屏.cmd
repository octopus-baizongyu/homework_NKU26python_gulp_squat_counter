@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if exist "%~dp0.venv\Scripts\pythonw.exe" goto launch
echo Python environment is missing. Run the setup CMD in this folder first.
pause
exit /b 1
:launch
start "" "%~dp0.venv\Scripts\pythonw.exe" -X utf8 "%~dp0tools\record_window.py"
exit /b %errorlevel%
