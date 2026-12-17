"""Per-user Windows installer. No application data is copied into version folders."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, subprocess, sys, uuid
from pathlib import Path
from shorts import __version__

ROOT=Path(__file__).resolve().parent
PRODUCT="Open Shorts Studio"
ROOT_MARKER="OpenShortsStudio.installation"
PAYLOAD_ROOT=("app.py","requirements.txt","requirements-ai.txt","README.md","README_TR.md","LICENSE","ASSETS.md","SECURITY.md","CHANGELOG.md","studio.ico")
PAYLOAD_DIRS=("shorts","web")
BOOTSTRAP=("Install_Open_Shorts_Studio.cmd","install_windows.py")

def payload(source):
    paths=[Path(x) for x in PAYLOAD_ROOT if (source/x).is_file()]
    for folder in PAYLOAD_DIRS:
        for p in sorted((source/folder).rglob("*")):
            if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts and p.suffix in (".py",".html",".css",".js",".ico"):
                paths.append(p.relative_to(source))
    for name in ("app.py","requirements.txt","shorts/__init__.py","web/index.html","studio.ico"):
        if Path(name) not in paths:raise ValueError("Incomplete installer payload: "+name)
    return paths

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def manifest_files(source):
    return payload(source)+[Path(f) for f in BOOTSTRAP if (source/f).is_file()]

def verify_payload(source):
    paths=payload(source)
    manifest=source/"installer-manifest.json"
    if not manifest.is_file():raise ValueError("Installer manifest missing. Extract the complete Windows ZIP and launch it again.")
    record=json.loads(manifest.read_text(encoding="utf-8"))
    if record.get("version")!=__version__ or record.get("files")!={p.as_posix():digest(source/p) for p in manifest_files(source)}:raise ValueError("Installer files do not match the manifest. Download a fresh package.")
    return paths

def write_manifest(source):
    files={p.as_posix():digest(source/p) for p in manifest_files(source)}
    (source/"installer-manifest.json").write_text(json.dumps(dict(version=__version__,files=files),indent=2),encoding="utf-8")

def atomic_text(path,text):
    temp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    try:
        temp.write_text(text,encoding="utf-8",newline="\r\n")
        temp.replace(path)
    finally:temp.unlink(missing_ok=True)

def run_checked(args,**kw):
    subprocess.run([str(x) for x in args],check=True,**kw)

def launcher(version_folder):
    # Fixed relative path, generated from an internal version + random suffix.
    if not re.fullmatch(r"[0-9.]+-[0-9a-f]{8}",version_folder):raise ValueError("Invalid installation version.")
    return f'''@echo off
setlocal
title Open Shorts Studio
cd /d "%~dp0"
set "SHORTS_STUDIO_DATA=%~dp0data"
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')+';'+[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P;%PATH%"
set "PATH=%LOCALAPPDATA%\\Microsoft\\WinGet\\Links;%PATH%"
pushd "%~dp0versions\\{version_folder}"
".venv\\Scripts\\python.exe" app.py
if errorlevel 1 (
  echo.
  echo Studio could not start. If already running, return to its browser tab.
  echo Otherwise, reopen the original installer to repair this version.
  pause
)
popd
'''

def ai_setup(version_folder):
    if not re.fullmatch(r"[0-9.]+-[0-9a-f]{8}",version_folder):raise ValueError("Invalid installation version.")
    return rf'''@echo off
setlocal
title Open Shorts Studio - Optional AI Engines
cd /d "%~dp0"
echo Close Studio before installing or updating the optional engines.
echo Packages are free; model weights are installed separately in Studio.
choice /C YN /M "Install or repair optional Piper, Whisper and OpenCV"
if errorlevel 2 exit /b 0
set "SHORTS_STUDIO_DATA=%~dp0data"
pushd "%~dp0versions\{version_folder}"
".venv\Scripts\python.exe" -m pip install -r requirements-ai.txt
if errorlevel 1 (
  echo AI engine setup failed. Core Studio remains available.
  popd
  pause
  exit /b 1
)
".venv\Scripts\python.exe" app.py --check
if errorlevel 1 (
  echo Core readiness check failed. Review the report above.
  popd
  pause
  exit /b 1
)
popd
echo Setup complete. Reopen Studio, then select licensed voices and speech models.
pause
'''

def shortcut(root,target,icon):
    # Let Windows resolve the actual Start Menu path (including redirected folders).
    env={**os.environ,"OSS_TARGET":str(target),"OSS_ICON":str(icon),"OSS_ROOT":str(root)}
    script="$w=New-Object -ComObject WScript.Shell; $p=[Environment]::GetFolderPath('Programs'); if (!$p) { throw 'Start Menu unavailable' }; $s=$w.CreateShortcut((Join-Path $p 'Open Shorts Studio.lnk')); $s.TargetPath=$env:OSS_TARGET; $s.WorkingDirectory=$env:OSS_ROOT; $s.IconLocation=$env:OSS_ICON; $s.Description='Local video creation and highlight discovery'; $s.Save()"
    run_checked(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],env=env)

def uninstaller():
    # Data and models are deliberately never removed by this script.
    return r'''@echo off
setlocal
cd /d "%~dp0"
title Uninstall Open Shorts Studio
if not exist "OpenShortsStudio.installation" exit /b 1
echo Close all Studio windows and terminals before uninstalling.
echo Projects, original media, models and exports in "%~dp0data" will be kept.
choice /C YN /M "Remove application versions and Start Menu shortcut"
if errorlevel 2 exit /b 0
powershell -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $root=(Get-Location).Path; $p=Join-Path ([Environment]::GetFolderPath('Programs')) 'Open Shorts Studio.lnk'; if(Test-Path -LiteralPath (Join-Path $root 'versions')){Remove-Item -LiteralPath (Join-Path $root 'versions') -Recurse -Force}; if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Force}; foreach($f in @('Launch_Studio.cmd','Setup_AI_Engines.cmd','studio.ico','OpenShortsStudio.installation')){ $x=Join-Path $root $f; if(Test-Path -LiteralPath $x){Remove-Item -LiteralPath $x -Force} };"
if errorlevel 1 (
 echo Some files could not be removed. Close Studio and retry. Data was not targeted.
 pause
 exit /b 1
)
echo Studio removed. Your data folder has been preserved.
pause
'''

def install(source,root,optional=False,runner=run_checked,create_shortcut=shortcut):
    source=Path(source).resolve();root=Path(root).resolve()
    paths=verify_payload(source)
    root.mkdir(parents=True,exist_ok=True)
    marker=root/ROOT_MARKER
    if not marker.exists() and any(root.iterdir()):
        # An uninstalled Studio may retain data; reject any unrelated contents.
        if any(p.name not in ("data","Uninstall_Studio.cmd") for p in root.iterdir()):raise ValueError("Installation directory contains unrelated files.")
    if root.exists() and marker.exists() and marker.read_text(encoding="utf-8").strip()!=PRODUCT:
        raise ValueError("The existing installation marker is invalid.")
    atomic_text(marker,PRODUCT+"\n")
    version=__version__+"-"+uuid.uuid4().hex[:8]
    dest=root/"versions"/version;dest.mkdir(parents=True)
    data=root/"data";data.mkdir(exist_ok=True)
    env={**os.environ,"SHORTS_STUDIO_DATA":str(data)}
    helper=root/"Setup_AI_Engines.cmd"
    previous_helper=helper.read_bytes() if helper.is_file() else None
    helper_changed=False
    try:
        for p in paths:
            target=dest/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source/p,target)
        print("Creating isolated Python environment…",flush=True)
        runner([sys.executable,"-m","venv",dest/".venv"],cwd=dest,env=env)
        python=dest/".venv"/"Scripts"/"python.exe"
        runner([python,"-m","pip","install","-r",dest/"requirements.txt"],cwd=dest,env=env)
        if optional:
            try:runner([python,"-m","pip","install","-r",dest/"requirements-ai.txt"],cwd=dest,env=env)
            except subprocess.CalledProcessError:print("Optional engines did not all install; core setup will continue.",flush=True)
        print("Testing an actual captioned MP4 and workspace storage…",flush=True)
        runner([python,dest/"app.py","--check"],cwd=dest,env=env)
        # Switch the stable launcher only after the new version passes the real self-test.
        shutil.copy2(dest/"studio.ico",root/"studio.ico")
        atomic_text(root/"Uninstall_Studio.cmd",uninstaller())
        atomic_text(helper,ai_setup(version));helper_changed=True
        atomic_text(root/"Launch_Studio.cmd",launcher(version))
    except BaseException:
        if helper_changed:
            if previous_helper is None: helper.unlink(missing_ok=True)
            else: atomic_text(helper,previous_helper.decode("utf-8").replace("\r\n","\n"))
        shutil.rmtree(dest,ignore_errors=True)
        raise
    if create_shortcut:
        try:create_shortcut(root,root/"Launch_Studio.cmd",root/"studio.ico")
        except Exception:print("Start Menu shortcut could not be created. Use Launch_Studio.cmd in the installed folder.",flush=True)
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--optional",action="store_true");p.add_argument("--manifest",action="store_true");args=p.parse_args()
    if args.manifest:write_manifest(ROOT);return
    if os.name!="nt":raise SystemExit("This installer is for Windows. Use the source setup on macOS/Linux.")
    local=os.environ.get("LOCALAPPDATA")
    if not local:raise SystemExit("LOCALAPPDATA is unavailable.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):raise SystemExit("FFmpeg and FFprobe must be on PATH.")
    root=Path(local)/"OpenShortsStudio"
    try:install(ROOT,root,args.optional)
    except Exception as error:raise SystemExit("Installation did not complete: "+str(error))
    print("\nInstallation finished. Open Open Shorts Studio from the Start Menu.\nInstalled folder: "+str(root)+"\nYour project data and previous versions remain intact.")
if __name__=="__main__":main()
