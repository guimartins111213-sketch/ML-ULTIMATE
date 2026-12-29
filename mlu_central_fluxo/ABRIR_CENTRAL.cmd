@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" -B "%~dp0central.py" --open
) else (
  py -3 -B "%~dp0central.py" --open
)
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  echo.
  echo Central bloqueada. Veja o motivo acima.
  pause
)
exit /b %rc%
