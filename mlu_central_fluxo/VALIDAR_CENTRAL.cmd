@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" -B "%~dp0central.py" --beta-check
) else (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Python nao encontrado. Repare a .venv do laboratorio ou Python 3.11.
    pause
    exit /b 2
  )
  py -3 -B "%~dp0central.py" --beta-check
)
set "rc=%errorlevel%"
if not "%rc%"=="0" (
  echo.
  echo Confira as pendencias acima. Nenhuma partida foi processada.
)
pause
exit /b %rc%
