"""Curated, opt-in, version-pinned Whisper models. Inference stays on the device."""
from __future__ import annotations
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path
from .cancel import check
from .diagnostics import require_space
from .media import run

# Exact revisions and payload sizes from the upstream Systran model repository.
MODELS = {
    "tiny": ("d90ca5fe260221311c53c58e660288d3deb8d356", 75538270, 2249, "Compact / fast"),
    "base": ("ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66", 145217532, 2309, "Balanced"),
    "small": ("536b0662742c02347bc0e980a01041f333bce120", 483546902, 2370, "Higher accuracy"),
}
def files_for(name):
    revision, size, cfg, label = MODELS[name]
    return {"model.bin":size,"config.json":cfg,"tokenizer.json":2203239,"vocabulary.txt":459861}

def ready(root,name):
    if name not in MODELS:return False
    root=Path(root).resolve();p=root/name
    return p.is_dir() and not p.is_symlink() and all((p/f).is_file() and not (p/f).is_symlink() and (p/f).stat().st_size==size for f,size in files_for(name).items())

def catalog(root):
    return [dict(id=name,label=entry[3],bytes=sum(files_for(name).values()),installed=ready(root,name),
                model_url=f"https://huggingface.co/Systran/faster-whisper-{name}/tree/{entry[0]}") for name,entry in MODELS.items()]

def resolve_model(value,root):
    """Preserve expert custom paths; managed identifiers can never escape their root."""
    text=str(value or "").strip()
    if not text.startswith("managed:"):return text
    name=text.removeprefix("managed:")
    if not ready(root,name):raise ValueError("Install the selected speech model in My Library first.")
    return str(Path(root).resolve()/name)

def download_model(name,root,accepted=False,progress=lambda *args:None):
    if accepted is not True:raise ValueError("Review the selected model card and accept its license before downloading.")
    if not isinstance(name,str) or name not in MODELS:raise ValueError("Choose a model from the speech model catalog.")
    if importlib.util.find_spec("faster_whisper") is None:raise ValueError("Install the optional speech recognition engine first.")
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True);dest=root/name
    if dest.exists() or dest.is_symlink():raise ValueError("Model folder already exists. Existing model files were not changed.")
    revision=MODELS[name][0];expected=files_for(name)
    require_space(root,2*sum(expected.values()))
    progress(12,"Downloading the selected public speech model")
    # The subprocess provides cancellation and a bounded download time. No token or transcript is sent.
    code=("import sys; from huggingface_hub import snapshot_download; "
          "snapshot_download(repo_id=sys.argv[1], revision=sys.argv[2], "
          "local_dir=sys.argv[3], allow_patterns=sys.argv[4:], token=False, max_workers=2)")
    with tempfile.TemporaryDirectory(prefix=".speech-",dir=root) as stage:
        stage=Path(stage)
        run([sys.executable,"-c",code,f"Systran/faster-whisper-{name}",revision,str(stage),*expected],timeout=1800)
        check()
        if any(not (stage/f).is_file() or (stage/f).is_symlink() or (stage/f).stat().st_size!=size for f,size in expected.items()):
            raise ValueError("Speech model download is incomplete or has an unexpected file size.")
        progress(86,"Verifying model can load locally")
        run([sys.executable,"-c","import sys; from faster_whisper import WhisperModel; WhisperModel(sys.argv[1],device='cpu',compute_type='int8',local_files_only=True)",str(stage)],timeout=180)
        check()
        if dest.exists() or dest.is_symlink():raise ValueError("Model folder already exists.")
        publish=stage/"payload";publish.mkdir()
        for file in expected:shutil.move(stage/file,publish/file)
        publish.rename(dest)
    return {"id":name,"reference":"managed:"+name,"models":catalog(root)}
