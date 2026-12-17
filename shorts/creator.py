"""Original motion graphics and local narration for vertical videos."""
from __future__ import annotations
import math, re, tempfile
from pathlib import Path
from PIL import Image
from .media import FFMPEG, run, probe, write_srt
from .voices import synthesize, sanitize_rate
from .finish import write_ass, finish_video, burn_ass
BACKGROUNDS={
    "slate":"#171c24",
    "black":"#07090c",
    "paper":"#e8e6df",
}
def art(path,theme="slate",seed=1,scene=0):
    """Plain, neutral canvas. No bundled subject or decorative artwork."""
    Image.new("RGB",(720,1280),BACKGROUNDS.get(theme,BACKGROUNDS["slate"])).save(path,quality=96)

def narration(text,path,voice="slt",rate=1.0,model_dir="data/voices"):
    return synthesize(text,path,voice,rate,model_dir)

def split_script(script):
    parts=[x.strip() for x in re.split(r"\n+|(?<=[.!?])\s+",script) if x.strip()]
    if not parts: raise ValueError("Write a script first.")
    # Group short fragments, cap scene count while preserving every word.
    groups=[]
    for p in parts:
        if groups and len(groups[-1].split())<9 and len((groups[-1]+" "+p).split())<32:
            groups[-1]+=" "+p
        else: groups.append(p)
    while len(groups)>10:
        groups[-2]+=" "+groups.pop()
    return groups

