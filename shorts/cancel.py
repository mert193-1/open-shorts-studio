"""Thread-local job cancellation; media subprocesses observe a cooperative token."""
from contextlib import contextmanager
from contextvars import ContextVar

_token=ContextVar("studio_cancel",default=None)
class JobCancelled(RuntimeError): pass

@contextmanager
def scope(event):
    token=_token.set(event)
    try:
        yield
    finally:
        _token.reset(token)

def requested():
    event=_token.get()
    return event is not None and event.is_set()

def check():
    if requested(): raise JobCancelled("Job cancelled.")
