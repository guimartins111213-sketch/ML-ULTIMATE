@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" -B "%~dp0central.py" --beta-check
) else (
  py -3 -B "%~dp0central.py" --beta-check
)
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  echo.
  echo Confira as pendencias acima. Nenhuma partida foi processada.
)
pause
exit /b %rc%
