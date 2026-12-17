"""Strict caption revisions against an existing rendered media clock."""
from __future__ import annotations
import math, re
from .media import seconds
POSITION={"safe":360,"middle":820,"upper":1350}
SIZE={"compact":.83,"standard":1.0,"large":1.15}

def settings(position="safe",size="standard"):
    if position not in POSITION or size not in SIZE: raise ValueError("Unknown caption placement or size.")
    return dict(caption_position=position,caption_size=size)

def parse_revision(text,duration):
    if not isinstance(text,str) or len(text)>50000: raise ValueError("Subtitle editor supports up to 50,000 characters.")
    if not math.isfinite(duration) or duration<=0: raise ValueError("Invalid video duration.")
    text=text.replace("\r","").lstrip("\ufeff").strip()
    if not text: return []
    result=[]; last_end=0
    for index, block in enumerate(re.split(r'\n\s*\n',text),1):
        lines=block.splitlines()
        if lines[0].strip().isdigit(): lines=lines[1:]
        if len(lines)<2 or not re.fullmatch(r'\d{2}:\d{2}:\d{2}[,.]\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}[,.]\d{3}',lines[0].strip()):
            raise ValueError(f"Cue {index}: use HH:MM:SS,mmm --> HH:MM:SS,mmm followed by text.")
        stamps=[x.strip() for x in lines[0].split("-->")]
        if any(int(t[3:5])>=60 or int(t[6:8])>=60 for t in stamps): raise ValueError(f"Cue {index}: invalid timestamp.")
        a,b=map(seconds,stamps)
        if a<last_end-.001 or not 0<=a<duration or not a<b<=duration+.06: raise ValueError(f"Cue {index}: times overlap or exceed the rendered video.")
        value=" ".join(x.strip() for x in lines[1:]).strip()
        if not value or len(value)>700: raise ValueError(f"Cue {index}: text must contain 1–700 characters.")
        result.append(dict(start=a,end=min(b,duration),text=value));last_end=b
        if len(result)>1000: raise ValueError("Too many caption cues.")
    return result
