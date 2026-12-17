"""Build a clean distributable Windows installer ZIP from the checked source tree."""
import argparse,hashlib,tempfile,zipfile
from pathlib import Path
from install_windows import ROOT,__version__,BOOTSTRAP,verify_payload

def build(out):
    out=Path(out).resolve()
    out.parent.mkdir(parents=True,exist_ok=True)
    inputs=verify_payload(ROOT)+[Path(x) for x in (*BOOTSTRAP,"installer-manifest.json")]
    prefix="Open_Shorts_Studio_Windows/"
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(inputs,key=lambda p:p.as_posix()):z.write(ROOT/p,prefix+p.as_posix())
    with zipfile.ZipFile(out) as z,tempfile.TemporaryDirectory() as tmp:
        if z.testzip():raise RuntimeError("Installer ZIP integrity failed.")
        z.extractall(tmp);verify_payload(Path(tmp)/prefix)
    checksum=hashlib.file_digest(out.open("rb"),"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".sha256").write_text(checksum+"  "+out.name+"\n",encoding="ascii")
    return out

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",nargs="?",default=f"Open_Shorts_Studio_Windows_v{__version__}.zip")
    print(build(parser.parse_args().output))
