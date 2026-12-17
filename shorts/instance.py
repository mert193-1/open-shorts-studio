"""Prevent concurrent Studio processes from writing to one workspace."""
from contextlib import contextmanager
from pathlib import Path
import os

class WorkspaceBusy(RuntimeError): pass

@contextmanager
def workspace_lock(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    with (root/".instance.lock").open("a+b") as file:
        file.seek(0,2)
        if file.tell()==0:file.write(b"0");file.flush()
        file.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(file.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as e:raise WorkspaceBusy("This workspace is already open. Close the other Studio window before starting another instance.") from e
        try:yield
        finally:
            file.seek(0)
            if os.name=="nt":
                msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(file.fileno(),fcntl.LOCK_UN)
