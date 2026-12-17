@echo off
setlocal
cd /d "%~dp0"
title Open Shorts Studio Setup
echo Open Shorts Studio - first-time setup
echo This installer checks Python and FFmpeg. Missing tools are installed through WinGet.
echo Optional speech and face models are not downloaded automatically.
choice /C YN /M "Continue with setup"
if errorlevel 2 exit /b 0

call :refresh_path
call :find_python
if not errorlevel 1 goto python_ready
where winget >nul 2>nul || goto no_winget
winget install --id Python.Python.3.12 --exact --source winget --scope user
if errorlevel 1 goto failed
call :refresh_path
call :find_python
if errorlevel 1 goto restart_shell
:python_ready
where ffmpeg >nul 2>nul && where ffprobe >nul 2>nul && goto ffmpeg_ready
where winget >nul 2>nul || goto no_winget
winget install --id Gyan.FFmpeg --exact --source winget
if errorlevel 1 goto failed
call :refresh_path
where ffmpeg >nul 2>nul || goto restart_shell
where ffprobe >nul 2>nul || goto restart_shell
:ffmpeg_ready
if not exist ".venv\Scripts\python.exe" (
  %PYTHON_CMD% -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Optional features: local Piper speech, Whisper word timing, and OpenCV face framing.
echo Installing the optional packages takes additional disk space and internet access.
choice /C YN /M "Install optional media engines now"
if errorlevel 2 goto launch
".venv\Scripts\python.exe" -m pip install -r requirements-ai.txt
if errorlevel 1 (
  echo Optional packages could not all be installed. Core Studio remains available.
  pause
)
:launch
".venv\Scripts\python.exe" app.py --check
if errorlevel 1 goto failed
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
exit /b 0

:refresh_path
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P;%PATH%"
set "PATH=%LOCALAPPDATA%\Microsoft\WinGet\Links;%LOCALAPPDATA%\Programs\Python\Python312;%PATH%"
exit /b 0

:find_python
set "PYTHON_CMD=python"
python -c "import sys; assert sys.version_info >= (3,10)" >nul 2>nul
if not errorlevel 1 exit /b 0
set "PYTHON_CMD=py -3.12"
py -3.12 -c "import sys" >nul 2>nul
exit /b %errorlevel%

:no_winget
echo WinGet was not found. Install Microsoft App Installer or install Python and FFmpeg manually.
pause
exit /b 1
:restart_shell
echo Setup installed a dependency but it is not on PATH yet. Reopen this installer.
pause
exit /b 1
:failed
echo Setup failed. See the message above. No model subscriptions were created.
pause
exit /b 1
