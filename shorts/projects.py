"""Versioned, local project snapshots with atomic saves and revision checks."""
from __future__ import annotations
import json, math, re, threading, time, uuid
from pathlib import Path

ID=re.compile(r"[0-9a-f]{32}")
FIELDS={
    "topic","script","motion","transition","scene-pause","caption-position","caption-size","caption-draft","voice","voice-rate","voice-sample","quality","duration",
    "captions","opening","brand","mastering","music-volume","timing-model","timing-language",
    "ollama-model","draft-language","draft-instructions","publish-language","cover-source",
    "cover-time","publish-titles","publish-description","clip-length","clip-count","rank-mode",
    "focus","model-path","language","layout","clip-style","clip-captions","start-time","end-time",
}
LIMITS={"caption-draft":50000,"script":2400,"topic":120,"brand":40,"publish-description":6000,"publish-titles":1000}
BOOL_FIELDS={"captions","opening","mastering","clip-captions"}
MEDIA_KEYS={"source":"video","subtitle":"subtitle","voiceover":"audio","music":"audio"}
_styles={"editorial","minimal","impact","kinetic"}

class Conflict(ValueError):
    pass

def require_id(value):
    if not isinstance(value,str) or not ID.fullmatch(value): raise ValueError("Invalid project reference.")
    return value

def number(v,lo,hi):
    v=float(v)
    if not math.isfinite(v) or not lo<=v<=hi: raise ValueError("Project number is outside its allowed range.")
    return v

def normalize_snapshot(raw,media_lookup,job_lookup):
    if not isinstance(raw,dict): raise ValueError("Expected a project snapshot.")
    fields=raw.get("fields",{})
    if not isinstance(fields,dict): raise ValueError("Invalid project settings.")
    clean={}
    for k,v in fields.items():
        if k not in FIELDS: continue
        if k in BOOL_FIELDS:
            if type(v) is not bool: raise ValueError("Invalid checkbox setting.")
            clean[k]=v
        else:
            if not isinstance(v,str): raise ValueError("Invalid project field.")
            if len(v)>LIMITS.get(k,500): raise ValueError("Project field is too long.")
            clean[k]=v
    def ref(value,kind):
        if value is None: return None
        value=require_id(value)
        if media_lookup(value)["kind"]!=kind: raise ValueError("Wrong media type in project.")
        return value
    def job_ref(value,kind):
        if value is None: return None
        value=require_id(value); record=job_lookup(value)
        if record.get("kind") not in ((kind,) if isinstance(kind,str) else kind) or record.get("status")!="done": raise ValueError("Invalid completed job reference.")
        return value
    ids=raw.get("assets",[])
    if not isinstance(ids,list) or len(ids)>10: raise ValueError("Up to 10 scene assets are supported.")
    ids=[ref(a,"asset") for a in ids]
    if None in ids: raise ValueError("Missing asset ID.")
    scenes=raw.get("scenes",[])
    if not isinstance(scenes,list) or len(scenes)>10: raise ValueError("Invalid scene list.")
    checked=[]; chars=0
    for row in scenes:
        if not isinstance(row,dict): raise ValueError("Invalid scene.")
        text=row.get("text","")
        if not isinstance(text,str) or not text.strip(): raise ValueError("Scene text is empty.")
        chars+=len(text)
        idx=row.get("asset")
        if idx is not None and (type(idx) is not int or not 0<=idx<len(ids)): raise ValueError("Invalid scene asset.")
        fit=row.get("fit","crop")
        if fit not in ("crop","fit"): raise ValueError("Invalid scene framing.")
        checked.append(dict(text=text,asset=idx,fit=fit,seconds=number(row.get("seconds",0),0,90),offset=number(row.get("offset",0),0,7200)))
    if chars>2400: raise ValueError("Scene text exceeds script limit.")
    refs={key:ref(raw.get(key),kind) for key,kind in MEDIA_KEYS.items()}
    analysis=job_ref(raw.get("analysis"),"analyze")
    if analysis and job_lookup(analysis).get("result",{}).get("source")!=refs["source"]: raise ValueError("Analysis belongs to another source.")
    render=job_ref(raw.get("render"),("create","caption-revise"))
    publish=job_ref(raw.get("publish"),"publish-kit")
    batch=job_ref(raw.get("batch"),"batch-export")
    if batch and job_lookup(batch).get("result",{}).get("analysis")!=analysis: raise ValueError("Batch belongs to another analysis.")
    queue=raw.get("queue",[])
    if not isinstance(queue,list) or len(queue)>12: raise ValueError("Invalid clip queue.")
    duration=job_lookup(analysis).get("result",{}).get("info",{}).get("duration",0) if analysis else 0
    clips=[]
    if queue and not analysis: raise ValueError("Clip queue requires an analysis.")
    for row in queue:
        if not isinstance(row,dict): raise ValueError("Invalid queued clip.")
        idx=row.get("index")
        if type(idx) is not int or not 0<=idx<len(job_lookup(analysis)["result"]["cuts"]): raise ValueError("Invalid candidate index.")
        start=number(row.get("start"),0,duration+.05); end=number(row.get("end"),0,duration+.05)
        if not start<end or end-start>180: raise ValueError("Invalid queued clip time range.")
        layout=row.get("layout","blur"); style=row.get("caption_style","editorial")
        if layout not in ("blur","crop","fit","face","speaker") or style not in _styles: raise ValueError("Invalid clip settings.")
        override=row.get("caption_override")
        if override is not None and (not isinstance(override,str) or len(override)>12000): raise ValueError("Invalid clip caption draft.")
        clips.append(dict(index=idx,start=start,end=end,layout=layout,caption_style=style,captions=bool(row.get("captions",True)),caption_override=override))
    drafts=raw.get("clip_drafts",[])
    if not isinstance(drafts,list) or len(drafts)>12 or (drafts and not analysis): raise ValueError("Invalid clip caption drafts.")
    cleaned_drafts=[]
    for row in drafts:
        if not isinstance(row,dict): raise ValueError("Invalid clip draft.")
        idx=row.get("index")
        if type(idx) is not int or not 0<=idx<len(job_lookup(analysis)["result"]["cuts"]): raise ValueError("Invalid draft candidate.")
        start=number(row.get("start"),0,duration+.05);end=number(row.get("end"),0,duration+.05)
        text=row.get("text")
        if not start<end or end-start>180 or not isinstance(text,str) or len(text)>12000: raise ValueError("Invalid clip caption draft.")
        cleaned_drafts.append(dict(index=idx,start=start,end=end,text=text))
    theme=raw.get("theme","slate")
    if theme not in ("slate","black","paper"): raise ValueError("Invalid canvas theme.")
    tab=raw.get("tab","create")
    if tab not in ("create","finder"): tab="create"
    selected=raw.get("selected")
    if selected is not None and (not analysis or type(selected) is not int or not 0<=selected<len(job_lookup(analysis)["result"]["cuts"])): raise ValueError("Invalid selected candidate.")
    style=raw.get("caption_style","editorial")
    if style not in _styles: raise ValueError("Invalid caption style.")
    return dict(fields=clean,assets=ids,scenes=checked,**refs,analysis=analysis,render=render,publish=publish,batch=batch,queue=clips,clip_drafts=cleaned_drafts,theme=theme,tab=tab,caption_style=style,selected=selected)

