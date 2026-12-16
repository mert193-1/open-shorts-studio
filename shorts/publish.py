"""Create a topic-neutral, editable publishing kit without inventing facts."""
from __future__ import annotations
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .media import FFMPEG, run, probe
from .creator import BACKGROUNDS

def publishing_copy(title,script,language="en"):
    title=" ".join(title.split()).strip()[:100]
    excerpt=" ".join(script.split()).strip()
    if not title or not excerpt: raise ValueError("Enter a title and script first.")
    # Titles derive from the user's own words; no fabricated claims or performance promises.
    hook=re.split(r"(?<=[.!?])\s+",excerpt)[0][:98].strip()
    variants=list(dict.fromkeys([title,hook]))
    if language=="tr": variants.append((title[:85]+" | Kısa Video")[:100])
    else: variants.append((title[:87]+" | Short Video")[:100])
    description=excerpt[:550].rsplit(" ",1)[0] if len(excerpt)>550 else excerpt
    return dict(titles=list(dict.fromkeys(variants)),description=description+"\n\n#Shorts",hashtags=["#Shorts"])

def cover_image(path,title,theme="slate",video=None,at=0):
    """Generate only typography on a chosen colour or a frame of the user's own render."""
    path=Path(path).resolve()
    bg=BACKGROUNDS.get(theme,BACKGROUNDS["slate"])
    if video:
        duration=probe(video)["duration"]
        at=max(0,min(float(at),max(0,duration-.05)))
        run([FFMPEG,"-y","-v","error","-ss",str(at),"-i",video,"-frames:v","1","-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",path])
        with Image.open(path) as frame:
            base=frame.convert("RGB")
        layer=Image.new("RGBA",base.size,(0,0,0,95))
        base=Image.alpha_composite(base.convert("RGBA"),layer).convert("RGB")
    else: base=Image.new("RGB",(1080,1920),bg)
    draw=ImageDraw.Draw(base)
    # Pillow bundles a scalable default font in supported versions.
    def font(n):
        for candidate in ("DejaVuSans-Bold.ttf","arialbd.ttf"):
            try: return ImageFont.truetype(candidate,n)
            except OSError: pass
        return ImageFont.load_default(size=n)
    title=" ".join(str(title).split())[:100]
    if not title: raise ValueError("Enter a title.")
    for size in range(114,43,-5):
        f=font(size); lines=[]; line=""
        for word in title.split():
            trial=(line+" "+word).strip()
            if draw.textlength(trial,font=f)>880 and line:
                lines.append(line); line=word
            else: line=trial
        if line: lines.append(line)
        if len(lines)<=5 and all(draw.textlength(t,font=f)<=900 for t in lines): break
    # Break very long unspaced text if necessary.
    if any(draw.textlength(t,font=f)>900 for t in lines):
        import textwrap
        lines=textwrap.wrap(title,width=20,break_long_words=True)
    code="white" if bg!="#e8e6df" or video else "#16191e"
    y=(1920-(len(lines)*(size+18)))/2
    for line in lines:
        draw.text((540,y),line,font=f,fill=code,anchor="mt",stroke_width=1,stroke_fill=code)
        y+=size+18
    base.save(path,quality=94)
