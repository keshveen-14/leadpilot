"""Automation: the lead workflow pipeline (with a per-step run log), the no-code rule engine and the background scheduler.

Pipeline:  validate -> score -> auto_reply -> alert -> log -> followup -> rules
Each step is timed and recorded in workflow_steps so the admin can inspect it and retry a single step.
"""
import csv, json, os, threading, time, urllib.request
from datetime import datetime, timedelta
from . import config, db, events, llm, leads as L, mailer, security

_csv_lock = threading.Lock()
LANG = {"en": "English", "hi": "Hindi (Devanagari script)"}


def _lead(lid):
    return db.query("SELECT * FROM leads WHERE id=?", (lid,), one=True)


def _first_name(lead):
    return (lead.get("name") or "there").split()[0]


# ---------------------------------------------------------------- steps
def step_validate(ctx):
    lead, notes, tags = _lead(ctx["lead_id"]), [], json.loads(_lead(ctx["lead_id"])["tags"] or "[]")
    if not security.valid_email(lead["email"] or ""):
        db.update("leads", lead["id"], email_ok=0)
        return "failed", "No valid email address, so email steps will be skipped"
    if security.disposable(lead["email"]):
        db.update("leads", lead["id"], email_ok=0, tags=json.dumps(sorted(set(tags + ["disposable-email"]))))
        notes.append("disposable email domain flagged")
    phone = security.normalize_phone(lead["phone"] or "")
    if phone and phone != lead["phone"]:
        db.update("leads", lead["id"], phone=phone)
        notes.append(f"phone normalised to {phone}")
    dup = db.query("SELECT id FROM leads WHERE phone=? AND phone!='' AND id!=? LIMIT 1", (phone or "-", lead["id"]), one=True)
    if dup:
        db.update("leads", lead["id"], tags=json.dumps(sorted(set(tags + ["possible-duplicate"]))))
        notes.append(f"phone matches lead #{dup['id']}")
    return "ok", "; ".join(notes) or "Email and phone look valid, no duplicates found"


def step_score(ctx):
    res, provider = L.score(ctx["lead_id"])
    ctx["rescored"] = res["previous_label"] != res["label"] or ctx["trigger"] == "lead.created"
    return "ok", f"{res['label']} ({res['score']}/100) via {provider}"


def _compose(lead, kind):
    """Personalised email body via LLM; falls back to the editable template."""
    tpl = mailer.template("welcome" if kind == "welcome" else "followup")
    vars = dict(name=_first_name(lead), course=lead["course"] or "our programs", booking_link=f"{config.BASE_URL}/#book", company=config.COMPANY)
    subject, body, provider = mailer.render(tpl["subject"], **vars), mailer.render(tpl["body"], **vars), "template"
    if llm.configured():
        ask = ("Write a short, warm plain-text email (80-110 words) from the admissions team at Codenixia to a prospective student. "
               f"Student first name: {vars['name']}. Interested in: {vars['course']}. Their message: {lead['message'] or 'n/a'}. "
               + ("It is a first reply: thank them, answer their interest briefly, invite them to book a free counselling slot." if kind == "welcome"
                  else "It is a gentle follow-up because they have not replied in a day: one line of value, one clear next step.")
               + f" Include this link: {vars['booking_link']}. Do not invent fees, dates or guarantees. Write in {LANG.get(lead['language'], 'English')}. "
                 "Sign off 'Team Codenixia'. Return only the email body.")
        try:
            out = llm.complete("You write concise, professional admissions emails.", [{"role": "user", "content": ask}], max_tokens=350, purpose="email")
            body, provider = out["text"].strip(), out["provider"]
        except llm.LLMUnavailable:
            llm.log_offline("email")
    else:
        llm.log_offline("email")
    return subject, body, provider


