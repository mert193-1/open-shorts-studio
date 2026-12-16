"""Original motion graphics and local narration for vertical videos."""
from __future__ import annotations
import math, random, re, shutil, os, sys, textwrap, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from .media import FFMPEG, run, probe, write_srt, STYLE
ROOT=Path(__file__).resolve().parents[1]
PALETTES={
 "cosmic":((5,10,25),(19,38,66),(61,143,235),(224,161,97)),
 "ember":((19,7,20),(61,19,37),(242,105,56),(247,190,112)),
 "arctic":((4,20,27),(13,49,63),(100,222,209),(170,224,240)),
}
SCRIPTS={
 "rings":("What if Earth had rings?","Imagine looking up at Saturn-like rings stretching across our night sky.\nTheir appearance would change with your latitude, the season, and the Sun's position.\nThe ring material could cast shadows across parts of the planet.\nSatellites and spacecraft would need to navigate around the ring particles.\nEarth would look spectacular, but living beneath those rings would be a different story."),
 "moon":("Why does the Moon look bigger near the horizon?","Have you ever noticed how enormous the Moon seems near the horizon?\nThe Moon is not suddenly getting closer to Earth.\nIf you photograph it with the same camera settings, its apparent size changes very little.\nOur perception of the surrounding landscape may help create the illusion, although scientists still debate the full explanation.\nNext time, look at the Moon high in the sky and compare it yourself."),
 "mars":("What would a sunset on Mars look like?","Imagine watching the Sun sink beneath the Martian horizon.\nUnlike many Earth sunsets, the light near the Sun on Mars can look blue.\nFine dust in the thin atmosphere scatters sunlight in a different way.\nThe dusty landscape may glow reddish while the region around the Sun looks cooler.\nA familiar sunset would become an entirely alien sight.")
}
def art(path, theme="cosmic", seed=1, scene=0):
    """Paint a deterministic planetary scene from original raster primitives."""
    rng=random.Random(seed+scene*973)
    w,h=720,1280
    dark,mid,accent,warm=PALETTES.get(theme,PALETTES["cosmic"])
    im=Image.new("RGB",(w,h))
    pix=im.load()
    cx,cy=w*(.27+.47*rng.random()),h*(.30+.22*rng.random())
    for y in range(h):
        for x in range(w):
            fog=math.exp(-(((x-cx)/460)**2+((y-cy)/310)**2))*0.75
            grain=rng.randrange(0,4)
            pix[x,y]=tuple(min(255,int(dark[k]*(1-fog)+mid[k]*fog)+grain) for k in range(3))
    d=ImageDraw.Draw(im)
    for k in range(1100):
        x,y=rng.randrange(w),rng.randrange(h)
        lum=rng.randint(45,210)
        r=1 if rng.random()<.93 else 2
        d.ellipse((x-r,y-r,x+r,y+r),fill=(lum, min(lum+12,255),min(lum+25,255)))
    px,py=int(w*(.50 if scene%2==0 else .56)),int(h*(.43 if scene%2==0 else .39))
    rad=205+scene%3*23
    aura=Image.new("RGBA",im.size)
    ad=ImageDraw.Draw(aura)
    ad.ellipse((px-rad-18,py-rad-18,px+rad+18,py+rad+18),fill=(*accent,100))
    aura=aura.filter(ImageFilter.GaussianBlur(27))
    im=Image.alpha_composite(im.convert("RGBA"),aura)
    if scene%3==0:
        ring=Image.new("RGBA",(740,290))
        rd=ImageDraw.Draw(ring)
        for q in range(36):
            r1=35+q*2
            rd.ellipse((r1,30+q*.8,740-r1,260-q*.8),outline=(*warm,50+q%6*24),width=2)
        ring=ring.rotate(-19,expand=True,resample=Image.Resampling.BICUBIC)
        im.alpha_composite(ring,(px-ring.width//2,py-ring.height//2))
    planet=Image.new("RGBA",(2*rad+1,2*rad+1))
    p=planet.load()
    for y in range(2*rad+1):
        yy=(y-rad)/rad
        for x in range(2*rad+1):
            xx=(x-rad)/rad
            rr=xx*xx+yy*yy
            if rr>1: continue
            z=math.sqrt(1-rr)
            light=max(.045,(-.68*xx-.42*yy+.62*z))
            n=math.sin(xx*17+math.sin(yy*12)*2.4)+math.sin(yy*36+xx*5)*.35+math.sin((xx+yy)*12)*.5
            t=max(0,min(1,.48+n*.28))
            base=tuple(int(accent[k]*(1-t)+warm[k]*t*.87) for k in range(3))
            edge=(1-z)**5*.55
            p[x,y]=tuple(min(255,int(base[k]*light+edge*accent[k]+rng.randrange(4))) for k in range(3))+(255,)
    im.alpha_composite(planet,(px-rad,py-rad))
    if scene%3==0:
        # Foreground arc masks a small section of the planet to imply ring depth.
        draw=ImageDraw.Draw(im)
        for q in range(15):
            draw.arc((px-rad-90+q*2,py-80+q,px+rad+90-q*2,py+110-q),0,160,fill=(*warm,110),width=2)
    im.convert("RGB").save(path,quality=93)

def narration(text,path,voice="slt"):
    path=Path(path).resolve()
    # Flite is bundled in many FFmpeg builds. Use a safe temporary ASCII text file.
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp,"speech.txt").write_text(text,encoding="utf-8")
        try:
            run([FFMPEG,"-y","-v","error","-f","lavfi","-i",f"flite=textfile=speech.txt:voice={voice}","-ar","44100","-ac","1",path],cwd=tmp)
            return
        except RuntimeError as first:
            espeak=shutil.which("espeak-ng") or shutil.which("espeak")
            if espeak:
                run([espeak,"-v","en-us","-s","152","-w",path,"-f",Path(tmp,"speech.txt")])
                return
            if sys.platform=="win32" and shutil.which("powershell"):
                script=Path(tmp,"speak.ps1")
                script.write_text("param($TextPath,$OutPath)\nAdd-Type -AssemblyName System.Speech\n$s=New-Object System.Speech.Synthesis.SpeechSynthesizer\n$s.SetOutputToWaveFile($OutPath)\n$s.Speak([IO.File]::ReadAllText($TextPath))\n$s.Dispose()",encoding="utf-8")
                run(["powershell","-NoProfile","-File",script,Path(tmp,"speech.txt"),path]); return
            raise RuntimeError("Local speech synthesis unavailable. Use silent mode or install FFmpeg with flite / eSpeak NG.") from first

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

def render_short(out,title,script,theme="cosmic",voice="slt",duration=40,quality="1080",captions=True, assets=None, voiceover=None, progress=lambda *a:None):
    scenes=split_script(script)
    if len(script)>2400: raise ValueError("Script must be 2,400 characters or fewer.")
    w,h=(720,1280) if quality=="720" else (1080,1920)
    out=Path(out).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        cue=[]; cursor=0
        assets=assets or []
        total_voice=probe(voiceover)["duration"] if voiceover else 0
        for i,s in enumerate(scenes):
            progress(8+int(76*i/len(scenes)),f"Rendering scene {i+1}/{len(scenes)}")
            img=tmp/f"scene{i}.jpg"; wav=tmp/f"voice{i}.wav"; part=tmp/f"part{i}.mp4"
            asset=Path(assets[i%len(assets)]) if assets else None
            is_video=asset is not None and asset.suffix.lower() in {".mp4",".mov",".mkv",".webm",".avi",".m4v"}
            if asset is None:
                art(img, theme, seed=sum(ord(c) for c in title),scene=i)
            elif not is_video:
                with Image.open(asset) as source:
                    source.thumbnail((1440,2560)); source.convert("RGB").save(img,quality=94)
            if voiceover:
                sec=max(.2,total_voice*len(s.split())/max(1,len(script.split())))
            elif voice!="silent":
                narration(s,wav,voice)
                sec=max(2,probe(wav)["duration"]+.25)
            else:
                sec=max(2,duration*len(s.split())/max(1,len(script.split())))
            frames=math.ceil(sec*30); sec=frames/30
            # Word groups are timed proportionally: not word-aligned speech recognition.
            words=s.split()
            chunks=[" ".join(words[k:k+5]) for k in range(0,len(words),5)]
            for k,ch in enumerate(chunks):
                cue.append(dict(start=cursor+sec*k/len(chunks),end=cursor+sec*(k+1)/len(chunks),text=ch))
            offset=cursor
            cursor+=sec
            filt=f"scale=1440:2560,zoompan=z='min(zoom+0.00055,1.10)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=30,setsar=1,format=yuv420p"
            if is_video:
                visual=["-stream_loop","-1","-i",asset]
                filt=f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps=30,format=yuv420p"
            else:
                visual=["-i",img]
                # Preserve image aspect ratio before panning.
                filt="scale=1440:2560:force_original_aspect_ratio=increase,crop=1440:2560,"+filt.split(",",1)[1]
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
        write_srt(cue, out.with_suffix(".srt"))
        if captions:
            progress(91,"Burning captions")
            write_srt(cue,tmp/"captions.srt")
            run([FFMPEG,"-y","-v","error","-i","joined.mp4","-vf","subtitles=captions.srt:force_style='"+STYLE+"'","-c:v","libx264","-threads","4","-preset","veryfast","-crf","20","-c:a","copy","-movflags","+faststart",out],cwd=tmp)
        else:
            run([FFMPEG,"-y","-v","error","-i","joined.mp4","-c","copy","-movflags","+faststart",out],cwd=tmp)
    return dict(duration=probe(out)["duration"],scenes=len(scenes),subtitle="approximate word-group timing")
