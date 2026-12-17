@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1
if errorlevel 1 (
  echo Please install uv first. See README.md.
  pause
  exit /b 1
)
uv run --locked python main.py
set "result=%errorlevel%"
if "%result%"=="0" start "" "%~dp0output"
pause
exit /b %result%
