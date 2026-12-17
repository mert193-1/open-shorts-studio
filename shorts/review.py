"""Inspect actual exported media; warnings are editorial prompts, not platform certification."""
from __future__ import annotations
import json, math, re, zipfile
from fractions import Fraction
from pathlib import Path
from .media import FFMPEG, FFPROBE, run, parse_subtitles
from .cancel import check

def finite(value):
    try:
        n=float(value)
        return round(n,2) if math.isfinite(n) else None
    except (TypeError, ValueError): return None

def audio_metrics(log,duration):
    blocks=re.findall(r'\{\s*"input_i"[\s\S]*?\}',log)
    data=json.loads(blocks[-1]) if blocks else {}
    intervals=[]; start=None
    for match in re.finditer(r'silence_(start|end):\s*(-?\d+(?:\.\d+)?)',log):
        n=max(0,min(duration,float(match[2])))
        if match[1]=="start": start=n
        elif start is not None:
            if n>start: intervals.append([round(start,2),round(n,2)])
            start=None
    if start is not None and duration>start: intervals.append([round(start,2),round(duration,2)])
    return dict(lufs=finite(data.get("input_i")),peak_dbtp=finite(data.get("input_tp")),silence=intervals)

def caption_metrics(path,duration):
    if path is None or not path.is_file(): return dict(count=0,overlaps=0,outside=0,fast=0)
    cues=sorted(parse_subtitles(path.read_text(encoding="utf-8-sig",errors="replace")),key=lambda c:c["start"])
    end=0; overlaps=outside=fast=0
    for cue in cues:
        a,b=cue["start"],cue["end"]
        overlaps+=a<end-.02
        outside+=a<0 or b>duration+.10
        fast+=len(cue["text"].replace("\n"," "))/(max(.01,b-a))>22
        end=max(end,b)
    return dict(count=len(cues),overlaps=overlaps,outside=outside,fast=fast)

def inspect(video,subtitle,progress=lambda *a:None):
    video=Path(video); subtitle=Path(subtitle) if subtitle else None
    data=json.loads(run([FFPROBE,"-v","error","-show_format","-show_streams","-of","json",video],timeout=30))
    streams=data["streams"]; v=next((s for s in streams if s["codec_type"]=="video" and not s.get("disposition",{}).get("attached_pic")),None)
    if not v: raise ValueError("No playable video stream.")
    a=next((s for s in streams if s["codec_type"]=="audio"),None)
    d=finite(data["format"].get("duration"))
    if d is None or not 0<d<=181: raise ValueError("Review accepts exported videos up to 180 seconds.")
    try: fps=round(float(Fraction(v.get("avg_frame_rate","0"))),2)
    except (ValueError,ZeroDivisionError): fps=0
    width,height=int(v["width"]),int(v["height"])
    progress(15,"Decoding picture and detecting black intervals")
    log=run([FFMPEG,"-hide_banner","-nostats","-i",video,"-map","0:v:0","-an","-vf","scale=270:-2,blackdetect=d=1:pix_th=0.10:pic_th=0.98","-f","null","-"],timeout=300,capture_stderr=True).decode("utf-8","replace")
    black=[[round(float(x),2),round(float(y),2)] for x,y in re.findall(r'black_start:(\d+(?:\.\d+)?)\s+black_end:(\d+(?:\.\d+)?)',log)]
    audio=dict(lufs=None,peak_dbtp=None,silence=[])
    if a:
        progress(52,"Measuring integrated loudness and true peak")
        log=run([FFMPEG,"-hide_banner","-nostats","-i",video,"-map","0:a:0","-vn","-af","silencedetect=noise=-45dB:d=0.8,loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json","-f","null","-"],timeout=300,capture_stderr=True).decode("utf-8","replace")
        audio=audio_metrics(log,d)
    progress(80,"Checking subtitle timing and technical format")
    caption=caption_metrics(subtitle,d)
    checks=[]
    def add(label,passed,detail): checks.append(dict(label=label,status="pass" if passed else "review",detail=detail))
    add("Vertical frame",width*16==height*9 and width>=720,f"{width} × {height}; target 9:16 at 720p or higher.")
    add("Video format",v.get("codec_name")=="h264" and v.get("pix_fmt")=="yuv420p",f'{v.get("codec_name","unknown")} / {v.get("pix_fmt","unknown")}; target H.264 / yuv420p.')
    add("Frame rate",24<=fps<=60,f"{fps:g} fps; studio target 24–60 fps.")
    add("Duration",d<=180,f"{d:g} seconds; studio limit 180 seconds.")
    add("Audio stream",a is not None and a.get("codec_name")=="aac",f'{a.get("codec_name","unknown") if a else "No audio"}; studio target AAC.')
    lufs,peak=audio["lufs"],audio["peak_dbtp"]
    add("Integrated loudness",lufs is not None and -20<=lufs<=-12, f"{lufs:g} LUFS; studio range −20 to −12." if lufs is not None else "No finite loudness measurement; inspect silence or short audio.")
    add("True peak",peak is not None and peak<=-1, f"{peak:g} dBTP; studio goal ≤ −1." if peak is not None else "No finite true peak measurement.")
    add("Quiet intervals",bool(a) and not audio["silence"],f'{len(audio["silence"])} interval(s) below −45 dB for ≥0.8 seconds. A pause may be intentional.')
    add("Dark intervals",not black,f"{len(black)} near-black interval(s) lasting ≈1 second or more. Intentional fades may be fine.")
    add("Caption timing",bool(caption["count"]) and not (caption["overlaps"] or caption["outside"] or caption["fast"]),f'{caption["count"]} cues; {caption["overlaps"]} overlaps, {caption["outside"]} outside video, {caption["fast"]} above 22 characters/sec. Empty sidecar may be intentional.')
    return dict(schema=1,video=dict(width=width,height=height,fps=fps,codec=v.get("codec_name"),pixel_format=v.get("pix_fmt"),duration=d,bytes=video.stat().st_size,audio_codec=a.get("codec_name") if a else None),audio=audio,black_intervals=black,captions=caption,checks=checks,review_count=sum(c["status"]=="review" for c in checks),note="Studio targets, not platform requirements. Watch the whole export and review audible speech, rights, caption safe zones and editorial accuracy before publishing.")

def delivery(folder,video,subtitle,report):
    folder=Path(folder)
    (folder/"review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    with zipfile.ZipFile(folder/"delivery.zip","w",zipfile.ZIP_STORED) as z:
        for p,name in [(video,"short.mp4"),(subtitle,"short.srt"),(folder/"review.json","review.json")]:
            if p and Path(p).is_file():
                with Path(p).open("rb") as src,z.open(name,"w",force_zip64=True) as dst:
                    while True:
                        check(); chunk=src.read(1024*1024)
                        if not chunk: break
                        dst.write(chunk)
