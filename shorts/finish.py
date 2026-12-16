"""Editorial captions and audio finishing, independent from the scene renderer."""
from __future__ import annotations
import math, re, textwrap
from pathlib import Path
from .media import FFMPEG, run, probe

CAPTION_STYLES={
    "editorial": dict(size=56,primary="&H00FFFFFF",outline="&H00101822",border=1,stroke=3,shadow=1,bold=1),
    "impact": dict(size=68,primary="&H000AE0FF",outline="&H0010161D",border=1,stroke=5,shadow=1,bold=1),
    "kinetic": dict(size=68,primary="&H00FFFFFF",outline="&H0010161D",border=1,stroke=5,shadow=1,bold=1),
    "minimal": dict(size=47,primary="&H00F8F8F2",outline="&H00101018",border=1,stroke=2,shadow=0,bold=0),
}
def ass_time(sec):
    cs=max(0,round(float(sec)*100))
    return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"
def clean(text):
    # User text must not be able to inject an ASS override tag.
    return str(text).replace("\\","／").replace("{","（").replace("}","）").replace("\r"," ").replace("\n"," ").strip()
def wrap(text,width):
    # Text lines are length-bounded by words; long URLs cannot overflow the frame.
    return r"\N".join(textwrap.wrap(clean(text),width=width,break_long_words=True,break_on_hyphens=False))
def write_ass(cues,path,title="",brand="",caption_style="editorial",captions=True,opening=True,total=0):
    st=CAPTION_STYLES.get(caption_style,CAPTION_STYLES["editorial"])
    lines=["[Script Info]","ScriptType: v4.00+","PlayResX: 1080","PlayResY: 1920","WrapStyle: 0","ScaledBorderAndShadow: yes","","[V4+ Styles]","Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"]
    lines.extend([
        f"Style: Caption,DejaVu Sans,{st['size']},{st['primary']},&H000000FF,{st['outline']},&H78000000,{-1 if st['bold'] else 0},0,0,0,100,100,0,0,{st['border']},{st['stroke']},{st['shadow']},2,105,155,360,1",
        "Style: Opening,DejaVu Sans,64,&H00FFFFFF,&H000000FF,&H00121920,&H88000000,-1,0,0,0,100,100,-1,0,1,4,1,8,85,130,165,1",
        "Style: Brand,DejaVu Sans,32,&H00D4E2E8,&H000000FF,&H00151821,&H88000000,-1,0,0,0,100,100,2,0,1,2,0,7,78,140,110,1",
        "","[Events]","Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"])
    if opening and title and total>0:
        end=min(2.8,total)
        # Place title at safe top; never overlap lower-third captions.
        lines.append(f"Dialogue: 1,0:00:00.00,{ass_time(end)},Opening,,0,0,0,,{{\\fad(180,250)}}{wrap(title,23)}")
    if brand and total>0:
        start=min(3,total) if opening and title else 0
        if total>start: lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(total)},Brand,,0,0,0,,{wrap(brand,30)}")
    if captions:
        for cue in cues:
            if cue["end"]<=cue["start"]: continue
            if caption_style=="kinetic":
                words=cue.get("words") or []
                if not words:
                    text=clean(cue["text"]).split()
                    weights=[max(1,len(w)) for w in text]
                    cursor=cue["start"]; length=cue["end"]-cursor
                    for word,weight in zip(text,weights):
                        stop=cursor+length*weight/sum(weights)
                        words.append(dict(start=cursor,end=stop,text=word)); cursor=stop
                # Each event highlights a spoken word within a small caption group.
                for i,w in enumerate(words):
                    a=max(cue["start"],w["start"]); b=min(cue["end"],w["end"])
                    if b-a<.015: continue
                    group=words[max(0,i//3*3):i//3*3+3]
                    body=" ".join((r"{\c&H58D9FF&}"+clean(q["text"])+r"{\c&HFFFFFF&}") if q is w else clean(q["text"]) for q in group)
                    lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Caption,,0,0,0,,{{\\fad(35,35)}}{body}")
            else:
                lines.append(f"Dialogue: 0,{ass_time(cue['start'])},{ass_time(cue['end'])},Caption,,0,0,0,,{wrap(cue['text'],24 if caption_style!='impact' else 20)}")
    Path(path).write_text("\n".join(lines)+"\n",encoding="utf-8")
def music_level(value):
    v=float(value)
    if not math.isfinite(v) or not 0<=v<=.35: raise ValueError("Music volume must be between 0% and 35%.")
    return v
def finish_video(joined,out,*,ass_path=None,music=None,music_volume=.12,master=True):
    """Mix licensed user-supplied music under voice and optionally burn styled typography."""
    joined=Path(joined).resolve();out=Path(out).resolve();cwd=Path(ass_path).resolve().parent if ass_path else joined.parent
    total=probe(joined)["duration"]; level=music_level(music_volume)
    args=[FFMPEG,"-y","-v","error","-i",joined]
    if music:
        args += ["-stream_loop","-1","-i",Path(music).resolve()]
        fade=max(0,total-0.65)
        # Keep physical narration separate for automatic ducking, then mix.
        chain=(f"[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[voice][side];"
               f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={level:.4f},afade=t=in:d=0.3,afade=t=out:st={fade:.3f}:d=0.65[bed];"
               "[bed][side]sidechaincompress=threshold=0.02:ratio=5:attack=15:release=280[duck];"
               "[voice][duck]amix=inputs=2:duration=first:normalize=0")
        if master: chain+=",loudnorm=I=-16:TP=-1.5:LRA=7,alimiter=limit=0.84"
        chain+="[mix]"
        args+=["-filter_complex",chain,"-map","0:v:0","-map","[mix]"]
    else:
        args+=["-map","0:v:0","-map","0:a:0"]
        if master: args+=["-af","loudnorm=I=-16:TP=-1.5:LRA=7,alimiter=limit=0.84"]
    if ass_path:
        args+=["-vf","ass="+Path(ass_path).name,"-c:v","libx264","-threads","4","-preset","veryfast","-crf","19"]
    else: args+=["-c:v","copy"]
    run([*args,"-c:a","aac","-ar","48000","-ac","2","-b:a","192k","-t",f"{total:.3f}","-movflags","+faststart",out],cwd=cwd)
