"""Portable editable inputs, with strict archive validation and fresh local IDs on import."""
from __future__ import annotations
import hashlib,json,stat,zipfile,uuid,copy,shutil
from pathlib import Path
from .projects import MEDIA_KEYS,require_id,normalize_snapshot
from .cancel import check

MAX_BUNDLE=4*1024**3
MAX_MANIFEST=1024**2
MAX_ASSET=2*1024**3
EXTENSIONS={"video":{".mp4",".mov",".mkv",".webm",".avi",".m4v"},"asset":{".mp4",".mov",".mkv",".webm",".avi",".m4v",".jpg",".jpeg",".png",".webp"},"audio":{".wav",".mp3",".m4a",".aac",".ogg",".flac"},"subtitle":{".srt"}}

def portable_snapshot(snapshot):
    snapshot=copy.deepcopy(snapshot)
    for key in ("analysis","render","publish","batch","selected"): snapshot[key]=None
    snapshot["queue"]=[];snapshot["clip_drafts"]=[]
    for field in ("caption-draft","timing-model","model-path","ollama-model","start-time","end-time"):
        snapshot.get("fields",{}).pop(field,None)
    if snapshot.get("fields",{}).get("cover-source")=="frame": snapshot["fields"]["cover-source"]="plain"
    return snapshot

def refs(snapshot):
    found={}
    def add(id,kind):
        if id is None:return
        require_id(id)
        if id in found and found[id]!=kind: raise ValueError("Conflicting source types.")
        found[id]=kind
    for id in snapshot.get("assets",[]): add(id,"asset")
    for key,kind in MEDIA_KEYS.items(): add(snapshot.get(key),kind)
    if len(found)>14:raise ValueError("Too many portable media files.")
    return found

def transfer(src,dst,limit):
    h=hashlib.sha256();size=0
    while True:
        check();block=src.read(1024*1024)
        if not block:break
        size+=len(block)
        if size>limit:raise ValueError("Media exceeds archive limit.")
        dst.write(block);h.update(block)
    return size,h.hexdigest()

def build(project,archive,lookup,progress=lambda *a:None):
    snapshot=portable_snapshot(project["snapshot"]); sources=refs(snapshot); assets=[]; total=0
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_STORED) as z:
        for i,(id,kind) in enumerate(sources.items()):
            check();path,meta=lookup(id);path=Path(path)
            ext=path.suffix.lower();n=path.stat().st_size
            if meta["kind"]!=kind or ext not in EXTENSIONS[kind] or not 0<n<=MAX_ASSET or (kind=="subtitle" and n>5*1024**2):raise ValueError("Invalid project media.")
            total+=n
            if total>MAX_BUNDLE:raise ValueError("Project media exceeds 4 GiB.")
            progress(10+int(80*i/max(1,len(sources))),"Copying source "+str(i+1)+" of "+str(len(sources)))
            entry="media/"+id+ext
            with path.open("rb") as src,z.open(entry,"w",force_zip64=True) as dst: size,digest=transfer(src,dst,n)
            if size!=n:raise ValueError("A source file changed while packaging.")
            assets.append(dict(id=id,kind=kind,name=str(meta["name"])[:255],entry=entry,size=size,sha256=digest))
        manifest=dict(schema=1,name=project["name"],snapshot=snapshot,media=assets)
        payload=json.dumps(manifest,ensure_ascii=False,allow_nan=False).encode()
        if len(payload)>MAX_MANIFEST:raise ValueError("Project manifest too large.")
        z.writestr("manifest.json",payload)
    return len(sources)

def restore(archive,uploads,store,validate):
    """validate(path,kind) must inspect actual unpacked media before registering it."""
    created=[]; remap={}; metadata={}
    try:
        with zipfile.ZipFile(archive) as z:
            infos=z.infolist(); names=[i.filename for i in infos]
            if len(names)>15 or len(set(names))!=len(names) or "manifest.json" not in names: raise ValueError("Invalid project package entries.")
            if any(i.is_dir() or stat.S_ISLNK(i.external_attr>>16) or i.flag_bits&1 for i in infos):raise ValueError("Unsupported archive entry.")
            if z.getinfo("manifest.json").file_size>MAX_MANIFEST or sum(i.file_size for i in infos)>MAX_BUNDLE+MAX_MANIFEST:raise ValueError("Project package too large.")
            m=json.loads(z.read("manifest.json"))
            if not isinstance(m,dict) or m.get("schema")!=1 or not isinstance(m.get("snapshot"),dict) or not isinstance(m.get("media"),list):raise ValueError("Unsupported project package.")
            snapshot=portable_snapshot(m["snapshot"]); sources=refs(snapshot); expected={"manifest.json"}; entries={}
            for row in m["media"]:
                id=require_id(row["id"]);kind=row["kind"];entry=row["entry"]
                if id in entries or sources.get(id)!=kind or not isinstance(entry,str):raise ValueError("Unexpected project media reference.")
                ext=Path(entry).suffix.lower()
                if ext not in EXTENSIONS[kind] or entry!="media/"+id+ext or entry not in names:raise ValueError("Invalid archive media path.")
                size=row["size"];digest=row["sha256"]; name=row["name"]
                if type(size) is not int or not 0<size<=(5*1024**2 if kind=="subtitle" else MAX_ASSET) or z.getinfo(entry).file_size!=size or not isinstance(digest,str) or len(digest)!=64 or not isinstance(name,str) or len(name)>255:raise ValueError("Invalid archive media metadata.")
                expected.add(entry);entries[id]=(row,ext)
            if set(names)!=expected or set(entries)!=set(sources):raise ValueError("Package media does not match its manifest.")
            # Reserve actual validated uncompressed media rather than the maximum ZIP limit.
            from .diagnostics import require_space
            require_space(Path(uploads),sum(row["size"] for row,_ in entries.values()))
            # Validate project settings before writing files.
            normalized=normalize_snapshot(snapshot,lambda id:{"kind":sources[id]},lambda _: {})
            name=m.get("name")
            if not isinstance(name,str) or not name.strip() or len(name)>120:raise ValueError("Invalid project name.")
            for id,(row,ext) in entries.items():
                new=uuid.uuid4().hex;folder=Path(uploads)/new;folder.mkdir(parents=True);created.append(folder)
                path=folder/("source"+ext)
                with z.open(row["entry"]) as src,path.open("wb") as dst:size,digest=transfer(src,dst,row["size"])
                if size!=row["size"] or digest!=row["sha256"]:raise ValueError("Project source checksum mismatch.")
                kind=row["kind"];info=validate(path,kind)
                meta=dict(id=new,name=row["name"],filename=path.name,kind=kind,info=info)
                (folder/"meta.json").write_text(json.dumps(meta,ensure_ascii=False),encoding="utf-8");remap[id]=new;metadata[new]=meta
            normalized["assets"]=[remap[id] for id in normalized["assets"]]
            for key in MEDIA_KEYS:
                if normalized[key]:normalized[key]=remap[normalized[key]]
            return store.put(dict(name=name,snapshot=normalized),metadata.__getitem__,lambda _: {})
    except Exception:
        for folder in created:shutil.rmtree(folder,ignore_errors=True)
        raise
