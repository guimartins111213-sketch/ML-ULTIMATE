@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher nao encontrado. Repare a instalacao do Python 3.11.
  pause
  exit /b 2
)
py -3 -B "%~dp0tools\iniciar_windows.py" %*
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
exit /b %rc%
