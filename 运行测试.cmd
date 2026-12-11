@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if exist "%~dp0.venv\Scripts\python.exe" goto launch
echo Python environment is missing. Run the setup CMD in this folder first.
pause
exit /b 1
:launch
"%~dp0.venv\Scripts\python.exe" -X utf8 -m unittest discover -s "%~dp0tests" -v
set "RUN_EXIT=%errorlevel%"
pause
exit /b %RUN_EXIT%
