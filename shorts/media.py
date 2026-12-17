"""Local FFmpeg processing. No network calls or shell interpolation."""
from __future__ import annotations
import array, json, math, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from statistics import mean
from .cancel import check, requested, JobCancelled

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")
MAX_DURATION = 7200
FPS = 30

def stop_process(process):
    if process.poll() is None:
        process.terminate()
        try: process.wait(timeout=2)
        except subprocess.TimeoutExpired: process.kill();process.wait()

def run(args,cwd=None,input_data=None,timeout=None,capture_stderr=False):
    check()
    deadline=time.monotonic()+timeout if timeout else None
    with subprocess.Popen([str(a) for a in args],cwd=cwd,stdin=subprocess.PIPE if input_data is not None else None,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        try:
            pending=input_data
            while True:
                check()
                if deadline and time.monotonic()>=deadline: raise RuntimeError("Local processing timed out.")
                try: stdout,stderr=p.communicate(input=pending,timeout=.25);break
                except subprocess.TimeoutExpired: pending=None;continue
        except BaseException:
            stop_process(p)
            raise
        check()
        if p.returncode: raise RuntimeError(stderr.decode("utf-8","replace")[-1800:] or "Media processing failed.")
        return stderr if capture_stderr else stdout

def probe(path, *, uploaded=False):
    # Uploaded files may not select playlist, image-sequence or arbitrary network demuxers.
    # The allowed demuxers cover the formats documented by the uploader.
    restrictions=["-protocol_whitelist","file","-format_whitelist","mov,matroska,webm,avi,wav,mp3,aac,ogg,flac"] if uploaded else []
    result = json.loads(run([FFPROBE,"-v","error",*restrictions,"-show_format","-show_streams","-of","json",path],timeout=30))
    streams = result["streams"]
    v = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition",{}).get("attached_pic")), None)
    duration = float(result["format"].get("duration", 0))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Could not determine a valid media duration.")
    return dict(duration=duration,width=int(v["width"]) if v else 0,height=int(v["height"]) if v else 0, audio=any(s.get("codec_type")=="audio" for s in streams))

def stream_blocks(args,block_size):
    """Yield a fixed-size stream with bounded RAM and reliable child cleanup."""
    with tempfile.TemporaryFile() as errors:
        process=subprocess.Popen([str(x) for x in args],stdout=subprocess.PIPE,stderr=errors)
        try:
            while True:
                check()
                block=process.stdout.read(block_size)
                if not block: break
                yield block
            result=process.wait()
            check()
            if result:
                errors.seek(0,2);errors.seek(max(0,errors.tell()-1800))
                raise RuntimeError(errors.read().decode("utf-8","replace") or "Unable to analyze media.")
        finally:
            process.stdout.close()
            stop_process(process)

def sample_signals(path, info):
    # Decode directly into one-second blocks, never buffer a two-hour PCM track in RAM.
    n=math.ceil(info["duration"])
    visual=[FFMPEG,"-v","error","-i",path,"-an","-vf","fps=1,scale=64:36,format=gray","-f","rawvideo","-pix_fmt","gray","-threads","1","pipe:1"]
    power=[];changes=[];previous=None
    for frame in stream_blocks(visual,2304):
        if len(frame)!=2304: break
        changes.append(sum(abs(x-y) for x,y in zip(frame,previous))/(2304*255) if previous else 0.)
        previous=frame
    if info["audio"]:
        sound=[FFMPEG,"-v","error","-i",path,"-vn","-ac","1","-ar","8000","-f","s16le","pipe:1"]
        for pcm in stream_blocks(sound,16000):
            data=array.array("h");data.frombytes(pcm[:len(pcm)//2*2])
            if sys.byteorder!="little": data.byteswap()
            power.append(math.sqrt(sum(x*x for x in data)/max(1,len(data)))/32768)
    return (changes+[0.]*n)[:n],(power+[0.]*n)[:n]

def signal_overview(changes,power,limit=100):
    """Compact, relative-to-this-video overview for interactive navigation."""
    n=max(len(changes),len(power));step=max(1,math.ceil(n/limit))
    peak=max(power,default=0.0); motion=max(changes,default=0.0)
    return [dict(at=i,audio=round(100*max(power[i:i+step],default=0)/max(.001,peak)),visual=round(100*max(changes[i:i+step],default=0)/max(.001,motion))) for i in range(0,n,step)]

def thumbnail(source,out,at):
    run([FFMPEG,"-y","-v","error","-ss",str(max(0,float(at))),"-i",source,"-frames:v","1","-vf","scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2","-threads","1","-q:v","4",out])
    if not Path(out).is_file(): raise RuntimeError("No thumbnail frame was decoded.")

def covered_time(cues,start,end):
    """Union of caption intervals; overlapping subtitles cannot inflate coverage."""
    intervals=sorted((max(start,c["start"]),min(end,c["end"])) for c in cues if c["end"]>start and c["start"]<end)
    total=0.;right=start
    for a,b in intervals:
        if b>right: total+=max(0,b-max(a,right));right=b
    return total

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
        check()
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
    from bisect import bisect_left,bisect_right
    if not math.isfinite(duration) or duration<=0: raise ValueError("Invalid source duration.")
    cues=sorted([c for c in (cues or []) if 0<=c["start"]<c["end"] and c["start"]<duration],key=lambda c:c["start"])
    cue_starts=[c["start"] for c in cues];endmax=[];max_end=0
    for c in cues:
        max_end=max(max_end,c["end"]);endmax.append(max_end)
    def overlapping(a,b):
        return [c for c in cues[bisect_right(endmax,a):bisect_left(cue_starts,b)] if c["end"]>a]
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
        check()
        end=min(duration,start+width)
        matching=overlapping(start,end)
        if matching:
            if abs(matching[0]["start"]-start)<2: start=max(0,matching[0]["start"])
            if abs(matching[-1]["end"]-end)<2.5: end=min(duration,matching[-1]["end"])
            matching=overlapping(start,end)
        i,j=int(start),max(int(start)+1,math.ceil(end))
        p=power[i:j]; v=changes[i:j]
        active=mean(x>max(.007,baseline*.15) for x in p) if p else 0
        energy=min(1,mean(p)/max(.015,baseline)) if p else 0
        motion=min(1,mean(v)*7) if v else 0
        hook_text=" ".join(c["text"] for c in matching if c["start"]<start+7)
        speech=" ".join(c["text"] for c in matching)
        hook=float(bool(HOOK.search(hook_text)))
        continuity=min(1,covered_time(matching,start,end)/max(1,end-start))
        complete=0.
        if matching:
            leading=matching[0]["start"]>=start-.15
            trailing=matching[-1]["end"]<=end+.15
            complete=(leading+trailing+bool(re.search(r"[.!?…]$",matching[-1]["text"].strip())))/3
        terms=set(re.findall(r"[^\W_]+",speech.casefold()))
        relevance=len(terms&focus_words)/max(1,len(focus_words)) if focus_words else 0
        # Long transcript gaps and a dependent opening reduce suitability as a standalone clip.
        gap=0.; cursor=start
        for c in matching:
            gap=max(gap,min(end,c["start"])-cursor)
            cursor=max(cursor,min(end,c["end"]))
        gap=max(gap,end-cursor)
        opening=(matching[0]["text"].strip() if matching else "")
        dependent=bool(re.match(r"^(and|then|so|but|because|as I said|ve|sonra|yani|ama|çünkü|dediğim gibi)\b",opening,re.I))
        standalone=(min(1,complete*.65+(.35 if not dependent else 0)) if matching else 0)
        flow=max(0,1-gap/max(1,end-start))
        if cues:
            weights={"balanced":(.31,.18,.15,.12,.07,.17),"speech":(.35,.2,.12,.04,.04,.25),"visual":(.22,.12,.08,.07,.34,.17)}[strategy]
            score=sum(x*y for x,y in zip(weights,(continuity,hook,active,energy,motion,complete)))
            if matching: score=.84*score+.10*standalone+.06*flow
            else: score*=.65
            if focus_words: score=.78*score+.22*relevance
        else:
            weights={"balanced":(.53,.25,.22),"speech":(.65,.25,.10),"visual":(.25,.15,.60)}[strategy]
            score=sum(x*y for x,y in zip(weights,(active,energy,motion)))
        # A major silence or mid-sentence boundary deserves explicit review.
        if cues and matching and complete<.34: score*=.86
        reasons=[]
        if matching and complete<.34: reasons.append("Review the opening or ending: speech may be cut off")
        if matching and dependent: reasons.append("Opening may depend on preceding context")
        if matching and gap>max(3,(end-start)*.28): reasons.append("Long transcript gap; review pacing")
        if complete>=.66: reasons.append("Transcript boundaries are relatively complete")
        if focus_words and relevance: reasons.append("Matches your topic keywords")
        if hook: reasons.append("Attention-grabbing phrase near opening")
        if continuity>.55: reasons.append("Continuous transcript coverage")
        if active>.65: reasons.append("Strong audio activity")
        if energy>.55: reasons.append("Above-baseline audio energy")
        if motion>.25: reasons.append("Visual changes")
        if not reasons: reasons.append("Candidate needs manual review")
        candidates.append(dict(start=round(start,2),end=round(end,2),score=round(score*100),reasons=reasons, text=speech[:450], signals=dict(audio=round(active*100), visual=round(motion*100), transcript=round(continuity*100) if cues else None, completeness=round(complete*100) if cues else None, relevance=round(relevance*100) if cues and focus_words else None,standalone=round(standalone*100) if matching else None,flow=round(flow*100) if matching else None)))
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

def srt_text(cues,start=0,end=1e12):
    lines=[]
    for c in cues:
        a,b=max(start,c["start"]),min(end,c["end"])
        if b<=a: continue
        # Keep subtitle source plain; strip markup and override sequences.
        body=re.sub(r"[{}<>]", "", c["text"]).replace("\n"," ").strip()
        lines.append(f"{len(lines)+1}\n{srt_stamp(a-start)} --> {srt_stamp(b-start)}\n{body}")
    return "\n\n".join(lines)+("\n" if lines else "")

def write_srt(cues,path,start=0,end=1e12):
    text=srt_text(cues,start,end)
    Path(path).write_text(text,encoding="utf-8")
    return bool(text)

STYLE="FontName=DejaVu Sans,FontSize=16,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101A24,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=55,MarginL=15,MarginR=15"
def export_clip(source,out,start,end,layout="blur",cues=None,captions=True,caption_style="editorial",preview=False):
    meta=probe(source)
    if not (0<=start<end<=meta["duration"]+.1 and end-start<=180.1):
        raise ValueError("Invalid clip range; maximum clip length is 180 seconds.")
    tracked=0
    w,h=(540,960) if preview else (1080,1920)
    if layout in ("face","speaker"):
        from .reframe import face_path,crop_filter
        points,tracked=face_path(source,start,end,speaker=True) if layout=="speaker" else face_path(source,start,end)
        video=crop_filter(points,width=w,height=h)
    elif layout=="crop":
        video=f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    elif layout=="fit":
        video=f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
    else:
        video=f"[0:v]split=2[bg][fg];[bg]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=12:2,scale={w}:{h}[back];[fg]scale={w}:{h}:force_original_aspect_ratio=decrease[front];[back][front]overlay=(W-w)/2:(H-h)/2,setsar=1"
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
        run([FFMPEG,"-y","-v","error","-ss",str(start),"-i",Path(source).resolve(),"-t",str(end-start),"-filter_complex_threads","2","-filter_complex",video+"[v]","-map","[v]","-map","0:a?","-r",str(FPS),"-c:v","libx264","-threads","4","-preset","ultrafast" if preview else "veryfast","-crf","25" if preview else "20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",out],cwd=temp)

    return dict(face_detections=tracked,layout=layout)
