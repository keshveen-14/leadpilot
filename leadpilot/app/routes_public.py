"""Public API: chat (SSE), lead form, booking, course recommender, widget config. Rate-limited and sanitised."""
import json, re, sqlite3, time
from datetime import datetime, timedelta
from flask import Blueprint, Response, jsonify, request, stream_with_context
from . import chat, config, db, events, leads as L, llm, mailer, security, workflow

bp = Blueprint("public", __name__)
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def ip():
    return (request.headers.get("X-Forwarded-For", request.remote_addr) or "?").split(",")[0].strip()


def limited(name, limit):
    if not security.rate_ok(f"{name}:{ip()}", limit):
        return jsonify(error="Too many requests. Please wait a minute and try again."), 429


@bp.get("/api/health")
def health():
    return jsonify(ok=True, company=config.COMPANY, ai=[p["name"] for p in llm.status() if p["configured"] and p["name"] != "offline"], email=mailer.mode())


@bp.get("/api/public/config")
def public_config():
    bot = chat.get_bot()
    return jsonify(company=config.COMPANY, bot={k: bot[k] for k in ("name", "greeting", "suggestions", "color", "hours_message")},
                   languages=[{"code": "auto", "label": "Auto"}, {"code": "en", "label": "English"}, {"code": "hi", "label": "हिन्दी"}])


@bp.get("/api/public/courses")
def courses():
    return jsonify(db.query("SELECT id,title,level,duration_weeks,fee,mode,description,eligibility,outcomes,tags FROM courses WHERE active=1 ORDER BY id"))


@bp.get("/api/public/faq")
def faq():
    return jsonify([{"q": d["title"][4:], "a": d["content"]} for d in db.query("SELECT title, content FROM kb_docs WHERE title LIKE 'FAQ:%' ORDER BY id")])


