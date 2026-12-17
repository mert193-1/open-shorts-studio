@echo off
setlocal
cd /d "%~dp0"
title Open Shorts Studio - Windows Setup
echo ======================================================
echo              OPEN SHORTS STUDIO
echo                   WINDOWS SETUP
echo ======================================================
echo Installs for your Windows user. No subscription is required.
echo Location: "%LOCALAPPDATA%\OpenShortsStudio"
echo Existing uploaded media, saved projects and models are preserved.
echo Internet is needed to install missing dependencies.
echo.
choice /C YN /M "Install Open Shorts Studio"
if errorlevel 2 exit /b 0
call :refresh_path
call :find_python
if not errorlevel 1 goto python_ready
where winget >nul 2>nul || goto manual
winget install --id Python.Python.3.12 --exact --scope user --source winget
if errorlevel 1 goto failed
call :refresh_path
call :find_python
if errorlevel 1 goto restart
:python_ready
where ffmpeg >nul 2>nul && where ffprobe >nul 2>nul && goto media_ready
where winget >nul 2>nul || goto manual
winget install --id Gyan.FFmpeg --exact --scope user --source winget
if errorlevel 1 goto manual
call :refresh_path
where ffmpeg >nul 2>nul || goto restart
where ffprobe >nul 2>nul || goto restart
:media_ready
set "OPTIONAL="
echo.
echo Optional local models enable neural speech and speech recognition.
echo Engine packages use additional disk space; model weights are downloaded separately.
choice /C YN /M "Install optional Piper, Whisper and OpenCV engines"
if not errorlevel 2 set "OPTIONAL=--optional"
%PYTHON_CMD% install_windows.py %OPTIONAL%
if errorlevel 1 goto failed
echo.
choice /C YN /M "Launch Studio now"
if not errorlevel 2 start "" "%LOCALAPPDATA%\OpenShortsStudio\Launch_Studio.cmd"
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
:manual
echo Install Python 3.10+ and a full FFmpeg build with FFprobe manually.
echo Then reopen this installer. No subscription is required.
pause
exit /b 1
:restart
echo A dependency was installed but is not yet on PATH. Reopen the installer.
pause
exit /b 1
:failed
echo Installation failed. Existing successful versions and user data are retained.
pause
exit /b 1
