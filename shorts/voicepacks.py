"""Safe local import of user-supplied Piper model/config pairs, without execution."""
from __future__ import annotations
import json, re, shutil, tempfile, zipfile, stat
from pathlib import Path
MAX_PACK=350*1024**2
MAX_CONFIG=2*1024**2
SAFE=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}")

def import_pack(archive, root):
    root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp); entries={}; total=0
        for i in z.infolist():
            if i.is_dir(): continue
            name=i.filename
            if "/" in name or "\\" in name or name in entries or stat.S_ISLNK(i.external_attr>>16):
                raise ValueError("Voice packs must contain unique, flat, regular files.")
            if not (name.endswith(".onnx") or name.endswith(".onnx.json")):
                raise ValueError("Only .onnx and matching .onnx.json files are accepted.")
            stem=name.removesuffix(".json").removesuffix(".onnx")
            if not SAFE.fullmatch(stem) or i.file_size<=0 or i.file_size>(MAX_CONFIG if name.endswith(".json") else MAX_PACK):
                raise ValueError("Invalid model filename or size.")
            total+=i.file_size
            if total>MAX_PACK or len(entries)>=16: raise ValueError("Voice pack exceeds 350 MB or eight models.")
            entries[name]=i
        models=sorted(n for n in entries if n.endswith(".onnx"))
        if not models or len(entries)!=2*len(models) or any(n+".json" not in entries for n in models):
            raise ValueError("Every ONNX file needs its matching ONNX.JSON configuration.")
        if any((root/n).exists() or (root/n).is_symlink() for n in entries):
            raise ValueError("A model with that name already exists. Existing voices were not changed.")
        for n in models:
            try:
                cfg=json.loads(z.read(entries[n+".json"]))
                rate=cfg["audio"]["sample_rate"]
                if type(rate) is not int or not 8000<=rate<=96000 or not isinstance(cfg.get("phoneme_id_map"),dict):
                    raise ValueError("Invalid configuration.")
                speakers=cfg.get("num_speakers",1)
                if type(speakers) is not int or not 1<=speakers<=512: raise ValueError("Invalid speaker count.")
            except (ValueError,KeyError,TypeError,AttributeError) as exc:
                raise ValueError("Invalid Piper model configuration: "+n) from exc
        for name,entry in entries.items():
            with z.open(entry) as src,(stage/name).open("xb") as out:
                shutil.copyfileobj(src,out,1024*1024)
        # Do not replace existing voices. Config first; catalog only discovers complete pairs.
        installed=[]
        try:
            for name in sorted(entries,key=lambda n:not n.endswith(".json")):
                dest=root/name
                with dest.open("xb") as out:
                    installed.append(dest)
                    with (stage/name).open("rb") as src: shutil.copyfileobj(src,out,1024*1024)
        except Exception:
            for p in installed: p.unlink(missing_ok=True)
            raise
        return [n.removesuffix(".onnx") for n in models]

# Published model IDs in the upstream Piper catalog, not fabricated voices.
CURATED={
    "en_US-lessac-medium":("Lessac","English (US)","en/en_US/lessac/medium"),
    "en_US-amy-medium":("Amy","English (US)","en/en_US/amy/medium"),
    "en_US-ryan-medium":("Ryan","English (US)","en/en_US/ryan/medium"),
    "tr_TR-dfki-medium":("DFKI","Türkçe","tr/tr_TR/dfki/medium"),
    "tr_TR-fahrettin-medium":("Fahrettin","Türkçe","tr/tr_TR/fahrettin/medium"),
    "tr_TR-fettah-medium":("Fettah","Türkçe","tr/tr_TR/fettah/medium"),
}
def curated_catalog(root):
    root=Path(root)
    return [dict(id=k,name=v[0],language=v[1],quality="medium",license_url="https://huggingface.co/rhasspy/piper-voices/blob/main/"+v[2]+"/MODEL_CARD",installed=(root/(k+".onnx")).is_file() and (root/(k+".onnx.json")).is_file()) for k,v in CURATED.items()]

def download_pack(name,root,accepted=False):
    """Explicit opt-in only; use upstream downloader with the selected allowlisted ID."""
    import importlib.util,sys
    from .media import run
    if type(accepted) is not bool or not accepted: raise ValueError("Review the model card and confirm its license before downloading.")
    if name not in CURATED: raise ValueError("Choose a model from the curated voice catalog.")
    if importlib.util.find_spec("piper_tts") is None: raise ValueError("Install the optional Piper engine first.")
    if any((Path(root)/(name+ext)).exists() for ext in (".onnx",".onnx.json")): raise ValueError("This voice or a partial pair already exists.")
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        run([sys.executable,"-m","piper_tts.download_voices","--data-dir",str(tmp),name],timeout=600)
        archive=tmp/"pack.zip"
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_STORED) as z:
            for ext in (".onnx",".onnx.json"):
                file=tmp/(name+ext)
                if not file.is_file() or file.stat().st_size>MAX_PACK: raise ValueError("Download did not produce a supported model pair.")
                z.write(file,file.name)
        return import_pack(archive,root)