# ---------------------------------------------------------------- chat
def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@bp.post("/api/chat")
def chat_route():
    if (r := limited("chat", 20)):
        return r
    d = request.get_json(silent=True) or {}
    sid = d.get("session_id", "")
    if not SESSION_RE.match(sid):
        return jsonify(error="invalid session"), 400
    res = chat.handle(sid, d.get("message", ""), d.get("language", "auto"), d.get("source", "widget"), security.sanitize(d.get("utm"), 120))
    if res.get("error"):
        return jsonify(res), 400
    meta = {k: res.get(k) for k in ("provider", "latency_ms", "citations", "message_id", "actions", "language", "mode", "answered", "lead_captured")}

    def gen():
        yield _sse("meta", meta)
        for part in re.findall(r"\S+\s*", res["reply"]):
            yield _sse("token", {"t": part})
            time.sleep(0.014)
        yield _sse("done", {})

    return Response(stream_with_context(gen()), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@bp.get("/api/chat/poll")
def chat_poll():
    return jsonify(chat.poll(request.args.get("session", ""), int(request.args.get("after", 0) or 0)))


@bp.post("/api/chat/feedback")
def chat_feedback():
    d = request.get_json(silent=True) or {}
    return jsonify(ok=chat.feedback(int(d.get("message_id", 0)), int(d.get("value", 1))))


# ---------------------------------------------------------------- leads
def _create_lead(d, source):
    name, email = security.sanitize(d.get("name"), 80), security.sanitize(d.get("email"), 120).lower()
    if len(name) < 2:
        return None, ("Please enter your name.", 400)
    if not security.valid_email(email):
        return None, ("Please enter a valid email address.", 400)
    lead, created = L.upsert(d, source=source)
    if created:
        workflow.run_workflow(lead["id"])
        L.fire_webhooks("lead.created_form", L.public_view(lead))
    else:
        events.publish("lead.updated", f"{lead['name']} submitted the form again", {"lead_id": lead["id"]})
    return {"ok": True, "id": lead["id"], "created": created}, None


@bp.post("/api/leads")
def lead_form():
    if (r := limited("lead", 8)):
        return r
    d = request.get_json(silent=True) or {}
    if d.get("website_url"):  # honeypot field: real users never fill it
        return jsonify(ok=True)
    out, err = _create_lead(d, "form")
    return (jsonify(error=err[0]), err[1]) if err else jsonify(out)


@bp.post("/api/public/leads")
def lead_api():
    key = request.headers.get("X-API-Key", "")
    if not key or not db.query("SELECT 1 FROM api_keys WHERE key_hash=?", (security.hash_key(key),), one=True):
        return jsonify(error="invalid API key"), 401
    if (r := limited("apilead", 60)):
        return r
    d = request.get_json(silent=True) or {}
    out, err = _create_lead(d, security.sanitize(d.get("source"), 30) or "api")
    return (jsonify(error=err[0]), err[1]) if err else jsonify(out)


# ---------------------------------------------------------------- recommender
GOALS = {"data": ["data", "analytics", "pandas"], "genai": ["genai", "llm", "rag"], "automation": ["automation", "workflow", "business"],
         "vision": ["vision", "yolo"], "deploy": ["mlops", "deployment", "cloud"], "job": ["internship", "job", "project"], "prompt": ["prompt", "productivity"]}
LEVEL_FIT = {"beginner": {"Beginner": 25, "Intermediate": 0, "Advanced": -25}, "some": {"Beginner": 5, "Intermediate": 25, "Advanced": -5},
             "experienced": {"Beginner": -15, "Intermediate": 10, "Advanced": 25}}


@bp.post("/api/public/recommend")
def recommend():
    if (r := limited("rec", 30)):
        return r
    d = request.get_json(silent=True) or {}
    goal, exp = d.get("goal", "genai"), d.get("experience", "beginner")
    budget, weeks = int(d.get("budget") or 99999999), int(d.get("max_weeks") or 99)
    ranked = []
    for c in db.query("SELECT * FROM courses WHERE active=1"):
        s, why = 0, []
        tags = c["tags"].split(",")
        if any(t in tags for t in GOALS.get(goal, [])):
            s += 40; why.append("matches your goal")
        fit = LEVEL_FIT.get(exp, {}).get(c["level"], 0)
        s += fit
        if fit >= 20:
            why.append(f"{c['level'].lower()} level suits your experience")
        if c["fee"] <= budget:
            s += 15; why.append("within your budget")
        else:
            s -= 30
        if c["duration_weeks"] <= weeks:
            s += 10; why.append(f"{c['duration_weeks']} weeks fits your pace")
        ranked.append({"id": c["id"], "title": c["title"], "level": c["level"], "duration_weeks": c["duration_weeks"], "fee": c["fee"], "mode": c["mode"],
                       "fit": max(0, min(100, s + 15)), "reason": ("It " + ", ".join(why) + ".") if why else "A broader option worth discussing with a counsellor."})
    ranked.sort(key=lambda x: -x["fit"])
    return jsonify(ranked[:3])


# ---------------------------------------------------------------- booking
def slots_for(date_str):
    av = db.get_setting("availability", {"days": [0, 1, 2, 3, 4, 5], "start": 10, "end": 17, "slot_minutes": 30})
    try:
        day = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return []
    if day.weekday() not in av["days"]:
        return []
    taken = {b["slot_start"] for b in db.query("SELECT slot_start FROM bookings WHERE status='confirmed' AND slot_start LIKE ?", (date_str + "%",))}
    out, t, end = [], day.replace(hour=av["start"]), day.replace(hour=av["end"])
    while t < end:
        ok = t > datetime.now() + timedelta(minutes=30) and t.strftime("%Y-%m-%d %H:%M:%S") not in taken
        out.append({"time": t.strftime("%H:%M"), "available": ok})
        t += timedelta(minutes=av["slot_minutes"])
    return out


@bp.get("/api/public/slots")
def slots():
    return jsonify(slots_for(request.args.get("date", "")))


@bp.post("/api/public/bookings")
def book():
    if (r := limited("book", 6)):
        return r
    d = request.get_json(silent=True) or {}
    name, email, slot = security.sanitize(d.get("name"), 80), security.sanitize(d.get("email"), 120).lower(), security.sanitize(d.get("slot"), 16)
    if len(name) < 2 or not security.valid_email(email):
        return jsonify(error="Please enter your name and a valid email."), 400
    date, _, hhmm = slot.partition(" ")
    if not any(s["time"] == hhmm and s["available"] for s in slots_for(date)):
        return jsonify(error="That slot is no longer available. Please pick another."), 409
    lead, created = L.upsert({**d, "name": name, "email": email, "message": d.get("message") or "Requested a counselling session"}, source="booking")
    start = datetime.strptime(slot, "%Y-%m-%d %H:%M")
    mins = db.get_setting("availability", {}).get("slot_minutes", 30)
    s_str, e_str = start.strftime("%Y-%m-%d %H:%M:%S"), (start + timedelta(minutes=mins)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        bid = db.insert("bookings", lead_id=lead["id"], name=name, email=email, slot_start=s_str, slot_end=e_str, created_at=db.now())
    except sqlite3.IntegrityError:
        return jsonify(error="That slot was just taken. Please pick another."), 409
    tpl = mailer.template("booking_confirmation")
    pretty = start.strftime("%A, %d %B %Y at %I:%M %p")
    ics = mailer.make_ics("Free counselling session with Codenixia", s_str, e_str, "Counselling session")
    mailer.send(email, mailer.render(tpl["subject"], slot=pretty), mailer.render(tpl["body"], name=name.split()[0], slot=pretty, company=config.COMPANY), lead["id"], ics)
    events.publish("booking.created", f"{name} booked a counselling slot for {pretty}", {"lead_id": lead["id"], "booking_id": bid})
    if created:
        workflow.run_workflow(lead["id"])
    else:
        L.score(lead["id"])
    workflow.evaluate_rules("booking_created", lead["id"])
    L.fire_webhooks("booking.created", {"booking_id": bid, "lead": L.public_view(db.query("SELECT * FROM leads WHERE id=?", (lead["id"],), one=True)), "slot": s_str})
    return jsonify(ok=True, booking_id=bid, slot=pretty)
