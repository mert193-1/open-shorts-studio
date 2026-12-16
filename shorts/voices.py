"""Auditable offline voice catalog and synthesis; no hosted providers or keys."""
from __future__ import annotations
import importlib.util, json, math, os, re, shutil, subprocess, sys, tempfile
from functools import lru_cache
from pathlib import Path
from .media import FFMPEG, run, probe

# Profile names are descriptive labels for existing generic synthetic voices.
FLITE = {
    "slt": ("Clear Narrator", "English • feminine • clear, classic TTS"),
    "rms": ("Deep Documentary", "English • masculine • lower, measured"),
    "awb": ("Warm Storyteller", "English • masculine • Scottish accent"),
    "kal16": ("Studio Presenter", "English • masculine • 16 kHz classic TTS"),
    "kal": ("Classic Announcer", "English • masculine • compact synthetic voice"),
}
SAMPLE_TEXT="This is a voice preview. Adjust the pace to suit your own story."

@lru_cache(maxsize=1)
def flite_available():
    try:
        p=subprocess.run([FFMPEG,"-hide_banner","-f","lavfi","-i","flite=list_voices=1","-f","null","-"],capture_output=True,timeout=8)
        text=p.stderr.decode("utf-8","replace")
        return tuple(v for v in FLITE if re.search(r"\]\s+"+re.escape(v)+r"\s*(?:\n|$)",text))
    except (OSError,subprocess.TimeoutExpired):
        return ()

def piper_command():
    specified=os.environ.get("PIPER_EXECUTABLE")
    if specified:
        exe=shutil.which(specified)
        return [exe] if exe else None
    if importlib.util.find_spec("piper_tts"):
        return [sys.executable,"-m","piper_tts"]
    exe=shutil.which("piper")
    return [exe] if exe else None

def catalog(model_dir):
    installed=set(flite_available())
    voices=[dict(id=v,name=name,description=desc,engine="Flite",available=v in installed,language="en") for v,(name,desc) in FLITE.items()]
    espeak=shutil.which("espeak-ng") or shutil.which("espeak")
    for key,lang,name in [("espeak-en","en-us","English eSpeak"),("espeak-tr","tr","Turkish eSpeak")]:
        voices.append(dict(id=key,name=name,description="Classic offline speech",engine="eSpeak",available=bool(espeak),language=lang))
    if sys.platform=="win32":
        voices.append(dict(id="system",name="Windows default narrator",description="Uses your installed Windows speech voice",engine="System.Speech",available=bool(shutil.which("powershell")),language="system"))
    root=Path(model_dir).resolve()
    command=piper_command()
    piper=bool(command)
    python_api=bool(command and command[-1]=="piper_tts")
    if root.is_dir():
        for model in sorted(root.glob("*.onnx")):
            # Only paired, local models with safe identifiers; symlinks outside root are rejected.
            config=model.with_suffix(".onnx.json")
            if not config.is_file() or not re.fullmatch(r"[\w.-]{1,120}",model.stem) or root not in model.resolve().parents or root not in config.resolve().parents: continue
            try:
                data=json.loads(config.read_text(encoding="utf-8"))
                language=str(data.get("language",{}).get("code",model.stem.split("-")[0]))[:30]
                quality=str(data.get("audio",{}).get("quality","local"))[:30]
            except (OSError,ValueError,AttributeError): continue
            try: count=max(1,min(512,int(data.get("num_speakers",1))))
            except (TypeError,ValueError): count=1
            # Multi-speaker models expose distinct speaker IDs using Piper's Python API.
            speakers={v:str(k)[:60] for k,v in data.get("speaker_id_map",{}).items() if type(v) is int} if isinstance(data.get("speaker_id_map"),dict) else {}
            choices=range(count) if python_api and count>1 else [None]
            for speaker in choices:
                label="" if speaker is None else " · "+speakers.get(speaker,"Speaker "+str(speaker+1))
                ident="piper:"+model.stem+(f":{speaker}" if speaker is not None else "")
                voices.append(dict(id=ident,name=model.stem+label,description=f"{language} • {quality} • local neural model",language=language,engine="Piper",available=piper,model=model.stem,speaker=speaker))
    voices.append(dict(id="silent",name="No narration",description="Silent or imported sound track",engine="None",available=True,language=""))
    return voices

