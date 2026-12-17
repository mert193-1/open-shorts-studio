@echo off
setlocal
cd /d "%~dp0"
title Open Shorts Studio
if not exist ".venv\Scripts\python.exe" (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P;%PATH%"
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
".venv\Scripts\python.exe" app.py --check
if errorlevel 1 goto failed
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Studio could not start. Run setup_windows.bat to repair missing dependencies.
pause
exit /b 1
