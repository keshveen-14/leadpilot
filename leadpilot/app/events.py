"""In-process pub/sub used for the live activity feed (Server-Sent Events) and persisted activity log."""
import json, queue
from threading import Lock
from . import db

_subs, _lock = [], Lock()


def publish(kind: str, text: str, data=None):
    data = data or {}
    db.insert("events", type=kind, text=text, data=json.dumps(data), created_at=db.now())
    msg = {"type": kind, "text": text, "data": data, "at": db.now()}
    with _lock:
        for q in list(_subs):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass


def subscribe():
    q = queue.Queue(maxsize=100)
    with _lock:
        _subs.append(q)
    return q


def unsubscribe(q):
    with _lock:
        if q in _subs:
            _subs.remove(q)
