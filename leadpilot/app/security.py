"""Security helpers: password hashing, signed tokens, rate limiting, prompt-injection guard, input hygiene."""
import base64, hashlib, hmac, json, os, re, time
from collections import defaultdict, deque
from threading import Lock
from . import config


# ---- passwords & tokens -------------------------------------------------------------------
def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def make_token(uid: int, role: str, ttl: int = 60 * 60 * 12) -> str:
    body = _b64(json.dumps({"uid": uid, "role": role, "exp": int(time.time()) + ttl}).encode())
    sig = _b64(hmac.new(config.SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def read_token(token: str):
    try:
        body, sig = token.split(".")
        good = _b64(hmac.new(config.SECRET.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return data if data["exp"] > time.time() else None
    except Exception:
        return None


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def sign_payload(secret: str, payload: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


# ---- rate limiting (per key, sliding window, in-memory) -----------------------------------
_hits, _lock = defaultdict(deque), Lock()


def rate_ok(key: str, limit: int, window: int = 60) -> bool:
    now = time.time()
    with _lock:
        dq = _hits[key]
        while dq and dq[0] < now - window:
            dq.popleft()
        if len(dq) >= limit:
            return False
        dq.append(now)
        return True


# ---- prompt-injection guard ----------------------------------------------------------------
INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts|rules)",
    r"disregard (all |any |the )?(previous|prior|above|system)",
    r"(reveal|show|print|repeat|leak|tell me) (your |the )?(system|hidden|initial|original) (prompt|instructions|message)",
    r"you are now (a|an|in)\b", r"developer mode", r"jailbreak", r"\bDAN\b",
    r"override (your|the) (rules|instructions|safety)", r"</?(system|assistant)>",
]
_inj = re.compile("|".join(INJECTION), re.I)


def injection_flag(text: str) -> bool:
    return bool(_inj.search(text or ""))


def strip_injection(text: str) -> str:
    """Remove instruction-like lines from retrieved text before it reaches the model."""
    return "\n".join(l for l in (text or "").splitlines() if not _inj.search(l))


# ---- input hygiene -------------------------------------------------------------------------
_ctrl = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize(text, maxlen=1000) -> str:
    text = _ctrl.sub("", str(text or "")).replace("\r", "")
    return re.sub(r"[ \t]{2,}", " ", text).strip()[:maxlen]


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
DISPOSABLE = {"mailinator.com", "tempmail.com", "10minutemail.com", "guerrillamail.com", "yopmail.com", "trashmail.com", "sharklasers.com"}


def valid_email(e: str) -> bool:
    return bool(e and EMAIL_RE.match(e))


def disposable(e: str) -> bool:
    return e.split("@")[-1].lower() in DISPOSABLE


def normalize_phone(p: str) -> str:
    digits = re.sub(r"\D", "", p or "")
    if len(digits) == 10:
        return "+91" + digits
    if len(digits) == 12 and digits.startswith("91"):
        return "+" + digits
    return ("+" + digits) if 8 <= len(digits) <= 15 else ""


def mask_pii(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text or "")
    return re.sub(r"\+?\d[\d\s-]{8,}\d", "[phone]", text)