def step_auto_reply(ctx):
    lead = _lead(ctx["lead_id"])
    if not lead["email_ok"] or not lead["email"]:
        return "skipped", "Lead has no deliverable email"
    subject, body, provider = _compose(lead, "welcome")
    status, err = mailer.send(lead["email"], subject, body, lead["id"])
    if status == "failed":
        return "failed", err
    return "ok", f"Email {status} (written by {provider})"


def _post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=8).read()


def step_alert(ctx):
    lead = _lead(ctx["lead_id"])
    text = f"New {lead['label']} lead: {lead['name'] or lead['email']} ({lead['score']}/100) interested in {lead['course'] or 'programs'} via {lead['source']}"
    channels = ["in-app"]
    events.publish("lead.created", text, {"lead_id": lead["id"], "label": lead["label"]})
    for name, url, payload in (("discord", config.DISCORD_WEBHOOK, {"content": text}), ("slack", config.SLACK_WEBHOOK, {"text": text}),
                               ("telegram", config.TELEGRAM_TOKEN and f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage",
                                {"chat_id": config.TELEGRAM_CHAT, "text": text})):
        if url:
            try:
                _post(url, payload)
                channels.append(name)
            except Exception as e:
                return "failed", f"{name} alert failed: {type(e).__name__}"
    if lead["label"] == "Hot" and config.ADMIN_ALERT_EMAIL:
        mailer.send(config.ADMIN_ALERT_EMAIL, f"Hot lead: {lead['name']}", text + f"\n\nNext action: {lead['next_action']}", lead["id"])
        channels.append("email")
    L.fire_webhooks("lead.created", L.public_view(lead))
    return "ok", "Notified " + ", ".join(channels)


def step_log(ctx):
    lead = _lead(ctx["lead_id"])
    row = [lead["id"], lead["created_at"], lead["name"], lead["email"], lead["phone"], lead["course"], lead["source"], lead["label"], lead["score"]]
    path = os.path.join(config.DATA_DIR, "leads_log.csv")
    with _csv_lock:
        new = not os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["id", "created_at", "name", "email", "phone", "course", "source", "label", "score"])
            w.writerow(row)
    where = "database + CSV"
    if config.SHEETS_WEBHOOK:
        try:
            _post(config.SHEETS_WEBHOOK, dict(zip(["id", "created_at", "name", "email", "phone", "course", "source", "label", "score"], row)))
            where += " + Google Sheet"
        except Exception as e:
            return "failed", f"Sheet sync failed: {type(e).__name__}"
    return "ok", f"Logged to {where}"


