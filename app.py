"""Run a private, local Open Shorts Studio instance (Python 3.10+)."""
from __future__ import annotations
import argparse, concurrent.futures, json, mimetypes, os, re, shutil, threading, time, uuid, webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
from shorts import __version__
from shorts.media import probe, sample_signals, find_highlights, parse_subtitles, transcribe_local, export_clip, write_srt, MAX_DURATION
from shorts.creator import render_short, BACKGROUNDS
from shorts.reframe import available as face_available
from shorts.publish import publishing_copy, cover_image
import importlib.util
from shorts.draft import draft_script
from shorts.voices import catalog, choose_voice, synthesize, SAMPLE_TEXT, sanitize_rate
from shorts.finish import CAPTION_STYLES, music_level
ROOT=Path(__file__).resolve().parent
WEB=ROOT/"web"
DATA=Path(os.environ.get("SHORTS_STUDIO_DATA",str(ROOT/"data"))).resolve()
MAX_UPLOAD=2*1024**3
MEDIA_EXT={".mp4",".mov",".mkv",".webm",".avi",".m4v"}
IMAGE_EXT={".jpg",".jpeg",".png",".webp"}
AUDIO_EXT={".wav",".mp3",".m4a",".aac",".ogg",".flac"}
LOCK=threading.RLock()
POOL=concurrent.futures.ThreadPoolExecutor(max_workers=1)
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
def start_job(kind,body):
    job=uid(); folder=path_for("jobs",job); folder.mkdir(parents=True)
    save(folder/"job.json",dict(id=job,kind=kind,status="queued",progress=0,message="Queued",created=time.time()))
    def work():
        def progress(n,msg): update(job,progress=n,message=msg,status="running")
        try:
            progress(2,"Starting")
            if kind=="voice-preview":
                progress(25,"Synthesizing voice sample")
                text=str(body.get("text") or SAMPLE_TEXT)[:240]
                result=synthesize(text,folder/"voice-preview.wav",voice=str(body.get("voice","slt")),rate=body.get("rate",1),model_dir=DATA/"voices")
                result.update(url=f"/media/jobs/{job}/voice-preview.wav",title=result["voice"]+" preview")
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
                info=probe(src)
                if not info["width"] or info["duration"]>MAX_DURATION: raise ValueError("Select a video no longer than 2 hours.")
                progress(10,"Measuring audio and visual changes")
                changes,power=sample_signals(src,info)
                cues=[]
                if body.get("subtitle"):
                    p,_=source_for(body["subtitle"]); cues=parse_subtitles(p.read_text(encoding="utf-8-sig",errors="replace"))
                    if not cues: raise ValueError("No valid SRT cues were found.")
                elif body.get("model"):
                    progress(40,"Transcribing with local Whisper model")
                    cues=transcribe_local(src,body["model"],body.get("language") or None)
                progress(78,"Ranking candidate clips")
                cuts=find_highlights(info["duration"],changes,power,cues,length=body.get("length",30),limit=body.get("limit",5),focus=str(body.get("focus",""))[:200],strategy=body.get("strategy","balanced"))
                save(folder/"analysis.json",dict(source=body["source"],cues=cues,info=info,cuts=cuts))
                result=dict(info=info,cuts=cuts, mode="Transcript + audio + visual" if cues else "Audio + visual",cue_count=len(cues),source=body["source"],name=meta["name"])
            elif kind=="export":
                analysis=load(path_for("jobs",body["analysis"])/"analysis.json")
                src,_=source_for(analysis["source"])
                start,end=float(body["start"]),float(body["end"])
                progress(20,"Framing video and encoding MP4")
                layout=body.get("layout","blur")
                if layout not in ("blur","crop","fit","face"): raise ValueError("Unknown framing mode.")
                style=body.get("caption_style","editorial")
                if style not in CAPTION_STYLES: raise ValueError("Unknown caption style.")
                frame_result=export_clip(src,folder/"short.mp4",start,end,layout=layout,cues=analysis["cues"],captions=bool(body.get("captions",True)),caption_style=style)
                write_srt(analysis["cues"],folder/"short.srt",start,end)
                result=dict(url=f"/media/jobs/{job}/short.mp4",srt=f"/media/jobs/{job}/short.srt",duration=probe(folder/"short.mp4")["duration"],title="Clipped Short",**frame_result)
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
                result=render_short(folder/"short.mp4",title,script,assets=assets,voiceover=voiceover,voice_rate=rate,model_dir=DATA/"voices",caption_style=caption_style,brand=brand,opening=bool(body.get("opening",False)),music=music,music_volume=level,mastering=bool(body.get("mastering",True)),theme=body.get("theme","slate"),voice=voice,duration=max(15,min(90,int(body.get("duration",40)))),quality=body.get("quality","1080"),captions=bool(body.get("captions",True)),progress=progress,timeline=timeline,motion=body.get("motion","none"),timing_model=str(body.get("timing_model","")),timing_language=str(body.get("language","")))
                result.update(title=title,url=f"/media/jobs/{job}/short.mp4",srt=f"/media/jobs/{job}/short.srt")
            else: raise ValueError("Unknown job type.")
            update(job,status="done",progress=100,message="Ready",result=result)
        except Exception as e:
            update(job,status="error",message=str(e)[-1200:])
    POOL.submit(work)
    return job

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def json(self, data, status=200):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(raw)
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
        self.send_response(status); self.send_header("Content-Type",mimetypes.guess_type(path.name)[0] or "application/octet-stream"); self.send_header("Content-Length",str(max(0,end-start+1))); self.send_header("Accept-Ranges","bytes"); self.send_header("X-Content-Type-Options","nosniff")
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
        if self.headers.get("Host","").split(":")[0] not in ("localhost","127.0.0.1"):
            return self.fail("Only local requests are accepted.",403)
        u=urlparse(self.path); parts=unquote(u.path).strip("/").split("/")
        try:
            if u.path=="/api/status": return self.json(dict(version=__version__,ffmpeg=bool(shutil.which(os.environ.get("FFMPEG","ffmpeg"))),ffprobe=bool(shutil.which(os.environ.get("FFPROBE","ffprobe"))),voices=catalog(DATA/"voices"),capabilities=dict(face_tracking=face_available(),word_timing=importlib.util.find_spec("faster_whisper") is not None),backgrounds=BACKGROUNDS))
            if u.path=="/api/voices": return self.json(catalog(DATA/"voices"))
            if u.path=="/api/jobs":
                jobs=[]
                for p in (DATA/"jobs").glob("*/job.json"):
                    try: jobs.append(load(p))
                    except Exception: continue
                return self.json(sorted(jobs,key=lambda a:a["created"],reverse=True)[:100])
            if len(parts)==3 and parts[:2]==["api","jobs"]: return self.json(describe(parts[2]))
            if len(parts)==3 and parts[:2]==["media","uploads"]:
                p,meta=source_for(parts[2])
                if meta.get("kind")!="video": return self.fail("Invalid preview.",404)
                return self.file(p)
            if len(parts)==4 and parts[:2]==["media","jobs"] and parts[3] in {"short.mp4","short.srt","voice-preview.wav","cover.jpg","publishing.txt"}: return self.file(path_for("jobs",parts[2])/parts[3],download="download" in parse_qs(u.query,keep_blank_values=True))
            path=(WEB/("index.html" if u.path=="/" else unquote(u.path).lstrip("/"))).resolve()
            if WEB not in path.parents: return self.fail("Invalid path.",404)
            return self.file(path)
        except (FileNotFoundError,KeyError): return self.fail("Not found.",404)
        except Exception as e: return self.fail(e)
    def do_POST(self):
        u=urlparse(self.path)
        # Local-only server; reject cross-origin browser requests and DNS rebinding.
        host=self.headers.get("Host","")
        origin=self.headers.get("Origin")
        if host.split(":")[0] not in ("localhost","127.0.0.1") or (origin and origin not in ("http://"+host,"https://"+host)):
            return self.fail("Only same-origin local requests are accepted.",403)
        folder=None
        try:
            length=int(self.headers.get("Content-Length","0"))
            if u.path=="/api/upload":
                q=parse_qs(u.query); name=Path(q.get("name",[""])[0]).name; ext=Path(name).suffix.lower(); kind=q.get("kind",["video"])[0]
                allowed={"video":MEDIA_EXT,"subtitle":{".srt"},"asset":MEDIA_EXT|IMAGE_EXT,"audio":AUDIO_EXT}
                if kind not in allowed or ext not in allowed[kind]:
                    raise ValueError("Choose a supported media or SRT file.")
                if not 0<length<=(5*1024**2 if kind=="subtitle" else MAX_UPLOAD): raise ValueError("Upload exceeds size limit or is empty.")
                id=uid(); folder=path_for("uploads",id); folder.mkdir(parents=True)
                path=folder/("source"+ext)
                with path.open("wb") as f:
                    remaining=length
                    while remaining:
                        chunk=self.rfile.read(min(1024*1024,remaining))
                        if not chunk: raise ValueError("Incomplete upload.")
                        f.write(chunk); remaining-=len(chunk)
                info={}
                if kind in ("video","audio") or (kind=="asset" and ext in MEDIA_EXT):
                    info=probe(path)
                    if kind=="audio":
                        if not info["audio"] or info["duration"]>180: raise ValueError("Voice track must contain audio and be 3 minutes or less.")
                    elif not info["width"] or info["duration"]>MAX_DURATION: raise ValueError("Video must contain a picture stream and be 2 hours or less.")
                elif kind=="asset":
                    from PIL import Image
                    with Image.open(path) as image:
                        if image.width*image.height>50_000_000: raise ValueError("Image exceeds 50 megapixels.")
                        info={"width":image.width,"height":image.height}; image.verify()
                meta=dict(id=id,name=name,filename=path.name,kind=kind,info=info)
                save(folder/"meta.json",meta)
                return self.json(meta)
            if u.path in ("/api/analyze","/api/export","/api/create","/api/draft","/api/voice-preview","/api/publish-kit"):
                if not 0<length<=100000: raise ValueError("Invalid request size.")
                body=json.loads(self.rfile.read(length))
                return self.json({"id":start_job(u.path.rsplit("/",1)[1],body)},202)
            return self.fail("Unknown endpoint.",404)
        except Exception as e:
            if folder and folder.exists(): shutil.rmtree(folder,ignore_errors=True)
            return self.fail(e)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--port",type=int,default=8765);p.add_argument("--no-browser",action="store_true"); args=p.parse_args()
    for folder in ("jobs","uploads","voices"): (DATA/folder).mkdir(parents=True,exist_ok=True)
    for path in (DATA/"jobs").glob("*/job.json"):
        try:
            data=load(path)
            if data["status"] in ("running","queued"): data.update(status="error",message="Interrupted by application restart"); save(path,data)
        except Exception: pass
    server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    print(f"Open Shorts Studio {__version__} • http://127.0.0.1:{args.port}",flush=True)
    if not args.no_browser: threading.Timer(.4,lambda:webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=="__main__": main()
