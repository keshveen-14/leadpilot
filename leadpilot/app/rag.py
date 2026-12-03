"""Lightweight retrieval: paragraph chunking + BM25 ranking (no vector DB, no downloads, works offline).

The index is built from editable knowledge documents plus the structured course catalogue and is rebuilt
whenever either changes (call invalidate()).
"""
import math, re
from threading import Lock
from . import db, security
from .general_kb import G

STOP = set("a an the is are was were be to of in on for and or with at by from as it this that what which who how do does can i you me my we your our "
           "about tell please give any there have has will would should if so but not no yes than then also more most".split())
TOKEN = re.compile(r"[a-z0-9]+|[\u0900-\u097F]+")
_lock, _index = Lock(), {"v": 0, "chunks": [], "df": {}, "avg": 1}


def tokens(text):
    return [t for t in TOKEN.findall((text or "").lower()) if t not in STOP and len(t) > 1]


def invalidate():
    with _lock:
        _index["v"] = 0


def _course_text(c):
    return (f"{c['title']} ({c['level']}, {c['duration_weeks']} weeks, {c['mode']}). Fee: INR {c['fee']:,}. {c['description']} "
            f"Eligibility: {c['eligibility']}. Outcomes: {c['outcomes']}.")


def _chunks_for(title, content):
    parts, cur = [], ""
    for para in re.split(r"\n\s*\n", content.strip()):
        if len(cur) + len(para) > 650 and cur:
            parts.append(cur.strip())
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        parts.append(cur.strip())
    return [{"title": title, "text": p} for p in parts]


def _build():
    chunks = []
    for d in db.query("SELECT title, content FROM kb_docs"):
        chunks += _chunks_for(d["title"], d["content"])
    for c in db.query("SELECT * FROM courses WHERE active=1"):
        chunks.append({"title": f"Course: {c['title']}", "text": _course_text(c)})
    chunks += [{"title": f"General: {t}", "text": x} for t, x in G]
    df = {}
    for ch in chunks:
        ch["toks"] = tokens(ch["title"] + " " + ch["title"] + " " + ch["text"])
        ch["tf"] = {}
        for t in ch["toks"]:
            ch["tf"][t] = ch["tf"].get(t, 0) + 1
        for t in set(ch["toks"]):
            df[t] = df.get(t, 0) + 1
    _index.update(v=1, chunks=chunks, df=df, avg=(sum(len(c["toks"]) for c in chunks) / max(len(chunks), 1)) or 1)


def search(query, k=4):
    """Return (hits, confidence). confidence = idf-weighted share of query terms found in the best chunk (0..1)."""
    with _lock:
        if not _index["v"]:
            _build()
        chunks, df, avg = _index["chunks"], _index["df"], _index["avg"]
    q = tokens(query)
    if not q or not chunks:
        return [], 0.0
    n = len(chunks)
    idf = {t: math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5)) for t in set(q)}
    scored = []
    for ch in chunks:
        s, dl = 0.0, len(ch["toks"])
        for t in set(q):
            f = ch["tf"].get(t, 0)
            if f:
                s += idf[t] * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * dl / avg))
        tt = set(tokens(ch["title"].replace("General:", ""))) if ch["title"].startswith("General:") else set()
        if tt and s:
            s += 4 * len(tt & set(q)) / len(tt)
        scored.append((s, ch))
    scored.sort(key=lambda x: -x[0])
    hits = [{"title": c["title"], "text": security.strip_injection(c["text"]), "score": round(s, 3)} for s, c in scored[:k] if s > 0]
    conf = 0.0
    if hits:
        best = scored[0][1]
        total = sum(idf.values()) or 1
        conf = sum(w for t, w in idf.items() if t in best["tf"]) / total
    return hits, round(conf, 3)


def all_titles():
    with _lock:
        if not _index["v"]:
            _build()
        return sorted({c["title"] for c in _index["chunks"]})
