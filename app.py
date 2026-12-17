"""Run a private, local Open Shorts Studio instance (Python 3.10+)."""
from __future__ import annotations
import argparse, concurrent.futures, json, mimetypes, os, re, shutil, threading, time, uuid, webbrowser, zipfile, math, tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
from shorts import __version__
from shorts.media import probe, sample_signals, find_highlights, parse_subtitles, transcribe_local, export_clip, write_srt, MAX_DURATION, thumbnail, signal_overview, srt_text
from shorts.creator import render_short, BACKGROUNDS
from shorts.reframe import available as face_available
from shorts.publish import publishing_copy, cover_image
import importlib.util
from shorts.draft import draft_script
from shorts.voices import catalog, choose_voice, synthesize, SAMPLE_TEXT, sanitize_rate
from shorts.finish import CAPTION_STYLES, music_level, write_ass, burn_ass
from shorts.caption_edit import parse_revision, settings as caption_settings
from shorts.voicepacks import import_pack, MAX_PACK, curated_catalog, download_pack
from shorts.projects import ProjectStore, Conflict
from shorts.review import inspect as inspect_output, delivery
from shorts.portable import build as build_project, restore as restore_project, MAX_BUNDLE, MAX_MANIFEST
from shorts.cancel import scope,check,JobCancelled
from shorts.diagnostics import check_system, require_space
from shorts.instance import workspace_lock, WorkspaceBusy
from shorts.speechpacks import catalog as speech_catalog, download_model, resolve_model
ROOT=Path(__file__).resolve().parent
WEB=ROOT/"web"
DATA=Path(os.environ.get("SHORTS_STUDIO_DATA",str(ROOT/"data"))).resolve()
MAX_UPLOAD=2*1024**3
MEDIA_EXT={".mp4",".mov",".mkv",".webm",".avi",".m4v"}
IMAGE_EXT={".jpg",".jpeg",".png",".webp"}
AUDIO_EXT={".wav",".mp3",".m4a",".aac",".ogg",".flac"}
LOCK=threading.RLock()
POOL=concurrent.futures.ThreadPoolExecutor(max_workers=1)
CANCEL_EVENTS={}
def uid(): return uuid.uuid4().hex
def path_for(kind,id):
    if not re.fullmatch(r"[0-9a-f]{32}",str(id)): raise ValueError("Invalid ID.")
    return DATA/kind/id
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))
def save(path,obj):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj,ensure_ascii=False),encoding="utf-8")
    temp.replace(path)
def describe(job):
    with LOCK: return load(path_for("jobs",job)/"job.json")
def update(job,**fields):
    with LOCK:
        path=path_for("jobs",job)/"job.json"
        state=load(path); state.update(fields); save(path,state)
def source_for(id):
    folder=path_for("uploads",id)
    meta=load(folder/"meta.json")
    return folder/meta["filename"],meta
def project_store(): return ProjectStore(DATA/"projects",LOCK)

def validate_upload(path,kind):
    ext=Path(path).suffix.lower()
    info={}
    if kind in ("video","audio") or (kind=="asset" and ext in MEDIA_EXT):
        info=probe(path,uploaded=True)
        if kind=="audio":
            if not info["audio"] or info["duration"]>180: raise ValueError("Audio track must contain audio and be 3 minutes or less.")
        elif not info["width"] or info["duration"]>MAX_DURATION or info["width"]*info["height"]>33_177_600: raise ValueError("Video must contain a picture stream, be at most 8K and 2 hours or less.")
    elif kind=="asset":
        from PIL import Image
        with Image.open(path) as image:
            if image.width*image.height>50_000_000: raise ValueError("Image exceeds 50 megapixels.")
            info={"width":image.width,"height":image.height}; image.verify()
    return info

def review_target(body):
    source=describe(body["job"]); kind=source.get("kind")
    if source.get("status")!="done" or kind not in ("create","caption-revise","export","batch-export"):
        raise ValueError("Review requires a completed final export, not a preview.")
    root=path_for("jobs",source["id"])
    if kind=="batch-export":
        index=body.get("index")
        if type(index) is not int or not 1<=index<=len(source["result"]["clips"]): raise ValueError("Select a batch clip.")
        stem=f"clip-{index:02}"
    else: stem="short"
    return root/(stem+".mp4"),root/(stem+".srt"),source


