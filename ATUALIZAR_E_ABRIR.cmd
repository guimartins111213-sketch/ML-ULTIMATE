@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
py -3 -B "%~dp0tools\iniciar_windows.py"
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
exit /b %rc%