def choose_voice(voice,model_dir):
    item=next((v for v in catalog(model_dir) if v["id"]==voice),None)
    if not item: raise ValueError("Unknown voice. Refresh the voice library.")
    if not item["available"]: raise ValueError("This voice engine is not installed. Select an available voice.")
    return item

def sanitize_rate(rate):
    val=float(rate)
    if not math.isfinite(val) or not .8<=val<=1.25: raise ValueError("Narration speed must be between 0.8 and 1.25.")
    return val

def synthesize(text,out,voice="slt",rate=1.0,model_dir="data/voices",master=True):
    """Write WAV with the exact chosen voice or fail; never silently switch profiles."""
    text=str(text).strip()
    if not text or len(text)>2400: raise ValueError("Voice text must contain 1–2400 characters.")
    rate=sanitize_rate(rate)
    item=choose_voice(voice,model_dir)
    if voice=="silent": raise ValueError("Choose a narration voice to preview.")
    out=Path(out).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp); speech=tmp/"speech.txt"; speech.write_text(text,encoding="utf-8"); raw=tmp/"raw.wav"
        if item["engine"]=="Flite":
            run([FFMPEG,"-y","-v","error","-f","lavfi","-i",f"flite=textfile=speech.txt:voice={voice}","-ac","1",raw],cwd=tmp)
        elif item["engine"]=="eSpeak":
            exe=shutil.which("espeak-ng") or shutil.which("espeak")
            run([exe,"-v",item["language"],"-s","155","-w",raw,"-f",speech])
        elif item["engine"]=="Piper":
            model=Path(model_dir).resolve()/(item["model"]+".onnx")
            # Explicitly local binary and model. The traditional Piper CLI accepts UTF-8 on stdin.
            command=piper_command()
            if command[-1]=="piper_tts":
                # A separate local Python process keeps model execution bounded and supports speaker IDs.
                code=("import sys,wave; from piper_tts import PiperVoice,SynthesisConfig; "
                      "v=PiperVoice.load(sys.argv[1]); "
                      "f=wave.open(sys.argv[3],'wb'); "
                      "v.synthesize_wav(open(sys.argv[2],encoding='utf-8').read(),f,syn_config=SynthesisConfig(speaker_id=int(sys.argv[4]) if sys.argv[4] else None)); f.close()")
                args=[sys.executable,"-c",code,str(model),str(speech),str(raw),str(item["speaker"]) if item["speaker"] is not None else ""]
            else: args=[*command,"-m",str(model),"-f",str(raw)]
            p=subprocess.run(args,input=text.encode("utf-8")+b"\n",capture_output=True,timeout=180)
            if p.returncode: raise RuntimeError("Piper could not render the selected model: "+p.stderr.decode("utf-8","replace")[-350:])
        elif item["engine"]=="System.Speech":
            ps=tmp/"speak.ps1"
            ps.write_text("param($TextPath,$OutPath)\nAdd-Type -AssemblyName System.Speech\n$s=New-Object System.Speech.Synthesis.SpeechSynthesizer\n$s.SetOutputToWaveFile($OutPath)\n$s.Speak([IO.File]::ReadAllText($TextPath))\n$s.Dispose()\n",encoding="utf-8")
            run(["powershell","-NoProfile","-File",ps,speech,raw])
        else: raise RuntimeError("Unsupported voice engine.")
        if not raw.is_file(): raise RuntimeError("The voice engine did not create an audio file.")
        filters=[f"atempo={rate:.3f}"]
        if master: filters+=["highpass=f=65","acompressor=threshold=0.125:ratio=2.5:attack=12:release=140","loudnorm=I=-18:TP=-2:LRA=7","alimiter=limit=0.89"]
        run([FFMPEG,"-y","-v","error","-i",raw,"-af",",".join(filters),"-ar","48000","-ac","1","-c:a","pcm_s16le",out])
    return dict(voice=item["name"],engine=item["engine"],duration=probe(out)["duration"])