def clip_options(raw,duration):
    if not isinstance(raw,dict): raise ValueError("Invalid clip settings.")
    start,end=float(raw["start"]),float(raw["end"])
    if not (math.isfinite(start) and math.isfinite(end) and 0<=start<end<=duration+.05 and end-start<=180):
        raise ValueError("Choose a valid clip range (maximum 180 seconds).")
    layout=raw.get("layout","blur")
    style=raw.get("caption_style","editorial")
    if layout not in ("blur","crop","fit","face","speaker"): raise ValueError("Unknown framing mode.")
    if style not in CAPTION_STYLES: raise ValueError("Unknown caption style.")
    override=raw.get("caption_override")
    if override is not None:
        if not isinstance(override,str) or len(override)>12000: raise ValueError("Clip SRT draft exceeds 12,000 characters.")
        parse_revision(override,end-start)
    return dict(start=start,end=end,layout=layout,caption_style=style,captions=bool(raw.get("captions",True)),caption_override=override)

def clip_cues(analysis,cut):
    override=cut.get("caption_override")
    if override is None: return analysis["cues"]
    start=cut["start"]
    return [dict(start=c["start"]+start,end=c["end"]+start,text=c["text"]) for c in parse_revision(override,cut["end"]-start)]

def cancel_job(id):
    with LOCK:
        current=describe(id)
        event=CANCEL_EVENTS.get(id)
        if current["status"] in ("done","error","cancelled") or event is None: return current
        event.set()
        if current["status"]=="queued":
            update(id,status="cancelled",message="Cancelled before starting.")
        else:
            update(id,status="cancelling",message="Cancelling at the next safe checkpoint…")
        return describe(id)