def render_short(out,title,script,theme="slate",voice="slt",duration=40,quality="1080",captions=True, assets=None, voiceover=None, progress=lambda *a:None, voice_rate=1.0, model_dir="data/voices", caption_style="editorial", brand="", opening=False, music=None, music_volume=.12, mastering=True, timeline=None, timing_model="", timing_language="", motion="none",transition="cut",scene_pause=.25,caption_position="safe",caption_size="standard"):
    if motion not in ("none","pan"): raise ValueError("Unknown motion style.")
    if transition not in ("cut","dip","flash"): raise ValueError("Unknown scene transition.")
    scene_pause=float(scene_pause)
    if not math.isfinite(scene_pause) or not 0<=scene_pause<=1.2: raise ValueError("Scene pause must be 0–1.2 seconds.")
    from .caption_edit import settings
    settings(caption_position,caption_size)
    voice_rate=sanitize_rate(voice_rate)
    scenes=split_script(script) if timeline is None else [str(row["text"]).strip() for row in timeline]
    if not 1<=len(scenes)<=10 or any(not x for x in scenes): raise ValueError("Timeline needs 1–10 nonempty scenes.")
    script=" ".join(scenes)
    if len(script)>2400: raise ValueError("Script must be 2,400 characters or fewer.")
    w,h=(720,1280) if quality=="720" else (1080,1920)
    out=Path(out).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        cue=[]; cursor=0
        assets=assets or []
        total_voice=probe(voiceover)["duration"] if voiceover else 0
        silent_seconds=[]
        if voice=="silent" and not voiceover:
            for i,s in enumerate(scenes):
                n=float(timeline[i].get("seconds") or 0) if timeline else 0
                if not math.isfinite(n) or n<0 or n>90: raise ValueError("Scene duration must be 0–90 seconds.")
                silent_seconds.append(n or max(2,duration*len(s.split())/max(1,len(script.split()))))
            if sum(silent_seconds)>180: raise ValueError("Timeline exceeds 180 seconds.")
        for i,s in enumerate(scenes):
            progress(8+int(76*i/len(scenes)),f"Rendering scene {i+1}/{len(scenes)}")
            img=tmp/f"scene{i}.jpg"; wav=tmp/f"voice{i}.wav"; part=tmp/f"part{i}.mp4"
            asset=Path(assets[i%len(assets)]) if assets else None
            row=timeline[i] if timeline else {}
            if timeline:
                idx=row.get("asset")
                asset=Path(assets[idx]) if idx is not None else None
            source_offset=float(row.get("offset") or 0)
            if not math.isfinite(source_offset) or not 0<=source_offset<=7200: raise ValueError("Invalid media in-point.")
            fit=row.get("fit","crop")
            if fit not in ("crop","fit"): raise ValueError("Unknown scene framing.")
            is_video=asset is not None and asset.suffix.lower() in {".mp4",".mov",".mkv",".webm",".avi",".m4v"}
            if asset is None:
                art(img, theme, seed=sum(ord(c) for c in title),scene=i)
            elif not is_video:
                with Image.open(asset) as source:
                    source.thumbnail((1440,2560)); source.convert("RGB").save(img,quality=94)
            if voiceover:
                sec=max(.2,total_voice*len(s.split())/max(1,len(script.split())))
            elif voice!="silent":
                narration(s,wav,voice,voice_rate,model_dir)
                sec=max(.5,probe(wav)["duration"]+scene_pause)
            else:
                sec=silent_seconds[i]
            frames=math.ceil(sec*30); sec=frames/30
            if cursor+sec>180.4: raise ValueError("Generated timeline exceeds 180 seconds; shorten the script or choose a faster voice.")
            # Word groups are timed proportionally: not word-aligned speech recognition.
            words=s.split()
            chunks=[" ".join(words[k:k+5]) for k in range(0,len(words),5)]
            elapsed=0
            # Allocate estimated caption intervals by character count instead of equal groups.
            counts=[max(1,len(re.sub(r"\s","",ch))) for ch in chunks]
            spoken=max(.15,min(sec,probe(wav)["duration"]) if voice!="silent" and not voiceover else sec)
            for k,ch in enumerate(chunks):
                end=elapsed+spoken*counts[k]/sum(counts)
                cue.append(dict(start=cursor+elapsed,end=cursor+end,text=ch))
                elapsed=end
            offset=cursor
            cursor+=sec
            # Smooth, easing-based push/pull and modest alternate framing per scene.
            t=f"(1-cos(PI*on/{max(1,frames-1)}))/2"
            z=f"1.025+0.085*{t}" if i%2==0 else f"1.11-0.07*{t}"
            x="'iw/2-iw/zoom/2'" if i%3==0 else "'(iw-iw/zoom)*0.56'" if i%3==1 else "'(iw-iw/zoom)*0.44'"
            filt=f"scale=1440:2560,zoompan=z='{z}':x={x}:y='(ih-ih/zoom)*0.42':d={frames}:s={w}x{h}:fps=30,setsar=1,format=yuv420p"
            if is_video:
                if source_offset>=probe(asset)["duration"]: raise ValueError("Media in-point is past the end of the selected video.")
                visual=["-stream_loop","-1","-ss",str(source_offset),"-i",asset]
                framing=f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2" if fit=="fit" else f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
                filt=framing+",setsar=1,fps=30,format=yuv420p"
            elif not asset or motion=="none" or fit=="fit":
                visual=["-loop","1","-framerate","30","-i",img]
                framing=f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2" if fit=="fit" else f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
                filt=framing+",setsar=1,format=yuv420p"
            else:
                visual=["-i",img]
                # Preserve image aspect ratio before panning.
                filt="scale=1440:2560:force_original_aspect_ratio=increase,crop=1440:2560,"+filt.split(",",1)[1]
            if transition!="cut" and len(scenes)>1:
                fade=min(.32,sec/4);color="black" if transition=="dip" else "white"
                if i>0: filt+=f",fade=t=in:st=0:d={fade:.4f}:color={color}"
                if i<len(scenes)-1: filt+=f",fade=t=out:st={sec-fade:.4f}:d={fade:.4f}:color={color}"
            if voiceover:
                audio=["-ss",str(offset),"-i",voiceover]
            elif voice!="silent":
                audio=["-i",wav]
            else:
                audio=["-f","lavfi","-i","anullsrc=channel_layout=mono:sample_rate=44100"]
            run([FFMPEG,"-y","-v","error",*visual,*audio,"-map","0:v:0","-map","1:a:0","-vf",filt,"-af","apad","-t",str(sec),"-c:v","libx264","-threads","4","-filter_threads","2","-preset","veryfast","-crf","21","-c:a","aac","-ar","44100","-ac","1","-b:a","128k",part])
        progress(86,"Joining scenes")
        Path(tmp,"concat.txt").write_text("\n".join(f"file 'part{i}.mp4'" for i in range(len(scenes))),encoding="utf-8")
        run([FFMPEG,"-y","-v","error","-f","concat","-safe","0","-i","concat.txt","-c","copy","joined.mp4"],cwd=tmp)
        timing="estimated word-group timing"
        if timing_model and (voice!="silent" or voiceover):
            from .media import transcribe_local
            progress(89,"Aligning captions with local speech recognition")
            recognized=transcribe_local(tmp/"joined.mp4",timing_model,timing_language or None)
            if not recognized: raise RuntimeError("No speech was recognized for aligned captions.")
            cue=recognized
            timing="speech-recognized word timing"
        write_srt(cue, out.with_suffix(".srt"))
        progress(91,"Finishing typography and audio")
        ass_path=tmp/"captions.ass"
        if captions or opening or brand:
            write_ass(cue,ass_path,title=title,brand=brand,caption_style=caption_style,captions=captions,opening=opening,total=cursor,caption_position=caption_position,caption_size=caption_size)
        else: ass_path=None
        master_path=out.parent/"clean-master.mp4"
        finish_video(tmp/"joined.mp4",master_path,music=music,music_volume=music_volume,master=mastering and bool(voiceover or voice!="silent" or music))
        burn_ass(master_path,out,ass_path)
    return dict(duration=probe(out)["duration"],scenes=len(scenes),subtitle=timing,voice=voice,caption_style=caption_style,mastered=mastering,music=bool(music),transition=transition,caption_position=caption_position,caption_size=caption_size,caption_editable=True,opening=opening,brand=brand)