class ProjectStore:
    def __init__(self,root,lock=None):
        self.root=Path(root)
        self.lock=lock or threading.RLock()
    def get(self,id):
        with self.lock:
            return json.loads((self.root/require_id(id)/"project.json").read_text(encoding="utf-8"))
    def list(self):
        with self.lock:
            result=[]
            for p in self.root.glob("*/project.json"):
                try:
                    data=json.loads(p.read_text(encoding="utf-8"))
                    result.append({k:data[k] for k in ("id","name","revision","created","updated")})
                except (OSError,ValueError,KeyError): continue
            return sorted(result,key=lambda p:p["updated"],reverse=True)
    def put(self,raw,media_lookup,job_lookup):
        if not isinstance(raw,dict): raise ValueError("Invalid project request.")
        snapshot=normalize_snapshot(raw.get("snapshot"),media_lookup,job_lookup)
        name=raw.get("name","").strip() if isinstance(raw.get("name"),str) else ""
        if not name or len(name)>120: raise ValueError("Enter a project name of 1–120 characters.")
        with self.lock:
            id=raw.get("id"); now=time.time()
            if id is None:
                id=uuid.uuid4().hex; current=None
            else:
                current=self.get(id)
                if type(raw.get("revision")) is not int or raw["revision"]!=current["revision"]:
                    raise Conflict("This project has changed in another window. Reopen it before saving.")
            folder=self.root/id
            folder.mkdir(parents=True,exist_ok=True)
            record=dict(id=id,name=name,revision=current["revision"]+1 if current else 1,created=current["created"] if current else now,updated=now,snapshot=snapshot)
            temporary=folder/"project.tmp"
            temporary.write_text(json.dumps(record,ensure_ascii=False,allow_nan=False),encoding="utf-8")
            temporary.replace(folder/"project.json")
            return record