def start_job(kind,body):
    with LOCK:
        if len(CANCEL_EVENTS)>=8: raise ValueError("Job queue is full. Wait for an active job or cancel a queued job.")
        require_space(DATA,0)
        job=uid(); folder=path_for("jobs",job); folder.mkdir(parents=True)
        save(folder/"job.json",dict(id=job,kind=kind,status="queued",progress=0,message="Queued",created=time.time()))
        event=threading.Event()
        CANCEL_EVENTS[job]=event
    def worker():
        def progress(n,msg):
            with LOCK:
                check()
                update(job,progress=n,message=msg,status="running")
        try:
            progress(2,"Starting")
            if kind=="voice-preview":
                progress(25,"Synthesizing voice sample")
                text=str(body.get("text") or SAMPLE_TEXT)[:240]
                result=synthesize(text,folder/"voice-preview.wav",voice=str(body.get("voice","slt")),rate=body.get("rate",1),model_dir=DATA/"voices")
                result.update(url=f"/media/jobs/{job}/voice-preview.wav",title=result["voice"]+" preview")
            elif kind=="voice-download":
                progress(10,"Downloading the selected Piper voice from its upstream catalog")
                models=download_pack(body.get("model",""),DATA/"voices",body.get("license_accepted",False))
                result=dict(title="Local voice installed",models=models,voices=catalog(DATA/"voices"))
            elif kind=="speech-download":
                result=download_model(body.get("model",""),DATA/"speech-models",body.get("license_accepted",False),progress)
                result["title"]="Local speech model installed"
            elif kind=="review":
                video,subtitle,source=review_target(body)
                report=inspect_output(video,subtitle,progress)
                progress(90,"Packing verified output and review report")
                delivery(folder,video,subtitle,report)
                result=dict(title="Output review · "+source["result"].get("title","Short"),report=report,zip=f"/media/jobs/{job}/delivery.zip",report_url=f"/media/jobs/{job}/review.json")
            elif kind=="project-package":
                project=project_store().get(body["project"])
                count=build_project(project,folder/"project.zip",source_for,progress)
                result=dict(title="Portable project · "+project["name"],media_count=count,zip=f"/media/jobs/{job}/project.zip")
            elif kind=="draft":
                progress(10,"Drafting with your local model")
                result=dict(script=draft_script(str(body.get("topic","")),str(body.get("model","")),body.get("duration",45),str(body.get("instructions","")),language=body.get("language","en")))
            elif kind=="publish-kit":
                title=str(body.get("title",""))[:120]; script=str(body.get("script",""))[:2400]
                result=publishing_copy(title,script,body.get("language","en"))
                clip=None
                if body.get("render"):
                    clip=path_for("jobs",body["render"])/"short.mp4"
                    if not clip.is_file(): raise ValueError("Render the video first or select a plain cover.")
                progress(50,"Designing cover")
                cover_image(folder/"cover.jpg",title,body.get("theme","slate"),clip,body.get("at",0))
                copy="\n".join(result["titles"])+"\n\n"+result["description"]
                (folder/"publishing.txt").write_text(copy,encoding="utf-8")
                result.update(cover=f"/media/jobs/{job}/cover.jpg",copy=f"/media/jobs/{job}/publishing.txt",title=title)
            elif kind=="analyze":
                src,meta=source_for(body["source"])
                if meta["kind"]!="video": raise ValueError("Select a source video.")
                info=probe(src)
                if not info["width"] or info["duration"]>MAX_DURATION: raise ValueError("Select a video no longer than 2 hours.")
                progress(10,"Measuring audio and visual changes")
                changes,power=sample_signals(src,info)
                cues=[]
                if body.get("subtitle"):
                    p,submeta=source_for(body["subtitle"]);
                    if submeta["kind"]!="subtitle": raise ValueError("Select an SRT subtitle file.")
                    cues=parse_subtitles(p.read_text(encoding="utf-8-sig",errors="replace"))
                    if not cues: raise ValueError("No valid SRT cues were found.")
                elif body.get("model"):
                    progress(40,"Transcribing with local Whisper model")
                    cues=transcribe_local(src,resolve_model(body["model"],DATA/"speech-models"),body.get("language") or None)
                progress(78,"Ranking candidate clips")
                cuts=find_highlights(info["duration"],changes,power,cues,length=body.get("length",30),limit=body.get("limit",5),focus=str(body.get("focus",""))[:200],strategy=body.get("strategy","balanced"))
                progress(86,"Preparing candidate thumbnails")
                for i,cut in enumerate(cuts):
                    name=f"thumb-{i+1:02}.jpg"
                    try:
                        thumbnail(src,folder/name,min(info["duration"]-.05,cut["start"]+min(1.5,(cut["end"]-cut["start"])/2)))
                        cut["thumbnail"]=f"/media/jobs/{job}/{name}"
                    except JobCancelled: raise
                    except RuntimeError: pass
                overview=signal_overview(changes,power)
                # Activity scores are heuristic, not probability estimates. Keep weak ranges as manual alternatives.
                for cut in cuts:
                    cut["evidence"]="promising" if cut["score"]>=50 else "review" if cut["score"]>0 else "manual"
                save(folder/"analysis.json",dict(source=body["source"],cues=cues,info=info,cuts=cuts,overview=overview))
                result=dict(info=info,cuts=cuts,overview=overview,mode="Transcript + audio + visual" if cues else "Audio + visual",cue_count=len(cues),promising_count=sum(c["evidence"]=="promising" for c in cuts),source=body["source"],name=meta["name"])
            elif kind in ("export","clip-preview","batch-export"):
                analysis=load(path_for("jobs",body["analysis"])/"analysis.json")
                src,_=source_for(analysis["source"])
                if kind=="batch-export":
                    entries=body.get("clips",[])
                    if not isinstance(entries,list) or not 1<=len(entries)<=12: raise ValueError("Queue 1–12 clips.")
                    cuts=[clip_options(row,analysis["info"]["duration"]) for row in entries]
                    if sum(c["end"]-c["start"] for c in cuts)>600: raise ValueError("Batch duration may not exceed 10 minutes.")
                    exported=[]
                    for i,cut in enumerate(cuts,1):
                        progress(5+int((i-1)*84/len(cuts)),f"Rendering clip {i} of {len(cuts)}")
                        stem=f"clip-{i:02}"
                        cues=clip_cues(analysis,cut)
                        options={k:v for k,v in cut.items() if k!="caption_override"}
                        frame=export_clip(src,folder/(stem+".mp4"),cues=cues,**options)
                        write_srt(cues,folder/(stem+".srt"),cut["start"],cut["end"])
                        exported.append(dict(index=i,filename=stem+".mp4",srt=stem+".srt",**options,caption_revised=cut["caption_override"] is not None,**{k:v for k,v in frame.items() if k not in options}))
                    progress(93,"Packing individual clips and captions")
                    manifest=dict(source=analysis["source"],clips=exported)
                    save(folder/"manifest.json",manifest)
                    with zipfile.ZipFile(folder/"clips.zip","w",zipfile.ZIP_STORED) as z:
                        for row in exported:
                            for k in ("filename","srt"): z.write(folder/row[k],row[k])
                        z.write(folder/"manifest.json","manifest.json")
                    result=dict(title=f"{len(exported)} exported clips",analysis=body["analysis"],zip=f"/media/jobs/{job}/clips.zip",clips=[dict(**row,url=f"/media/jobs/{job}/{row['filename']}",subtitle=f"/media/jobs/{job}/{row['srt']}") for row in exported])
                else:
                    cut=clip_options(body,analysis["info"]["duration"])
                    preview=kind=="clip-preview"
                    progress(20,"Encoding 540p review preview" if preview else "Framing video and encoding MP4")
                    cues=clip_cues(analysis,cut)
                    frame_result=export_clip(src,folder/"short.mp4",cues=cues,preview=preview,**{k:v for k,v in cut.items() if k!="caption_override"})
                    write_srt(cues,folder/"short.srt",cut["start"],cut["end"])
                    result=dict(url=f"/media/jobs/{job}/short.mp4",srt=f"/media/jobs/{job}/short.srt",duration=probe(folder/"short.mp4")["duration"],title="Clip review preview" if preview else "Clipped Short",preview=preview,start=cut["start"],end=cut["end"],analysis=body["analysis"],**frame_result)
            elif kind=="create":
                title=str(body.get("title","")).strip()[:120]
                script=str(body.get("script","")).strip()
                if not title: raise ValueError("Enter a video title.")
                voice=body.get("voice","slt")
                voice= str(voice)
                rate=sanitize_rate(body.get("voice_rate",1))
                if not body.get("voiceover"): choose_voice(voice,DATA/"voices")
                caption_style=str(body.get("caption_style","editorial"))
                if caption_style not in CAPTION_STYLES: raise ValueError("Unknown caption style.")
                brand=str(body.get("brand","")).strip()[:40]
                music=None
                if body.get("music"):
                    music,mmeta=source_for(body["music"])
                    if mmeta["kind"]!="audio": raise ValueError("Invalid music track.")
                level=music_level(body.get("music_volume",.12))
                assets=[]
                for aid in body.get("assets",[])[:10]:
                    asset,ameta=source_for(aid)
                    if ameta["kind"]!="asset": raise ValueError("Invalid scene asset.")
                    assets.append(asset)
                voiceover=None
                if body.get("voiceover"):
                    voiceover,vmeta=source_for(body["voiceover"])
                    if vmeta["kind"]!="audio": raise ValueError("Invalid voice track.")
                timeline=body.get("timeline")
                if timeline is not None:
                    if not isinstance(timeline,list) or not 1<=len(timeline)<=10: raise ValueError("Timeline must have 1–10 scenes.")
                    for row in timeline:
                        if not isinstance(row,dict) or not isinstance(row.get("text"),str): raise ValueError("Invalid timeline scene.")
                        idx=row.get("asset")
                        if idx is not None and (type(idx) is not int or not 0<=idx<len(assets)): raise ValueError("Invalid scene media index.")
                result=render_short(folder/"short.mp4",title,script,assets=assets,voiceover=voiceover,voice_rate=rate,model_dir=DATA/"voices",caption_style=caption_style,brand=brand,opening=bool(body.get("opening",False)),music=music,music_volume=level,mastering=bool(body.get("mastering",True)),theme=body.get("theme","slate"),voice=voice,duration=max(15,min(90,int(body.get("duration",40)))),quality=body.get("quality","1080"),captions=bool(body.get("captions",True)),progress=progress,timeline=timeline,motion=body.get("motion","none"),transition=body.get("transition","cut"),scene_pause=body.get("scene_pause",.25),caption_position=body.get("caption_position","safe"),caption_size=body.get("caption_size","standard"),timing_model=resolve_model(body.get("timing_model",""),DATA/"speech-models"),timing_language=str(body.get("language","")))
                result.update(title=title,url=f"/media/jobs/{job}/short.mp4",srt=f"/media/jobs/{job}/short.srt",master_id=job)
            elif kind=="caption-revise":
                previous=describe(body["render"])
                if previous.get("status")!="done" or previous.get("kind") not in ("create","caption-revise"):
                    raise ValueError("Select a completed Short render.")
                old=previous["result"]; master_id=old.get("master_id",previous["id"])
                original=describe(master_id)
                if original.get("kind")!="create" or original.get("status")!="done": raise ValueError("Invalid clean master.")
                clean=path_for("jobs",master_id)/"clean-master.mp4"
                if not clean.is_file(): raise ValueError("Render this project in v0.5 or newer to edit captions.")
                duration=probe(clean)["duration"]
                style=str(body.get("caption_style",old.get("caption_style","editorial")))
                if style not in CAPTION_STYLES: raise ValueError("Unknown caption style.")
                opts=caption_settings(body.get("caption_position","safe"),body.get("caption_size","standard"))
                cues=parse_revision(body.get("srt",""),duration)
                write_srt(cues,folder/"short.srt")
                progress(30,"Applying revised typography to clean master")
                burn=bool(body.get("captions",True))
                with tempfile.TemporaryDirectory() as tmp:
                    ass=Path(tmp)/"captions.ass"
                    write_ass(cues,ass,title=original["result"]["title"],brand=original["result"].get("brand",""),caption_style=style,captions=burn,opening=original["result"].get("opening",False),total=duration,**opts)
                    burn_ass(clean,folder/"short.mp4",ass)
                result={**old,**opts,"caption_style":style,"subtitle":"manually revised SRT timing","duration":probe(folder/"short.mp4")["duration"],"caption_editable":True,"master_id":master_id,"url":f"/media/jobs/{job}/short.mp4","srt":f"/media/jobs/{job}/short.srt"}
            else: raise ValueError("Unknown job type.")
            with LOCK:
                check()
                update(job,status="done",progress=100,message="Ready",result=result)
        except Exception as e:
            with LOCK:
                if event.is_set() or isinstance(e,JobCancelled):
                    for item in folder.iterdir():
                        if item.is_file() and item.name!="job.json": item.unlink(missing_ok=True)
                    update(job,status="cancelled",message="Job cancelled; partial outputs removed.")
                else:
                    for item in folder.iterdir():
                        if item.is_file() and item.name!="job.json": item.unlink(missing_ok=True)
                    update(job,status="error",message=str(e)[-1200:])
        finally:
            with LOCK: CANCEL_EVENTS.pop(job,None)
    def work():
        with scope(event): worker()
    POOL.submit(work)
    return job

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def security_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
    def local_request(self):
        host=self.headers.get("Host","")
        origin=self.headers.get("Origin")
        fetch=self.headers.get("Sec-Fetch-Site")
        return bool(re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?",host,re.I)) and (not origin or origin in ("http://"+host,"https://"+host)) and fetch not in ("cross-site","same-site")

    def json(self, data, status=200):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.security_headers(); self.end_headers(); self.wfile.write(raw)
    def fail(self,e,status=400): self.json({"error":str(e)},status)
    def file(self,path,download=False):
        if not path.is_file(): return self.fail("File not found",404)
        size=path.stat().st_size; start,end=0,size-1; status=200
        rang=self.headers.get("Range")
        if rang:
            m=re.fullmatch(r"bytes=(\d*)-(\d*)",rang)
            if not m or not (m[1] or m[2]):
                self.send_response(416); self.send_header("Content-Range",f"bytes */{size}"); self.end_headers(); return
            start=int(m[1]) if m[1] else max(0,size-int(m[2])); end=min(size-1,int(m[2])) if m[1] and m[2] else size-1
            if not 0<=start<=end:
                self.send_response(416); self.send_header("Content-Range",f"bytes */{size}"); self.end_headers(); return
            status=206
        self.send_response(status); self.send_header("Content-Type",mimetypes.guess_type(path.name)[0] or "application/octet-stream"); self.send_header("Content-Length",str(max(0,end-start+1))); self.send_header("Accept-Ranges","bytes"); self.security_headers()
        if status==206: self.send_header("Content-Range",f"bytes {start}-{end}/{size}")
        if download: self.send_header("Content-Disposition",f'attachment; filename="{path.name}"')
        self.end_headers()
        try:
            with path.open("rb") as f:
                f.seek(start); left=end-start+1
                while left>0:
                    chunk=f.read(min(left,1024*1024))
                    if not chunk: break
                    self.wfile.write(chunk); left-=len(chunk)
        except (BrokenPipeError,ConnectionResetError): pass
    def do_GET(self):
        if not self.local_request():
            return self.fail("Only local requests are accepted.",403)
        u=urlparse(self.path); parts=unquote(u.path).strip("/").split("/")
        try:
            if u.path=="/api/status": return self.json(dict(version=__version__,ffmpeg=bool(shutil.which(os.environ.get("FFMPEG","ffmpeg"))),ffprobe=bool(shutil.which(os.environ.get("FFPROBE","ffprobe"))),voices=catalog(DATA/"voices"),capabilities=dict(face_tracking=face_available(),word_timing=importlib.util.find_spec("faster_whisper") is not None),backgrounds=BACKGROUNDS))
            if u.path=="/api/diagnostics": return self.json(check_system(DATA))
            if u.path=="/api/voices": return self.json(catalog(DATA/"voices"))
            if u.path=="/api/voices/catalog": return self.json(dict(models=curated_catalog(DATA/"voices"),download_available=importlib.util.find_spec("piper_tts") is not None))
            if u.path=="/api/speech/catalog": return self.json(dict(models=speech_catalog(DATA/"speech-models"),download_available=importlib.util.find_spec("faster_whisper") is not None))
            if u.path=="/api/projects": return self.json(project_store().list())
            if len(parts)==4 and parts[:2]==["api","analysis"] and parts[3]=="captions":
                analysis=load(path_for("jobs",parts[2])/"analysis.json")
                q=parse_qs(u.query);cut=clip_options(dict(start=q["start"][0],end=q["end"][0]),analysis["info"]["duration"])
                return self.json(dict(srt=srt_text(analysis["cues"],cut["start"],cut["end"])))
            if len(parts)==3 and parts[:2]==["api","projects"]: return self.json(project_store().get(parts[2]))
            if len(parts)==3 and parts[:2]==["api","uploads"]:
                _,meta=source_for(parts[2]); return self.json(meta)
            if u.path=="/api/jobs":
                jobs=[]
                for p in (DATA/"jobs").glob("*/job.json"):
                    try: jobs.append(load(p))
                    except Exception: continue
                return self.json(sorted(jobs,key=lambda a:a["created"],reverse=True)[:100])
            if len(parts)==3 and parts[:2]==["api","jobs"]: return self.json(describe(parts[2]))
            if len(parts)==3 and parts[:2]==["media","uploads"]:
                p,meta=source_for(parts[2])
                if meta.get("kind") not in {"video","asset","audio"}: return self.fail("Invalid preview.",404)
                return self.file(p)
            if len(parts)==4 and parts[:2]==["media","jobs"] and (parts[3] in {"short.mp4","short.srt","voice-preview.wav","cover.jpg","publishing.txt","clips.zip","manifest.json","delivery.zip","review.json","project.zip"} or re.fullmatch(r"(?:thumb-\d{2}\.jpg|clip-\d{2}\.(?:mp4|srt))",parts[3])): return self.file(path_for("jobs",parts[2])/parts[3],download="download" in parse_qs(u.query,keep_blank_values=True))
            path=(WEB/("index.html" if u.path=="/" else unquote(u.path).lstrip("/"))).resolve()
            if WEB not in path.parents: return self.fail("Invalid path.",404)
            return self.file(path)
        except (FileNotFoundError,KeyError): return self.fail("Not found.",404)
        except Exception as e: return self.fail(e)
    def do_POST(self):
        u=urlparse(self.path)
        # Local-only server; reject cross-origin browser requests and DNS rebinding.
        if not self.local_request():
            return self.fail("Only same-origin local requests are accepted.",403)
        folder=None
        try:
            length=int(self.headers.get("Content-Length","0"))
            if u.path=="/api/voices/import":
                if not 0<length<=MAX_PACK: raise ValueError("Voice pack must be a ZIP of at most 350 MB.")
                require_space(DATA,length+MAX_PACK)
                with tempfile.TemporaryDirectory() as tmp:
                    archive=Path(tmp)/"voice-pack.zip"
                    with archive.open("wb") as f:
                        remaining=length
                        while remaining:
                            chunk=self.rfile.read(min(1024*1024,remaining))
                            if not chunk: raise ValueError("Incomplete voice pack upload.")
                            f.write(chunk);remaining-=len(chunk)
                    with LOCK: models=import_pack(archive,DATA/"voices")
                return self.json(dict(models=models,voices=catalog(DATA/"voices")))
            if u.path=="/api/projects/import":
                if not 0<length<=MAX_BUNDLE+MAX_MANIFEST+65536: raise ValueError("Project ZIP exceeds 4 GiB of source media.")
                require_space(DATA,length)
                with tempfile.TemporaryDirectory(dir=DATA) as tmp:
                    archive=Path(tmp)/"project.zip"
                    with archive.open("wb") as f:
                        remaining=length
                        while remaining:
                            chunk=self.rfile.read(min(1024*1024,remaining))
                            if not chunk: raise ValueError("Incomplete project upload.")
                            f.write(chunk); remaining-=len(chunk)
                    project=restore_project(archive,DATA/"uploads",project_store(),validate_upload)
                return self.json(project)
            if u.path=="/api/upload":
                q=parse_qs(u.query); name=Path(q.get("name",[""])[0]).name; ext=Path(name).suffix.lower(); kind=q.get("kind",["video"])[0]
                allowed={"video":MEDIA_EXT,"subtitle":{".srt"},"asset":MEDIA_EXT|IMAGE_EXT,"audio":AUDIO_EXT}
                if kind not in allowed or ext not in allowed[kind]:
                    raise ValueError("Choose a supported media or SRT file.")
                if not 0<length<=(5*1024**2 if kind=="subtitle" else MAX_UPLOAD): raise ValueError("Upload exceeds size limit or is empty.")
                require_space(DATA,length)
                id=uid(); folder=path_for("uploads",id); folder.mkdir(parents=True)
                path=folder/("source"+ext)
                with path.open("wb") as f:
                    remaining=length
                    while remaining:
                        chunk=self.rfile.read(min(1024*1024,remaining))
                        if not chunk: raise ValueError("Incomplete upload.")
                        f.write(chunk); remaining-=len(chunk)
                info=validate_upload(path,kind)
                meta=dict(id=id,name=name,filename=path.name,kind=kind,info=info)
                save(folder/"meta.json",meta)
                return self.json(meta)
            parts=unquote(u.path).strip("/").split("/")
            if len(parts)==4 and parts[:2]==["api","jobs"] and parts[3]=="cancel":
                if not 0<=length<=1000: raise ValueError("Invalid cancellation request.")
                if length: self.rfile.read(length)
                return self.json(cancel_job(parts[2]))
            if u.path=="/api/projects/save":
                if not 0<length<=1000000: raise ValueError("Invalid project request size.")
                body=json.loads(self.rfile.read(length))
                return self.json(project_store().put(body,lambda id:source_for(id)[1],describe))
            if u.path in ("/api/analyze","/api/export","/api/create","/api/draft","/api/voice-preview","/api/publish-kit","/api/clip-preview","/api/batch-export","/api/caption-revise","/api/voice-download","/api/speech-download","/api/review","/api/project-package"):
                if not 0<length<=1000000: raise ValueError("Invalid request size.")
                body=json.loads(self.rfile.read(length))
                return self.json({"id":start_job(u.path.rsplit("/",1)[1],body)},202)
            return self.fail("Unknown endpoint.",404)
        except Conflict as e: return self.fail(e,409)
        except Exception as e:
            if folder and folder.exists(): shutil.rmtree(folder,ignore_errors=True)
            return self.fail(e)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=8765);p.add_argument("--no-browser",action="store_true");p.add_argument("--check",action="store_true",help="Test local rendering and storage, then exit."); args=p.parse_args()
    if args.check:
        report=check_system(DATA);print(json.dumps(report,indent=2,ensure_ascii=False));raise SystemExit(0 if report["ready"] else 1)
    try:
        with workspace_lock(DATA): serve(args)
    except WorkspaceBusy as error:
        print(str(error),flush=True);raise SystemExit(1)

def serve(args):
    # Bind before marking old jobs interrupted. If the port is in use, leave project state untouched.
    try: server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    except OSError as e:
        print("Studio could not start on this port. Close the other program or choose --port.",flush=True);raise SystemExit(1) from e
    for folder in ("jobs","uploads","voices","projects"): (DATA/folder).mkdir(parents=True,exist_ok=True)
    for path in (DATA/"jobs").glob("*/job.json"):
        try:
            data=load(path)
            if data["status"] in ("running","queued","cancelling"): data.update(status="error",message="Interrupted by application restart"); save(path,data)
        except Exception: pass
    print(f"Open Shorts Studio {__version__} • http://127.0.0.1:{args.port}",flush=True)
    if not args.no_browser: threading.Timer(.4,lambda:webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        # Stop active media work before releasing the workspace lock.
        with LOCK:
            for event in CANCEL_EVENTS.values():event.set()
        server.server_close()
        POOL.shutdown(wait=True,cancel_futures=False)
if __name__=="__main__": main()
