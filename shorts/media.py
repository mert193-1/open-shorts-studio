"""Local FFmpeg processing. No network calls or shell interpolation."""
from __future__ import annotations
import array, json, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from statistics import mean

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")
MAX_DURATION = 7200
FPS = 30

def run(args, cwd=None):
    p = subprocess.run([str(a) for a in args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf-8", "replace")[-1800:] or "Media processing failed.")
    return p.stdout

def probe(path):
    result = json.loads(run([FFPROBE,"-v","error","-show_format","-show_streams","-of","json",path]))
    streams = result["streams"]
    v = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition",{}).get("attached_pic")), None)
    duration = float(result["format"].get("duration", 0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Could not determine a valid media duration.")
    return dict(duration=duration,width=int(v["width"]) if v else 0,height=int(v["height"]) if v else 0, audio=any(s.get("codec_type")=="audio" for s in streams))

def sample_signals(path, info):
    # One tiny grayscale frame and 8 kHz mono per second. Bounded by media duration.
    raw = run([FFMPEG,"-v","error","-i",path,"-an","-vf","fps=1,scale=64:36,format=gray","-f","rawvideo","-pix_fmt","gray","-threads","1","pipe:1"])
    frames = [raw[i:i+2304] for i in range(0,len(raw)-2303,2304)]
    changes = [0.] + [sum(abs(x-y) for x,y in zip(a,b))/(2304*255) for a,b in zip(frames,frames[1:])]
    power = []
    if info["audio"]:
        pcm = run([FFMPEG,"-v","error","-i",path,"-vn","-ac","1","-ar","8000","-f","s16le","pipe:1"])
        data=array.array("h"); data.frombytes(pcm[:len(pcm)//2*2])
        if sys.byteorder != "little": data.byteswap()
        for i in range(0,len(data),8000):
            chunk = data[i:i+8000]
            rms = math.sqrt(sum(x*x for x in chunk)/max(1,len(chunk)))/32768
            power.append(rms)
    n = math.ceil(info["duration"])
    return (changes+[0.]*n)[:n], (power+[0.]*n)[:n]

def seconds(value):
    s=value.replace(",",".").split(":")
    if len(s)!=3: raise ValueError("Invalid subtitle time.")
    return int(s[0])*3600 + int(s[1])*60 + float(s[2])

def parse_subtitles(text):
    text=text.replace("\r","").lstrip("\ufeff")
    cues=[]
    for block in re.split(r"\n\s*\n",text):
        lines=block.splitlines()
        for i,line in enumerate(lines):
            if "-->" not in line: continue
            try:
                a,b = line.split("-->",1)
                start,end=seconds(a.strip()),seconds(b.strip().split()[0])
                body=re.sub(r"<[^>]*>", "", " ".join(lines[i+1:])).strip()
                if body and 0<=start<end and math.isfinite(end):
                    cues.append(dict(start=start,end=end,text=body[:700]))
            except (ValueError, IndexError): pass
            break
    return sorted(cues,key=lambda x:x["start"])

def transcribe_local(path, model_path, language=None):
    # Explicitly requires local model files; never implicitly downloads a model.
    model=Path(model_path).expanduser()
    if not model.is_dir(): raise ValueError("The Whisper model directory does not exist.")
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError("Install the optional faster-whisper package first.")
    engine=WhisperModel(str(model), device="cpu", compute_type="int8", local_files_only=True)
    segments, _ = engine.transcribe(str(path),language=language or None,vad_filter=True,word_timestamps=True)
    cues=[]
    for segment in segments:
        if not segment.text.strip(): continue
        words=[dict(start=w.start,end=w.end,text=w.word.strip()) for w in (segment.words or []) if w.start is not None and w.end is not None and w.end>w.start and w.word.strip()]
        if words:
            for i in range(0,len(words),5):
                group=words[i:i+5]
                cues.append(dict(start=group[0]["start"],end=group[-1]["end"],text=" ".join(w["text"] for w in group),words=group))
        else: cues.append(dict(start=segment.start,end=segment.end,text=segment.text.strip()))
    return cues

HOOK=re.compile(r"\b(why|what if|how|never|secret|imagine|wait|actually|because|surprising|did you know|but|here.s|neden|nasıl|peki|ama|düşün|ilginç|biliyor musun)\b",re.I)
def find_highlights(duration, changes, power, cues=None, length=30, limit=5, focus="", strategy="balanced"):
    """Rank non-overlapping candidates, not predictions of virality."""
    cues=sorted(cues or [],key=lambda c:c["start"])
    if strategy not in ("balanced","speech","visual"): raise ValueError("Unknown ranking mode.")
    focus_words=set(re.findall(r"[^\W_]+",str(focus).casefold()))-{ "the","a","and","of","ve","bir","ile"}
    width=min(max(15,int(length)),60,duration)
    last=max(0, duration-width)
    starts=set(float(x) for x in range(0,int(last)+1,max(3,int(width/4))))
    starts.add(last)
    starts.update(min(last,c["start"]) for c in cues if 0<=c["start"]<=last)
    candidates=[]
    baseline=sorted(power)[int(len(power)*.8)] if power else 0
    for start in sorted(starts):
        end=min(duration,start+width)
        matching=[c for c in cues if c["end"]>start and c["start"]<end]
        if matching:
            if abs(matching[0]["start"]-start)<2: start=max(0,matching[0]["start"])
            if abs(matching[-1]["end"]-end)<2.5: end=min(duration,matching[-1]["end"])
            matching=[c for c in cues if c["end"]>start and c["start"]<end]
        i,j=int(start),max(int(start)+1,math.ceil(end))
        p=power[i:j]; v=changes[i:j]
        active=mean(x>max(.007,baseline*.15) for x in p) if p else 0
        energy=min(1,mean(p)/max(.015,baseline)) if p else 0
        motion=min(1,mean(v)*7) if v else 0
        hook_text=" ".join(c["text"] for c in matching if c["start"]<start+7)
        speech=" ".join(c["text"] for c in matching)
        hook=float(bool(HOOK.search(hook_text)))
        continuity= min(1,sum(max(0,min(end,c["end"])-max(start,c["start"])) for c in matching)/max(1,end-start))
        complete=0.
        if matching:
            leading=matching[0]["start"]>=start-.15
            trailing=matching[-1]["end"]<=end+.15
            complete=(leading+trailing+bool(re.search(r"[.!?…]$",matching[-1]["text"].strip())))/3
        terms=set(re.findall(r"[^\W_]+",speech.casefold()))
        relevance=len(terms&focus_words)/max(1,len(focus_words)) if focus_words else 0
        if cues:
            weights={"balanced":(.31,.18,.15,.12,.07,.17),"speech":(.35,.2,.12,.04,.04,.25),"visual":(.22,.12,.08,.07,.34,.17)}[strategy]
            score=sum(x*y for x,y in zip(weights,(continuity,hook,active,energy,motion,complete)))
            if focus_words: score=.78*score+.22*relevance
        else:
            weights={"balanced":(.53,.25,.22),"speech":(.65,.25,.10),"visual":(.25,.15,.60)}[strategy]
            score=sum(x*y for x,y in zip(weights,(active,energy,motion)))
        reasons=[]
        if complete>=.66: reasons.append("Transcript boundaries are relatively complete")
        if focus_words and relevance: reasons.append("Matches your topic keywords")
        if hook: reasons.append("Attention-grabbing phrase near opening")
        if continuity>.55: reasons.append("Continuous transcript coverage")
        if active>.65: reasons.append("Strong audio activity")
        if energy>.55: reasons.append("Above-baseline audio energy")
        if motion>.25: reasons.append("Visual changes")
        if not reasons: reasons.append("Candidate needs manual review")
        candidates.append(dict(start=round(start,2),end=round(end,2),score=round(score*100),reasons=reasons, text=speech[:450], signals=dict(audio=round(active*100), visual=round(motion*100), transcript=round(continuity*100) if cues else None, completeness=round(complete*100) if cues else None, relevance=round(relevance*100) if cues and focus_words else None)))
    picked=[]
    for item in sorted(candidates,key=lambda c:(-c["score"],c["start"])):
        if any(max(0,min(item["end"],a["end"])-max(item["start"],a["start"]))>min(item["end"]-item["start"],a["end"]-a["start"])*.2 for a in picked): continue
        item_terms=set(re.findall(r"[^\W_]+",item["text"].casefold()))
        if len(item_terms)>=5 and any(len(item_terms&set(re.findall(r"[^\W_]+",a["text"].casefold())))/max(1,len(item_terms|set(re.findall(r"[^\W_]+",a["text"].casefold()))))>.8 for a in picked): continue
        picked.append(item)
        if len(picked)>=max(1,min(int(limit),12)): break
    return picked

def srt_stamp(t):
    ms=max(0,round(t*1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"

def write_srt(cues,path,start=0,end=1e12):
    lines=[]
    for c in cues:
        a,b=max(start,c["start"]),min(end,c["end"])
        if b<=a: continue
        # Keep subtitle source plain; strip markup and override sequences.
        body=re.sub(r"[{}<>]", "", c["text"]).replace("\n"," ").strip()
        lines.append(f"{len(lines)+1}\n{srt_stamp(a-start)} --> {srt_stamp(b-start)}\n{body}")
    Path(path).write_text("\n\n".join(lines)+"\n",encoding="utf-8")
    return bool(lines)

STYLE="FontName=DejaVu Sans,FontSize=16,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101A24,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=55,MarginL=15,MarginR=15"
def export_clip(source,out,start,end,layout="blur",cues=None,captions=True,caption_style="editorial"):
    meta=probe(source)
    if not (0<=start<end<=meta["duration"]+.1 and end-start<=180.1):
        raise ValueError("Invalid clip range; maximum clip length is 180 seconds.")
    tracked=0
    if layout=="face":
        from .reframe import face_path,crop_filter
        points,tracked=face_path(source,start,end)
        video=crop_filter(points)
    elif layout=="crop":
        video="[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1"
    elif layout=="fit":
        video="[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
    else:
        video="[0:v]split=2[bg][fg];[bg]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=12:2,scale=1080:1920[back];[fg]scale=1080:1920:force_original_aspect_ratio=decrease[front];[back][front]overlay=(W-w)/2:(H-h)/2,setsar=1"
    out=Path(out).resolve()
    with tempfile.TemporaryDirectory() as temp:
        if captions:
            from .finish import write_ass
            relative=[]
            for c in cues or []:
                a,b=max(start,c["start"]),min(end,c["end"])
                if b<=a: continue
                item=dict(start=a-start,end=b-start,text=c["text"])
                if c.get("words"):
                    item["words"]=[dict(start=max(start,w["start"])-start,end=min(end,w["end"])-start,text=w["text"]) for w in c["words"] if min(end,w["end"])>max(start,w["start"])]
                relative.append(item)
            if relative:
                write_ass(relative,Path(temp)/"captions.ass",caption_style=caption_style,opening=False,total=end-start)
                video+=",ass=captions.ass"
        run([FFMPEG,"-y","-v","error","-ss",str(start),"-i",Path(source).resolve(),"-t",str(end-start),"-filter_complex_threads","2","-filter_complex",video+"[v]","-map","[v]","-map","0:a?","-r",str(FPS),"-c:v","libx264","-threads","4","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",out],cwd=temp)

    return dict(face_detections=tracked,layout=layout)
