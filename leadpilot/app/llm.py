"""LLM provider chain: Gemini (free tier) -> Groq (free tier) -> offline fallback (raises LLMUnavailable).

Every attempt is logged to llm_log so the Observability page can show provider usage, latency and fallback rate.
Failing providers go into a short cooldown so a rate-limited key does not slow every request.
"""
import json, time, urllib.request, urllib.error
from . import config, db


class LLMUnavailable(Exception):
    pass


_cooldown = {}  # provider -> unix time until which it is skipped
_last = {}      # provider -> {"ok": bool, "at": str, "error": str}


def configured():
    out = []
    for name in config.LLM_ORDER:
        if name == "gemini" and config.GEMINI_KEY:
            out.append(name)
        if name == "groq" and config.GROQ_KEY:
            out.append(name)
    return out


def _post(url, payload, headers, timeout=20):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (compatible; LeadPilot/1.0)", "Accept": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _gemini(system, messages, json_mode, max_tokens):
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
    gen = {"temperature": 0.4, "maxOutputTokens": max_tokens}
    if json_mode:
        gen["responseMimeType"] = "application/json"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_KEY}"
    data = _post(url, {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen}, {})
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return text, data.get("usageMetadata", {}).get("totalTokenCount") or (len(system) + len(text)) // 4


def _groq(system, messages, json_mode, max_tokens):
    body = {"model": config.GROQ_MODEL, "temperature": 0.4, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}] + messages}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    data = _post("https://api.groq.com/openai/v1/chat/completions", body, {"Authorization": f"Bearer {config.GROQ_KEY}"})
    return data["choices"][0]["message"]["content"], data.get("usage", {}).get("total_tokens", 0)


_IMPL = {"gemini": _gemini, "groq": _groq}


def complete(system, messages, json_mode=False, max_tokens=700, purpose="chat"):
    """Return {text, provider, latency_ms, tokens}. Raises LLMUnavailable if every provider fails or none is configured."""
    chain = configured()
    if not chain:
        raise LLMUnavailable("no provider configured")
    errors = []
    for name in chain:
        if _cooldown.get(name, 0) > time.time():
            errors.append(f"{name}: cooling down")
            continue
        for attempt in range(2):
            t0 = time.time()
            try:
                text, tokens = _IMPL[name](system, messages, json_mode, max_tokens)
                ms = int((time.time() - t0) * 1000)
                db.insert("llm_log", provider=name, purpose=purpose, ok=1, latency_ms=ms, tokens=tokens, created_at=db.now())
                _last[name] = {"ok": True, "at": db.now(), "error": ""}
                return {"text": text, "provider": name, "latency_ms": ms, "tokens": tokens}
            except Exception as e:  # network, quota, bad response
                ms = int((time.time() - t0) * 1000)
                msg = f"{type(e).__name__}: {str(e)[:120]}"
                db.insert("llm_log", provider=name, purpose=purpose, ok=0, latency_ms=ms, tokens=0, error=msg, created_at=db.now())
                _last[name] = {"ok": False, "at": db.now(), "error": msg}
                retryable = isinstance(e, (urllib.error.URLError, TimeoutError)) or "50" in str(e)[:12]
                if attempt == 0 and retryable and "429" not in str(e):
                    time.sleep(0.4)
                    continue
                errors.append(f"{name}: {msg}")
                _cooldown[name] = time.time() + 30
                break
    raise LLMUnavailable("; ".join(errors))


def log_offline(purpose):
    db.insert("llm_log", provider="offline", purpose=purpose, ok=1, latency_ms=0, tokens=0, created_at=db.now())


def parse_json(text):
    """Tolerant JSON extraction (handles code fences and prose around the object)."""
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[4:] if t.lower().startswith("json") else t
    try:
        return json.loads(t)
    except Exception:
        a, b = t.find("{"), t.rfind("}")
        if a != -1 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except Exception:
                return None
    return None


def status():
    out = []
    for name in ("gemini", "groq"):
        key = config.GEMINI_KEY if name == "gemini" else config.GROQ_KEY
        out.append({"name": name, "configured": bool(key), "model": config.GEMINI_MODEL if name == "gemini" else config.GROQ_MODEL,
                    "cooling_down": _cooldown.get(name, 0) > time.time(), **(_last.get(name) or {"ok": None, "at": "", "error": ""})})
    out.append({"name": "offline", "configured": True, "model": "knowledge-base retrieval + templates", "cooling_down": False,
                "ok": True, "at": "", "error": ""})
    return out