def step_followup(ctx):
    lead = _lead(ctx["lead_id"])
    if lead["label"] != "Hot":
        return "skipped", f"Only Hot leads get a 24h follow-up (this lead is {lead['label']})"
    if db.query("SELECT 1 FROM followups WHERE lead_id=? AND status='pending'", (lead["id"],), one=True):
        return "skipped", "A follow-up is already scheduled"
    due = (datetime.now() + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    db.insert("followups", lead_id=lead["id"], due_at=due)
    return "ok", f"Nudge email scheduled for {due} if the lead is still unanswered"


def step_rules(ctx):
    fired = evaluate_rules(ctx["trigger"], ctx["lead_id"])
    if ctx.get("rescored") and ctx["trigger"] != "lead.score_changed":
        fired += evaluate_rules("score_changed", ctx["lead_id"])
    return "ok", ("Fired: " + ", ".join(fired)) if fired else "No automation rules matched"


STEPS = [("validate", step_validate), ("score", step_score), ("auto_reply", step_auto_reply), ("alert", step_alert),
         ("log", step_log), ("followup", step_followup), ("rules", step_rules)]
STEP_FN = dict(STEPS)


def _run_step(run_id, name, ctx, step_id=None):
    t0, status, detail, error = time.time(), "ok", "", ""
    try:
        status, detail = STEP_FN[name](ctx)
        if status == "failed":
            error, detail = detail, ""
    except Exception as e:
        status, error = "failed", f"{type(e).__name__}: {str(e)[:200]}"
    ms = int((time.time() - t0) * 1000)
    vals = dict(status=status, latency_ms=ms, detail=detail, error=error)
    if step_id:
        db.update("workflow_steps", step_id, **vals)
    else:
        db.insert("workflow_steps", run_id=run_id, name=name, created_at=db.now(), **vals)
    return status


def _finish(run_id):
    steps = db.query("SELECT status FROM workflow_steps WHERE run_id=?", (run_id,))
    bad = [s for s in steps if s["status"] == "failed"]
    db.update("workflow_runs", run_id, status="failed" if len(bad) > 2 else "partial" if bad else "ok", finished_at=db.now())


def run_workflow(lead_id, trigger="lead.created", wait=False):
    """Start the pipeline. Runs in a background thread unless wait=True (used by tests)."""
    run_id = db.insert("workflow_runs", lead_id=lead_id, trigger=trigger, status="running", created_at=db.now())

    def go():
        ctx = {"lead_id": lead_id, "trigger": trigger}
        for name, _ in STEPS:
            _run_step(run_id, name, ctx)
        _finish(run_id)
        events.publish("workflow.done", f"Workflow #{run_id} finished for lead #{lead_id}", {"run_id": run_id})

    if wait:
        go()
    else:
        threading.Thread(target=go, daemon=True).start()
    return run_id


def retry_step(run_id, name):
    step = db.query("SELECT * FROM workflow_steps WHERE run_id=? AND name=?", (run_id, name), one=True)
    run = db.query("SELECT * FROM workflow_runs WHERE id=?", (run_id,), one=True)
    if not step or not run or name not in STEP_FN:
        return None
    _run_step(run_id, name, {"lead_id": run["lead_id"], "trigger": run["trigger"]}, step_id=step["id"])
    _finish(run_id)
    return db.query("SELECT * FROM workflow_steps WHERE id=?", (step["id"],), one=True)


# ---------------------------------------------------------------- rule engine
def _match(lead, cond):
    have, want, op = lead.get(cond.get("field")), cond.get("value"), cond.get("op", "eq")
    try:
        if op in ("gte", "lte"):
            return float(have or 0) >= float(want) if op == "gte" else float(have or 0) <= float(want)
        if op == "contains":
            return str(want).lower() in str(have or "").lower()
        if op == "neq":
            return str(have).lower() != str(want).lower()
        return str(have).lower() == str(want).lower()
    except (TypeError, ValueError):
        return False


def _round_robin():
    users = db.query("""SELECT u.id, (SELECT COUNT(*) FROM leads l WHERE l.owner_id=u.id AND l.status IN ('new','contacted','qualified')) AS n
                        FROM users u WHERE u.active=1 ORDER BY n, u.id""")
    return users[0]["id"] if users else None


def run_action(action, lead_id, depth=0):
    kind, lead = action.get("type"), _lead(lead_id)
    if kind == "send_email":
        tpl = mailer.template(action.get("template", "welcome"))
        if tpl and lead["email"] and lead["email_ok"]:
            v = dict(name=_first_name(lead), course=lead["course"] or "our programs", booking_link=f"{config.BASE_URL}/#book", company=config.COMPANY)
            mailer.send(lead["email"], mailer.render(tpl["subject"], **v), mailer.render(tpl["body"], **v), lead_id)
    elif kind == "alert":
        events.publish("rule.alert", mailer.render(action.get("text", "Rule alert for {{name}}"), name=lead["name"] or lead["email"]), {"lead_id": lead_id})
    elif kind == "assign":
        uid = _round_robin() if str(action.get("user_id")) in ("round_robin", "", "None") else int(action["user_id"])
        if uid:
            db.update("leads", lead_id, owner_id=uid)
    elif kind == "add_tag":
        tags = json.loads(lead["tags"] or "[]")
        db.update("leads", lead_id, tags=json.dumps(sorted(set(tags + [action.get("tag", "tagged")]))))
    elif kind == "set_status":
        db.update("leads", lead_id, status=action.get("status", "contacted"), updated_at=db.now())
        if depth == 0:
            evaluate_rules("status_changed", lead_id, depth=1)
    elif kind == "create_task":
        due = (datetime.now() + timedelta(hours=int(action.get("due_hours", 24)))).strftime("%Y-%m-%d %H:%M:%S")
        db.insert("tasks", lead_id=lead_id, title=mailer.render(action.get("title", "Follow up with {{name}}"), name=lead["name"] or lead["email"]), due_at=due, created_at=db.now())


def apply_rule(rule, lead_id, depth=0):
    lead = _lead(lead_id)
    if not lead or not all(_match(lead, c) for c in json.loads(rule["conditions"] or "[]")):
        return False
    for a in json.loads(rule["actions"] or "[]"):
        run_action(a, lead_id, depth)
    db.execute("UPDATE rules SET runs=runs+1 WHERE id=?", (rule["id"],))
    db.insert("rule_runs", rule_id=rule["id"], lead_id=lead_id, created_at=db.now())
    return True


def evaluate_rules(trigger, lead_id, depth=0):
    key = trigger.replace("lead.", "")
    fired = []
    for r in db.query("SELECT * FROM rules WHERE enabled=1 AND trigger=?", (key,)):
        if apply_rule(r, lead_id, depth):
            fired.append(r["name"])
    return fired


# ---------------------------------------------------------------- scheduler jobs
def process_followups():
    due = db.query("SELECT * FROM followups WHERE status='pending' AND due_at<=?", (db.now(),))
    for f in due:
        lead = _lead(f["lead_id"])
        if not lead or lead["status"] != "new" or not lead["email"] or not lead["email_ok"]:
            db.update("followups", f["id"], status="skipped")
            continue
        subject, body, provider = _compose(lead, "followup")
        status, err = mailer.send(lead["email"], subject, body, lead["id"])
        db.update("followups", f["id"], status="done" if status != "failed" else "failed")
        run = db.insert("workflow_runs", lead_id=lead["id"], trigger="followup.nudge", status="ok", created_at=db.now(), finished_at=db.now())
        db.insert("workflow_steps", run_id=run, name="followup_email", status="ok" if status != "failed" else "failed",
                  detail=f"24h nudge {status} (written by {provider})", error=err, created_at=db.now())
        events.publish("followup.sent", f"Follow-up nudge {status} for {lead['name'] or lead['email']}", {"lead_id": lead["id"]})


def process_no_reply_rules():
    for r in db.query("SELECT * FROM rules WHERE enabled=1 AND trigger='no_reply'"):
        cutoff = (datetime.now() - timedelta(hours=max(r["param"], 1))).strftime("%Y-%m-%d %H:%M:%S")
        for lead in db.query("SELECT id FROM leads WHERE status='new' AND created_at<=?", (cutoff,)):
            if not db.query("SELECT 1 FROM rule_runs WHERE rule_id=? AND lead_id=?", (r["id"], lead["id"]), one=True):
                apply_rule(r, lead["id"])


def maybe_weekly_digest():
    from . import analytics
    n = datetime.now()
    today = n.strftime("%Y-%m-%d")
    if n.weekday() == 0 and n.hour >= 9 and db.get_setting("last_digest") != today:
        db.set_setting("last_digest", today)
        title, body = analytics.generate_report(7)
        to = config.ADMIN_ALERT_EMAIL or (db.query("SELECT email FROM users WHERE role='admin' LIMIT 1", one=True) or {}).get("email")
        if to:
            mailer.send(to, title, body)


def scheduler_loop():
    while True:
        try:
            process_followups()
            process_no_reply_rules()
            maybe_weekly_digest()
        except Exception as e:
            print("scheduler error:", security.mask_pii(str(e)))
        time.sleep(30)


def start_scheduler():
    threading.Thread(target=scheduler_loop, daemon=True, name="scheduler").start()
