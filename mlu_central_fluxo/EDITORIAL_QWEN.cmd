@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
if exist "%~dp0..\.venv\Scripts\python.exe" (
  "%~dp0..\.venv\Scripts\python.exe" -B "%~dp0qwen_editorial.py" %*
) else (
  py -3 -B "%~dp0qwen_editorial.py" %*
)
exit /b %errorlevel%
