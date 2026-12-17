"""A release-readiness diagnostic that tests the actual local media toolchain."""
from __future__ import annotations
import importlib.util,platform,shutil,sys,tempfile,wave
from pathlib import Path
from .media import FFMPEG, FFPROBE, run, probe

GIB=1024**3
RESERVE=256*1024**2

def storage(path):
    path=Path(path)
    while not path.exists(): path=path.parent
    usage=shutil.disk_usage(path)
    return dict(free=usage.free,total=usage.total)

def require_space(path,bytes_needed):
    if storage(path)["free"]<bytes_needed+RESERVE:
        raise ValueError("Not enough free disk space. Move your workspace or free space before continuing.")

def check_system(data):
    checks=[]
    def add(label,level,detail):checks.append(dict(label=label,status=level,detail=detail))
    add("Python","pass" if sys.version_info>=(3,10) else "fail",platform.python_version())
    try:
        from PIL import Image
        image=Image.new("RGB",(8,8)); assert image.size==(8,8)
        add("Image processing","pass","Pillow available")
    except Exception:add("Image processing","fail","Install requirements.txt with your Studio Python environment.")
    ffmpeg=shutil.which(FFMPEG);ffprobe=shutil.which(FFPROBE)
    add("FFmpeg","pass" if ffmpeg else "fail","Media engine found." if ffmpeg else "Install FFmpeg and add it to PATH.")
    add("FFprobe","pass" if ffprobe else "fail","Inspection engine found." if ffprobe else "Install FFprobe with FFmpeg.")
    data=Path(data)
    try:
        data.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".oss-check-",dir=data) as tmp:
            tmp=Path(tmp)
            (tmp/"write-test").write_text("ok",encoding="utf-8")
            add("Workspace storage","pass","Workspace can be written.")
            if ffmpeg and ffprobe:
                try:
                    (tmp/"test.ass").write_text("[Script Info]\nScriptType: v4.00+\nPlayResX: 64\nPlayResY: 64\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: Default,Arial,12,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,2,2,2,1\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\nDialogue: 0,0:00:00.00,0:00:00.40,Default,,0,0,0,,Test\n",encoding="utf-8")
                    output=tmp/"test.mp4"
                    run([FFMPEG,"-y","-v","error","-f","lavfi","-i","color=c=black:s=64x64:r=25:d=0.4","-f","lavfi","-i","sine=frequency=440:duration=0.4","-vf","ass=test.ass","-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-c:a","aac","-shortest",output],cwd=tmp,timeout=25)
                    info=probe(output)
                    if not info["audio"] or info["width"]!=64: raise ValueError("Unexpected output")
                    add("Encode and caption test","pass","H.264, AAC, libass and FFprobe completed a real test export.")
                except Exception:add("Encode and caption test","fail","A real export failed. Use a full FFmpeg build with libx264, AAC and libass.")
        usage=storage(data);free=usage["free"]
        add("Free space","pass" if free>=2*GIB else "warn" if free>=RESERVE else "fail",f"{free/GIB:.2f} GiB free; long videos and clean masters need additional space.")
    except OSError:add("Workspace storage","fail","Choose a writable workspace directory.");usage={"free":None,"total":None}
    for label,module in [("Neural speech","piper_tts"),("Speech recognition","faster_whisper"),("Face tracking","cv2")]:
        if importlib.util.find_spec(module) is None:
            add(label,"optional","Optional engine not installed.");continue
        try:
            if module=="piper_tts":
                from piper_tts import PiperVoice,SynthesisConfig
                assert PiperVoice and SynthesisConfig
                detail="Piper imports successfully; install and audition a licensed voice model."
            elif module=="faster_whisper":
                from faster_whisper.audio import decode_audio
                with tempfile.TemporaryDirectory(prefix="oss-audio-check-") as tmp:
                    wav=Path(tmp)/"test.wav"
                    with wave.open(str(wav),"wb") as w:
                        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(bytes(3200))
                    audio=decode_audio(str(wav))
                    if len(audio)!=1600:raise ValueError("Audio decode returned unexpected sample count.")
                detail="Speech decoder passed a real WAV read; model inference requires a local model."
            else:
                import cv2
                if cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml").empty():raise ValueError("Face cascade missing.")
                detail="OpenCV and frontal-face cascade loaded; review actual framing."
            add(label,"pass",detail)
        except Exception:
            add(label,"warn","Optional engine import or decoder failed. Run optional AI setup to repair it.")
    return dict(ready=not any(c["status"]=="fail" for c in checks),checks=checks,storage=usage,platform=platform.system())
