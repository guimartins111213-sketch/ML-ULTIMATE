@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" -B "%~dp0importar.py" %*
) else (
  py -3 -B "%~dp0importar.py" %*
)
set "rc=%errorlevel%"
echo.
pause
exit /b %rc%
