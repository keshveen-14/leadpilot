"""Admin API (JWT-style bearer tokens, role-based). Roles: admin (everything) and counsellor (leads, chats, bookings, tasks)."""
import csv, io, json, queue, secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Blueprint, Response, g, jsonify, request, stream_with_context
from . import analytics, chat, config, db, events, leads as L, llm, mailer, rag, security, workflow, seed

bp = Blueprint("admin", __name__)


def auth(*roles):
    """Require a valid bearer token (or ?token= for SSE). Optionally restrict to roles."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            tok = (request.headers.get("Authorization", "")[7:] or request.args.get("token", ""))
            data = security.read_token(tok) if tok else None
            user = db.query("SELECT id,email,name,role FROM users WHERE id=? AND active=1", (data["uid"],), one=True) if data else None
            if not user:
                return jsonify(error="Sign in required"), 401
            if roles and user["role"] not in roles:
                return jsonify(error="Your role does not have access to this area"), 403
            g.user = user
            return fn(*a, **kw)
        return wrapper
    return deco


def body():
    return request.get_json(silent=True) or {}


def log(action, detail=""):
    db.audit(g.user["name"], action, detail)


def ip():
    return (request.headers.get("X-Forwarded-For", request.remote_addr) or "?").split(",")[0].strip()


# ---------------------------------------------------------------- auth
@bp.post("/api/auth/login")
def login():
    if not security.rate_ok(f"login:{ip()}", 10):
        return jsonify(error="Too many attempts. Try again in a minute."), 429
    d = body()
    u = db.query("SELECT * FROM users WHERE email=? AND active=1", (security.sanitize(d.get("email"), 120).lower(),), one=True)
    if not u or not security.verify_password(str(d.get("password", "")), u["password_hash"]):
        return jsonify(error="Incorrect email or password"), 401
    db.audit(u["name"], "login", "")
    return jsonify(token=security.make_token(u["id"], u["role"]), user={k: u[k] for k in ("id", "email", "name", "role")})


@bp.get("/api/auth/me")
@auth()
def me():
    return jsonify(g.user)


@bp.get("/api/events")
@auth()
def sse():
    q = events.subscribe()

    def gen():
        try:
            yield ": connected\n\n"
            while True:
                try:
                    yield f"data: {json.dumps(q.get(timeout=15))}\n\n"
                except queue.Empty:
                    yield ": ping\n\n"
        finally:
            events.unsubscribe(q)

    return Response(stream_with_context(gen()), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------- dashboard
@bp.get("/api/admin/summary")
@auth()
def summary():
    return jsonify(analytics.summary(min(max(int(request.args.get("days", 30)), 1), 365)))


@bp.get("/api/admin/insights")
@auth()
def insights():
    return jsonify(analytics.insights(min(max(int(request.args.get("days", 30)), 1), 365)))


@bp.get("/api/admin/search")
@auth()
def search():
    q = f"%{security.sanitize(request.args.get('q'), 60)}%"
    return jsonify(db.query("SELECT id,name,email,course,label FROM leads WHERE name LIKE ? OR email LIKE ? OR course LIKE ? ORDER BY id DESC LIMIT 6", (q, q, q)))


# ---------------------------------------------------------------- leads
def _filters():
    where, args = ["1=1"], []
    a = request.args
    if a.get("q"):
        like = f"%{security.sanitize(a['q'], 60)}%"
        where.append("(l.name LIKE ? OR l.email LIKE ? OR l.phone LIKE ? OR l.course LIKE ?)")
        args += [like] * 4
    for col in ("status", "label", "source"):
        if a.get(col):
            where.append(f"l.{col}=?"); args.append(a[col])
    if a.get("owner") == "me":
        where.append("l.owner_id=?"); args.append(g.user["id"])
    elif a.get("owner") == "none":
        where.append("l.owner_id IS NULL")
    elif a.get("owner"):
        where.append("l.owner_id=?"); args.append(int(a["owner"]))
    if a.get("tag"):
        where.append("l.tags LIKE ?"); args.append(f'%"{security.sanitize(a["tag"], 30)}"%')
    return " AND ".join(where), args


@bp.get("/api/admin/leads")
@auth()
def leads_list():
    w, args = _filters()
    sort = request.args.get("sort", "created_at")
    sort = sort if sort in ("created_at", "score", "name", "status", "course") else "created_at"
    direction = "ASC" if request.args.get("dir") == "asc" else "DESC"
    per, page = min(int(request.args.get("per", 25)), 200), max(int(request.args.get("page", 1)), 1)
    total = db.query(f"SELECT COUNT(*) n FROM leads l WHERE {w}", args, one=True)["n"]
    rows = db.query(f"""SELECT l.*, u.name owner_name FROM leads l LEFT JOIN users u ON u.id=l.owner_id WHERE {w}
                        ORDER BY l.{sort} {direction}, l.id DESC LIMIT ? OFFSET ?""", (*args, per, (page - 1) * per))
    return jsonify(items=[L.public_view(r) for r in rows], total=total, page=page, per=per)


@bp.post("/api/admin/leads")
@auth()
def lead_create():
    d = body()
    if not security.valid_email(security.sanitize(d.get("email"), 120)) or len(security.sanitize(d.get("name"), 80)) < 2:
        return jsonify(error="A name and valid email are required"), 400
    lead, created = L.upsert(d, source=security.sanitize(d.get("source"), 30) or "manual")
    if created:
        workflow.run_workflow(lead["id"])
    log("lead.create", f"#{lead['id']}")
    return jsonify(id=lead["id"], created=created)


@bp.get("/api/admin/leads/<int:lid>")
@auth()
def lead_detail(lid):
    lead = db.query("SELECT l.*, u.name owner_name FROM leads l LEFT JOIN users u ON u.id=l.owner_id WHERE l.id=?", (lid,), one=True)
    if not lead:
        return jsonify(error="Lead not found"), 404
    runs = db.query("SELECT * FROM workflow_runs WHERE lead_id=? ORDER BY id DESC LIMIT 5", (lid,))
    for r in runs:
        r["steps"] = db.query("SELECT * FROM workflow_steps WHERE run_id=? ORDER BY id", (r["id"],))
    convs = db.query("SELECT * FROM conversations WHERE lead_id=? ORDER BY id", (lid,))
    dups = db.query("SELECT id,name,email,phone FROM leads WHERE id!=? AND ((phone!='' AND phone=?) OR (name!='' AND lower(name)=lower(?)))", (lid, lead["phone"] or "-", lead["name"] or "-"))
    return jsonify(lead=L.public_view(lead), runs=runs, conversations=convs,
                   messages=db.query("SELECT m.* FROM messages m JOIN conversations c ON c.id=m.conv_id WHERE c.lead_id=? ORDER BY m.id", (lid,)),
                   notes=db.query("SELECT * FROM notes WHERE lead_id=? ORDER BY id DESC", (lid,)), tasks=db.query("SELECT * FROM tasks WHERE lead_id=? ORDER BY done, due_at", (lid,)),
                   bookings=db.query("SELECT * FROM bookings WHERE lead_id=? ORDER BY slot_start DESC", (lid,)), duplicates=dups,
                   emails=db.query("SELECT id,subject,status,created_at FROM outbox WHERE lead_id=? ORDER BY id DESC LIMIT 6", (lid,)),
                   audit=db.query("SELECT user_name,action,detail,created_at FROM audit WHERE detail LIKE ? ORDER BY id DESC LIMIT 8", (f"lead #{lid}%",)))


@bp.patch("/api/admin/leads/<int:lid>")
@auth()
def lead_update(lid):
    lead = db.query("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    if not lead:
        return jsonify(error="Lead not found"), 404
    d, patch = body(), {}
    for k in ("name", "email", "phone", "course", "status", "owner_id"):
        if k in d:
            patch[k] = d[k] if k == "owner_id" else security.sanitize(d[k], 120)
    if "tags" in d:
        patch["tags"] = json.dumps([security.sanitize(t, 30) for t in d["tags"]][:12])
    if patch.get("status") and patch["status"] not in ("new", "contacted", "qualified", "won", "lost"):
        return jsonify(error="Unknown status"), 400
    if patch.get("status") == "contacted" or (patch.get("status") and patch["status"] != lead["status"]):
        patch["last_contact_at"] = db.now()
    patch["updated_at"] = db.now()
    db.update("leads", lid, **patch)
    if "status" in patch and patch["status"] != lead["status"]:
        log("lead.status", f"lead #{lid}: {lead['status']} to {patch['status']}")
        workflow.evaluate_rules("status_changed", lid)
    if "owner_id" in patch and patch["owner_id"] != lead["owner_id"]:
        log("lead.assign", f"lead #{lid}: owner set to {patch['owner_id']}")
    return jsonify(ok=True)


@bp.delete("/api/admin/leads/<int:lid>")
@auth("admin")
def lead_delete(lid):
    _delete_lead(lid)
    log("lead.delete", f"lead #{lid}")
    return jsonify(ok=True)


def _delete_lead(lid):
    for t in ("notes", "tasks", "followups", "outbox", "bookings", "workflow_runs"):
        if t == "workflow_runs":
            db.execute("DELETE FROM workflow_steps WHERE run_id IN (SELECT id FROM workflow_runs WHERE lead_id=?)", (lid,))
        db.execute(f"DELETE FROM {t} WHERE lead_id=?", (lid,))
    db.execute("UPDATE conversations SET lead_id=NULL WHERE lead_id=?", (lid,))
    db.execute("DELETE FROM leads WHERE id=?", (lid,))


@bp.post("/api/admin/leads/<int:lid>/notes")
@auth()
def note_add(lid):
    t = security.sanitize(body().get("text"), 800)
    if not t:
        return jsonify(error="Write a note first"), 400
    db.insert("notes", lead_id=lid, text=t, author=g.user["name"], created_at=db.now())
    return jsonify(ok=True)


@bp.post("/api/admin/leads/<int:lid>/tasks")
@auth()
def task_add(lid):
    d = body()
    title = security.sanitize(d.get("title"), 160)
    if not title:
        return jsonify(error="Give the task a title"), 400
    due = security.sanitize(d.get("due_at"), 20).replace("T", " ") or (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
    db.insert("tasks", lead_id=lid, title=title, due_at=due if len(due) > 16 else due + ":00", created_at=db.now())
    return jsonify(ok=True)


@bp.get("/api/admin/tasks")
@auth()
def tasks_list():
    mine = "AND (l.owner_id=? OR l.owner_id IS NULL)" if request.args.get("mine") else ""
    args = (g.user["id"],) if mine else ()
    return jsonify(db.query(f"SELECT t.*, l.name lead_name FROM tasks t LEFT JOIN leads l ON l.id=t.lead_id WHERE t.done=0 {mine} ORDER BY t.due_at LIMIT 100", args))


@bp.patch("/api/admin/tasks/<int:tid>")
@auth()
def task_update(tid):
    db.update("tasks", tid, done=1 if body().get("done") else 0)
    return jsonify(ok=True)


@bp.post("/api/admin/leads/<int:lid>/rescore")
@auth()
def rescore(lid):
    res, provider = L.score(lid)
    if res["previous_label"] != res["label"]:
        workflow.evaluate_rules("score_changed", lid)
    return jsonify(label=res["label"], score=res["score"], provider=provider)


@bp.post("/api/admin/leads/<int:lid>/rerun")
@auth()
def rerun(lid):
    return jsonify(run_id=workflow.run_workflow(lid, "manual.rerun"))


@bp.post("/api/admin/leads/<int:lid>/simulate-followup")
@auth()
def simulate_followup(lid):
    """Demo helper: pretend 24 hours have passed and run the follow-up nudge now."""
    if not db.query("SELECT 1 FROM followups WHERE lead_id=? AND status='pending'", (lid,), one=True):
        db.insert("followups", lead_id=lid, due_at=db.now())
    db.execute("UPDATE followups SET due_at=? WHERE lead_id=? AND status='pending'", (db.now(), lid))
    workflow.process_followups()
    log("followup.simulate", f"lead #{lid}")
    return jsonify(ok=True)


@bp.post("/api/admin/leads/<int:lid>/merge")
@auth()
def merge(lid):
    into = int(body().get("into", 0))
    if into == lid or not db.query("SELECT 1 FROM leads WHERE id=?", (into,), one=True):
        return jsonify(error="Choose a different lead to merge into"), 400
    for t in ("notes", "tasks", "followups", "outbox", "bookings", "workflow_runs", "conversations"):
        db.execute(f"UPDATE {t} SET lead_id=? WHERE lead_id=?", (into, lid))
    src, dst = db.query("SELECT * FROM leads WHERE id=?", (lid,), one=True), db.query("SELECT * FROM leads WHERE id=?", (into,), one=True)
    db.update("leads", into, **{k: src[k] for k in ("phone", "course", "name") if src[k] and not dst[k]})
    db.execute("DELETE FROM leads WHERE id=?", (lid,))
    log("lead.merge", f"lead #{lid} merged into #{into}")
    return jsonify(ok=True)


@bp.post("/api/admin/leads/bulk")
@auth()
def bulk():
    d = body()
    ids = [int(i) for i in d.get("ids", [])][:500]
    act, val = d.get("action"), d.get("value")
    for i in ids:
        if act == "status" and val in ("new", "contacted", "qualified", "won", "lost"):
            db.update("leads", i, status=val, updated_at=db.now())
        elif act == "assign":
            db.update("leads", i, owner_id=int(val) if val else None)
        elif act == "delete" and g.user["role"] == "admin":
            _delete_lead(i)
    log(f"lead.bulk.{act}", f"{len(ids)} leads")
    return jsonify(ok=True, count=len(ids))


@bp.get("/api/admin/leads.csv")
@auth()
def export_csv():
    w, args = _filters()
    rows = db.query(f"SELECT l.*, u.name owner_name FROM leads l LEFT JOIN users u ON u.id=l.owner_id WHERE {w} ORDER BY l.id DESC", args)
    out = io.StringIO()
    cols = ["id", "created_at", "name", "email", "phone", "course", "source", "language", "score", "label", "status", "owner_name", "tags", "summary", "next_action"]
    wr = csv.writer(out)
    wr.writerow(cols)
    for r in rows:
        wr.writerow([str(r.get(c, "")).replace("\n", " ") for c in cols])
    log("lead.export", f"{len(rows)} rows")
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=leads.csv"})


@bp.post("/api/admin/leads/import")
@auth()
def import_leads():
    ok, bad = 0, []
    for i, r in enumerate(body().get("rows", [])[:1000]):
        email = security.sanitize(r.get("email"), 120).lower()
        if not security.valid_email(email) or len(security.sanitize(r.get("name"), 80)) < 2:
            bad.append(i + 1)
            continue
        lead, created = L.upsert(r, source="import")
        if created:
            L.score(lead["id"])
            ok += 1
    log("lead.import", f"{ok} imported, {len(bad)} skipped")
    return jsonify(imported=ok, skipped=len(bad), skipped_rows=bad[:20])


# ---------------------------------------------------------------- conversations
@bp.get("/api/admin/conversations")
@auth()
def conv_list():
    rows = db.query("""SELECT c.*, l.name lead_name, l.email lead_email, l.label,
        (SELECT content FROM messages WHERE conv_id=c.id ORDER BY id DESC LIMIT 1) last_message,
        (SELECT COUNT(*) FROM messages WHERE conv_id=c.id) n FROM conversations c LEFT JOIN leads l ON l.id=c.lead_id
        WHERE c.source!='seed' OR 1=1 ORDER BY c.updated_at DESC LIMIT 100""")
    return jsonify(rows)


@bp.get("/api/admin/conversations/<int:cid>")
@auth()
def conv_detail(cid):
    c = db.query("SELECT c.*, l.name lead_name, l.email lead_email FROM conversations c LEFT JOIN leads l ON l.id=c.lead_id WHERE c.id=?", (cid,), one=True)
    if not c:
        return jsonify(error="Conversation not found"), 404
    db.update("conversations", cid, unread=0)
    return jsonify(conversation=c, messages=db.query("SELECT * FROM messages WHERE conv_id=? ORDER BY id", (cid,)))


@bp.post("/api/admin/conversations/<int:cid>/takeover")
@auth()
def takeover(cid):
    db.update("conversations", cid, mode="human")
    db.insert("messages", conv_id=cid, role="admin", content=f"{g.user['name']} from the admissions team has joined the chat.", provider="human", created_at=db.now())
    log("chat.takeover", f"conversation #{cid}")
    return jsonify(ok=True)


@bp.post("/api/admin/conversations/<int:cid>/handback")
@auth()
def handback(cid):
    db.update("conversations", cid, mode="bot", unread=0)
    db.insert("messages", conv_id=cid, role="admin", content="You're back with the AI assistant. Ask anything else about our programs.", provider="human", created_at=db.now())
    log("chat.handback", f"conversation #{cid}")
    return jsonify(ok=True)


@bp.post("/api/admin/conversations/<int:cid>/reply")
@auth()
def conv_reply(cid):
    t = security.sanitize(body().get("text"), 800)
    if not t:
        return jsonify(error="Type a reply first"), 400
    db.update("conversations", cid, mode="human", updated_at=db.now())
    db.insert("messages", conv_id=cid, role="admin", content=t, provider="human", created_at=db.now())
    return jsonify(ok=True)


# ---------------------------------------------------------------- workflows
@bp.get("/api/admin/workflows")
@auth()
def workflows():
    runs = db.query("SELECT w.*, l.name lead_name, l.label FROM workflow_runs w LEFT JOIN leads l ON l.id=w.lead_id ORDER BY w.id DESC LIMIT ?", (int(request.args.get("limit", 40)),))
    for r in runs:
        r["steps"] = db.query("SELECT * FROM workflow_steps WHERE run_id=? ORDER BY id", (r["id"],))
    return jsonify(runs)


@bp.post("/api/admin/workflows/<int:rid>/retry")
@auth()
def wf_retry(rid):
    step = workflow.retry_step(rid, body().get("step", ""))
    log("workflow.retry", f"run #{rid} step {body().get('step')}")
    return (jsonify(step), 200) if step else (jsonify(error="Step not found"), 404)


# ---------------------------------------------------------------- generic CRUD for admin-managed tables
def crud(path, table, fields, order="id", json_fields=(), after=None, roles=("admin",)):
    def row(r):
        return {**r, **{k: json.loads(r[k] or "[]") for k in json_fields}}

    def pick():
        d, out = body(), {}
        for f in fields:
            if f in d:
                v = d[f]
                out[f] = json.dumps(v) if f in json_fields and not isinstance(v, str) else (security.sanitize(v, 6000) if isinstance(v, str) else v)
        return out

    def lst():
        return jsonify([row(r) for r in db.query(f"SELECT * FROM {table} ORDER BY {order}")])

    def create():
        vals = pick()
        if table == "kb_docs":
            vals["updated_at"] = db.now()
        rid = db.insert(table, **vals)
        after and after()
        log(f"{table}.create", f"{table} #{rid}")
        return jsonify(id=rid)

    def upd(i):
        vals = pick()
        if table == "kb_docs":
            vals["updated_at"] = db.now()
        db.update(table, i, **vals)
        after and after()
        log(f"{table}.update", f"{table} #{i}")
        return jsonify(ok=True)

    def dele(i):
        db.execute(f"DELETE FROM {table} WHERE id=?", (i,))
        after and after()
        log(f"{table}.delete", f"{table} #{i}")
        return jsonify(ok=True)

    for suffix, fn, methods, rule in (("list", lst, ["GET"], path), ("create", create, ["POST"], path), ("update", upd, ["PUT"], path + "/<int:i>"), ("delete", dele, ["DELETE"], path + "/<int:i>")):
        guard = auth() if suffix == "list" else auth(*roles)
        bp.add_url_rule(rule, f"{table}_{suffix}", guard(fn), methods=methods)


def _kb_changed():
    rag.invalidate()


crud("/api/admin/rules", "rules", ["name", "trigger", "conditions", "actions", "enabled", "param"], json_fields=("conditions", "actions"))
crud("/api/admin/templates", "templates", ["key", "name", "subject", "body", "tone"])
crud("/api/admin/kb", "kb_docs", ["title", "content"], order="id DESC", after=_kb_changed)
crud("/api/admin/courses", "courses", ["title", "level", "duration_weeks", "fee", "mode", "description", "tags", "eligibility", "outcomes", "active"], after=_kb_changed)


@bp.post("/api/admin/templates/improve")
@auth("admin")
def tpl_improve():
    d = body()
    text, tone = security.sanitize(d.get("body"), 3000), d.get("tone", "friendly")
    if llm.configured():
        try:
            out = llm.complete("You improve admissions email templates. Keep every {{variable}} placeholder exactly as written. Return only the improved body.",
                               [{"role": "user", "content": f"Tone: {tone}. Make it clearer and more persuasive without inventing facts.\n\n{text}"}], max_tokens=500, purpose="template")
            return jsonify(body=out["text"].strip(), provider=out["provider"])
        except llm.LLMUnavailable:
            pass
    return jsonify(body=text, provider="offline", note="No AI provider is connected, so the template was left unchanged.")


# ---------------------------------------------------------------- knowledge gaps, studio
@bp.get("/api/admin/unanswered")
@auth()
def unanswered():
    return jsonify(db.query("SELECT * FROM unanswered WHERE resolved=0 ORDER BY count DESC, id DESC"))


@bp.post("/api/admin/unanswered/<int:uid>/suggest")
@auth()
def un_suggest(uid):
    row = db.query("SELECT * FROM unanswered WHERE id=?", (uid,), one=True)
    if not row:
        return jsonify(error="Not found"), 404
    s = chat.suggest_answer(row["question"])
    db.update("unanswered", uid, suggested=s)
    return jsonify(suggested=s)


@bp.post("/api/admin/unanswered/<int:uid>/resolve")
@auth("admin")
def un_resolve(uid):
    d, row = body(), db.query("SELECT * FROM unanswered WHERE id=?", (uid,), one=True)
    if not row:
        return jsonify(error="Not found"), 404
    if d.get("answer"):
        db.insert("kb_docs", title=("FAQ: " + row["question"].rstrip("?"))[:120], content=security.sanitize(d["answer"], 4000), updated_at=db.now())
        rag.invalidate()
        log("kb.from_gap", row["question"][:80])
    db.update("unanswered", uid, resolved=1)
    return jsonify(ok=True)


@bp.get("/api/admin/bot")
@auth()
def bot_get():
    return jsonify(chat.get_bot())


@bp.put("/api/admin/bot")
@auth("admin")
def bot_put():
    d, cur = body(), chat.get_bot()
    new = {k: (d[k] if k in d else cur[k]) for k in chat.DEFAULT_BOT}
    new["suggestions"] = [security.sanitize(s, 90) for s in new["suggestions"]][:6]
    for k in ("name", "tone", "greeting", "hours_message", "fallback"):
        new[k] = security.sanitize(new[k], 300)
    if not str(new["color"]).startswith("#") or len(new["color"]) not in (4, 7):
        new["color"] = chat.DEFAULT_BOT["color"]
    db.set_setting("bot", new)
    log("bot.update", new["name"])
    return jsonify(new)


# ---------------------------------------------------------------- bookings, reports, observability
@bp.get("/api/admin/bookings")
@auth()
def bookings():
    start = request.args.get("start") or datetime.now().strftime("%Y-%m-%d")
    end = (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=int(request.args.get("days", 7)))).strftime("%Y-%m-%d")
    return jsonify(db.query("SELECT b.*, l.course, l.label FROM bookings b LEFT JOIN leads l ON l.id=b.lead_id WHERE b.slot_start>=? AND b.slot_start<? ORDER BY b.slot_start", (start, end)))


@bp.patch("/api/admin/bookings/<int:bid>")
@auth()
def booking_cancel(bid):
    db.update("bookings", bid, status="cancelled")
    log("booking.cancel", f"booking #{bid}")
    return jsonify(ok=True)


@bp.get("/api/admin/reports")
@auth("admin")
def reports():
    return jsonify(db.query("SELECT * FROM reports ORDER BY id DESC LIMIT 20"))


@bp.post("/api/admin/reports/generate")
@auth("admin")
def report_gen():
    title, text = analytics.generate_report(int(body().get("days", 7)))
    log("report.generate", title)
    return jsonify(title=title, body=text)


@bp.get("/api/admin/observability")
@auth("admin")
def observability():
    since = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    per = db.query("""SELECT provider, COUNT(*) calls, SUM(ok) ok, ROUND(AVG(CASE WHEN latency_ms>0 THEN latency_ms END)) avg_ms,
                      SUM(tokens) tokens FROM llm_log WHERE created_at>=? GROUP BY provider""", (since,))
    total = sum(p["calls"] for p in per) or 1
    offline = sum(p["calls"] for p in per if p["provider"] == "offline")
    fails = db.query("SELECT COUNT(*) n FROM llm_log WHERE created_at>=? AND ok=0", (since,), one=True)["n"]
    by_purpose = db.query("SELECT purpose, COUNT(*) calls FROM llm_log WHERE created_at>=? GROUP BY purpose ORDER BY calls DESC", (since,))
    daily = db.query("SELECT substr(created_at,1,10) d, COUNT(*) n FROM llm_log WHERE created_at>=? GROUP BY d ORDER BY d", (since,))
    return jsonify(providers=llm.status(), per_provider=per, total_calls=sum(p["calls"] for p in per), fallback_rate=round(100 * offline / total, 1),
                   failures=fails, errors=db.query("SELECT provider, purpose, error, created_at FROM llm_log WHERE ok=0 ORDER BY id DESC LIMIT 12"),
                   by_purpose=by_purpose, daily=daily, security=db.query("SELECT text, created_at FROM events WHERE type='security.flag' ORDER BY id DESC LIMIT 8"))


@bp.get("/api/admin/outbox")
@auth()
def outbox():
    return jsonify(db.query("SELECT o.*, l.name lead_name FROM outbox o LEFT JOIN leads l ON l.id=o.lead_id ORDER BY o.id DESC LIMIT 60"))


# ---------------------------------------------------------------- team, audit, integrations, settings
@bp.get("/api/admin/users")
@auth()
def users():
    return jsonify(db.query("""SELECT u.id,u.email,u.name,u.role,u.active,u.created_at,
                      (SELECT COUNT(*) FROM leads l WHERE l.owner_id=u.id) leads FROM users u ORDER BY u.id"""))


@bp.post("/api/admin/users")
@auth("admin")
def user_add():
    d = body()
    email, name, pw = security.sanitize(d.get("email"), 120).lower(), security.sanitize(d.get("name"), 80), str(d.get("password", ""))
    if not security.valid_email(email) or len(name) < 2 or len(pw) < 8:
        return jsonify(error="Name, valid email and a password of 8+ characters are required"), 400
    if db.query("SELECT 1 FROM users WHERE email=?", (email,), one=True):
        return jsonify(error="A user with that email already exists"), 409
    uid = db.insert("users", email=email, name=name, password_hash=security.hash_password(pw), role="admin" if d.get("role") == "admin" else "counsellor", created_at=db.now())
    log("user.create", email)
    return jsonify(id=uid)


@bp.patch("/api/admin/users/<int:uid>")
@auth("admin")
def user_update(uid):
    d, patch = body(), {}
    if d.get("role") in ("admin", "counsellor"):
        patch["role"] = d["role"]
    if "active" in d:
        patch["active"] = 1 if d["active"] else 0
    if uid == g.user["id"] and (patch.get("active") == 0 or patch.get("role") == "counsellor"):
        return jsonify(error="You cannot remove your own admin access"), 400
    if d.get("password"):
        if len(str(d["password"])) < 8:
            return jsonify(error="Password must be at least 8 characters"), 400
        patch["password_hash"] = security.hash_password(str(d["password"]))
    db.update("users", uid, **patch)
    log("user.update", f"user #{uid}: {', '.join(k for k in patch if k != 'password_hash')}")
    return jsonify(ok=True)


@bp.get("/api/admin/audit")
@auth("admin")
def audit_list():
    return jsonify(db.query("SELECT * FROM audit ORDER BY id DESC LIMIT 150"))


@bp.get("/api/admin/integrations")
@auth("admin")
def integrations():
    return jsonify(providers=llm.status(), email=mailer.mode(), smtp_from=config.SMTP["sender"],
                   alerts={"telegram": bool(config.TELEGRAM_TOKEN), "discord": bool(config.DISCORD_WEBHOOK), "slack": bool(config.SLACK_WEBHOOK), "email": bool(config.ADMIN_ALERT_EMAIL)},
                   sheets=bool(config.SHEETS_WEBHOOK), webhooks=db.query("SELECT id,url,enabled FROM webhooks"),
                   api_keys=db.query("SELECT id,name,prefix,created_at FROM api_keys"), base_url=config.BASE_URL)


@bp.post("/api/admin/webhooks")
@auth("admin")
def webhook_add():
    url = security.sanitize(body().get("url"), 300)
    if not url.startswith(("http://", "https://")):
        return jsonify(error="Enter a full URL starting with https://"), 400
    secret = secrets.token_hex(16)
    db.insert("webhooks", url=url, secret=secret)
    log("webhook.create", url[:60])
    return jsonify(secret=secret)


@bp.delete("/api/admin/webhooks/<int:wid>")
@auth("admin")
def webhook_del(wid):
    db.execute("DELETE FROM webhooks WHERE id=?", (wid,))
    return jsonify(ok=True)


@bp.post("/api/admin/apikeys")
@auth("admin")
def apikey_add():
    key = "lp_" + secrets.token_urlsafe(24)
    db.insert("api_keys", name=security.sanitize(body().get("name"), 60) or "Untitled key", key_hash=security.hash_key(key), prefix=key[:8], created_at=db.now())
    log("apikey.create", key[:8])
    return jsonify(key=key)


@bp.delete("/api/admin/apikeys/<int:kid>")
@auth("admin")
def apikey_del(kid):
    db.execute("DELETE FROM api_keys WHERE id=?", (kid,))
    return jsonify(ok=True)


@bp.get("/api/admin/settings")
@auth()
def settings_get():
    return jsonify(availability=db.get_setting("availability"), company=config.COMPANY, mail_mode=mailer.mode(), demo_seed=config.SEED_DEMO)


@bp.put("/api/admin/settings")
@auth("admin")
def settings_put():
    av = body().get("availability") or {}
    cur = db.get_setting("availability", {})
    new = {"days": [int(x) for x in av.get("days", cur["days"]) if 0 <= int(x) <= 6], "start": int(av.get("start", cur["start"])),
           "end": int(av.get("end", cur["end"])), "slot_minutes": int(av.get("slot_minutes", cur["slot_minutes"]))}
    if not (0 <= new["start"] < new["end"] <= 24) or new["slot_minutes"] not in (15, 20, 30, 45, 60):
        return jsonify(error="Check the working hours and slot length"), 400
    db.set_setting("availability", new)
    log("settings.availability", json.dumps(new))
    return jsonify(new)


@bp.post("/api/admin/reset-demo")
@auth("admin")
def reset_demo():
    for t in ("leads", "conversations", "messages", "workflow_runs", "workflow_steps", "outbox", "bookings", "tasks", "notes", "followups", "unanswered", "events", "llm_log", "reports", "rule_runs"):
        db.execute(f"DELETE FROM {t}")
    for q in seed.QUESTIONS:
        db.insert("unanswered", question=q, created_at=db.now())
    seed.demo_leads()
    log("demo.reset", "")
    return jsonify(ok=True)
