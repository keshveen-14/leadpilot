"""Dashboard statistics, AI insights and weekly report generation."""
import json
from datetime import datetime, timedelta
from . import config, db, llm, mailer


def _ts(days):
    return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")


def _count(sql, args=()):
    return db.query(sql, args, one=True)["n"]


def summary(days=30):
    since, prev = _ts(days), _ts(days * 2)
    total = _count("SELECT COUNT(*) n FROM leads WHERE created_at>=?", (since,))
    total_prev = _count("SELECT COUNT(*) n FROM leads WHERE created_at>=? AND created_at<?", (prev, since))
    hot = _count("SELECT COUNT(*) n FROM leads WHERE created_at>=? AND label='Hot'", (since,))
    won = _count("SELECT COUNT(*) n FROM leads WHERE created_at>=? AND status='won'", (since,))
    # average first-response time in minutes (lead created -> first outbound email)
    rows = db.query("""SELECT l.created_at c, MIN(o.created_at) f FROM leads l JOIN outbox o ON o.lead_id=l.id
                       WHERE l.created_at>=? GROUP BY l.id""", (since,))
    fmt, gaps = "%Y-%m-%d %H:%M:%S", []
    for r in rows:
        gaps.append((datetime.strptime(r["f"], fmt) - datetime.strptime(r["c"], fmt)).total_seconds() / 60)
    avg_resp = round(sum(gaps) / len(gaps), 1) if gaps else 0
    by_day = {r["d"]: r["n"] for r in db.query("SELECT substr(created_at,1,10) d, COUNT(*) n FROM leads WHERE created_at>=? GROUP BY d", (since,))}
    series = []
    for i in range(days):
        d = (datetime.now() - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
        series.append({"date": d, "count": by_day.get(d, 0)})
    bins = [0] * 5
    for r in db.query("SELECT score FROM leads WHERE created_at>=?", (since,)):
        bins[min(4, r["score"] // 20)] += 1
    funnel = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) n FROM leads WHERE created_at>=? GROUP BY status", (since,))}
    runs = db.query("SELECT status, COUNT(*) n FROM workflow_runs WHERE created_at>=? GROUP BY status", (since,))
    run_total = sum(r["n"] for r in runs)
    run_ok = sum(r["n"] for r in runs if r["status"] == "ok")
    msgs = db.query("""SELECT SUM(CASE WHEN feedback=1 THEN 1 ELSE 0 END) up, SUM(CASE WHEN feedback=-1 THEN 1 ELSE 0 END) down,
                       SUM(CASE WHEN role='user' THEN 1 ELSE 0 END) asked FROM messages WHERE created_at>=?""", (since,), one=True)
    gaps_n = _count("SELECT COALESCE(SUM(count),0) n FROM unanswered WHERE created_at>=?", (since,))
    asked = msgs["asked"] or 0
    checklist = [
        {"key": "ai", "label": "Connect a free AI provider (Gemini or Groq)", "done": bool(llm.configured()), "to": "#/integrations"},
        {"key": "email", "label": "Connect email delivery (SMTP or Resend)", "done": mailer.mode() != "simulated", "to": "#/integrations"},
        {"key": "kb", "label": "Add your own knowledge documents", "done": _count("SELECT COUNT(*) n FROM kb_docs") > 9, "to": "#/knowledge"},
        {"key": "chat", "label": "Test the chatbot on the public site", "done": _count("SELECT COUNT(*) n FROM conversations WHERE source!='seed'") > 0, "to": "/"},
    ]
    return {
        "days": days,
        "kpis": {"total": total, "total_prev": total_prev, "hot": hot, "conversion": round(100 * won / total, 1) if total else 0,
                 "avg_response_min": avg_resp, "workflow_success": round(100 * run_ok / run_total) if run_total else 100},
        "series": series, "score_bins": bins,
        "funnel": [{"stage": s, "count": funnel.get(s, 0)} for s in ("new", "contacted", "qualified", "won", "lost")],
        "by_source": db.query("SELECT source name, COUNT(*) n FROM leads WHERE created_at>=? GROUP BY source ORDER BY n DESC", (since,)),
        "by_course": db.query("SELECT course name, COUNT(*) n FROM leads WHERE created_at>=? AND course!='' GROUP BY course ORDER BY n DESC LIMIT 6", (since,)),
        "by_language": db.query("SELECT language name, COUNT(*) n FROM leads WHERE created_at>=? GROUP BY language ORDER BY n DESC", (since,)),
        "chatbot": {"conversations": _count("SELECT COUNT(*) n FROM conversations WHERE created_at>=?", (since,)), "questions": asked,
                    "unanswered": gaps_n, "answer_rate": round(100 * (1 - gaps_n / asked)) if asked else 100,
                    "up": msgs["up"] or 0, "down": msgs["down"] or 0},
        "tasks": {"open": _count("SELECT COUNT(*) n FROM tasks WHERE done=0"), "overdue": _count("SELECT COUNT(*) n FROM tasks WHERE done=0 AND due_at<?", (db.now(),))},
        "unanswered_open": _count("SELECT COUNT(*) n FROM unanswered WHERE resolved=0"),
        "activity": db.query("SELECT type, text, created_at FROM events ORDER BY id DESC LIMIT 12"),
        "checklist": checklist,
    }


def _heuristic_insights(s):
    k, out = s["kpis"], []
    if s["by_source"]:
        top = s["by_source"][0]
        out.append(f"{top['name'].title()} is the largest lead source with {top['n']} of {k['total']} leads.")
    delta = k["total"] - k["total_prev"]
    out.append(f"Lead volume is {'up' if delta >= 0 else 'down'} {abs(delta)} versus the previous {s['days']} days; {k['hot']} are Hot and should be called first.")
    if s["unanswered_open"]:
        out.append(f"The chatbot could not answer {s['unanswered_open']} question(s). Adding them to the knowledge base will raise the answer rate.")
    elif s["tasks"]["overdue"]:
        out.append(f"{s['tasks']['overdue']} follow-up task(s) are overdue.")
    elif s["by_course"]:
        out.append(f"{s['by_course'][0]['name']} drives the most interest ({s['by_course'][0]['n']} leads).")
    return out[:3]


def insights(days=30):
    s = summary(days)
    if llm.configured():
        try:
            data = {k: s[k] for k in ("kpis", "by_source", "by_course", "chatbot", "tasks", "unanswered_open")}
            out = llm.complete("You are a sharp admissions analytics assistant. Using only the JSON, return ONLY JSON "
                               '{"insights":["...","...","..."]}: three specific, actionable one-sentence observations with numbers.',
                               [{"role": "user", "content": json.dumps(data)}], json_mode=True, max_tokens=300, purpose="insights")
            parsed = llm.parse_json(out["text"])
            if parsed and parsed.get("insights"):
                return {"insights": [str(i) for i in parsed["insights"]][:3], "provider": out["provider"]}
        except llm.LLMUnavailable:
            pass
    llm.log_offline("insights")
    return {"insights": _heuristic_insights(s), "provider": "offline"}


def generate_report(days=7):
    s, ins = summary(days), insights(days)
    k, c = s["kpis"], s["chatbot"]
    title = f"{config.COMPANY} lead report: last {days} days"
    lines = [title, "", f"New leads: {k['total']} (previous period: {k['total_prev']})", f"Hot leads: {k['hot']}",
             f"Conversion to won: {k['conversion']}%", f"Average first response: {k['avg_response_min']} min",
             f"Workflow success rate: {k['workflow_success']}%", f"Chatbot: {c['conversations']} conversations, {c['answer_rate']}% answered, {c['unanswered']} knowledge gaps", "",
             "Top sources: " + ", ".join(f"{r['name']} ({r['n']})" for r in s["by_source"][:4]),
             "Top courses: " + ", ".join(f"{r['name']} ({r['n']})" for r in s["by_course"][:4]), "", "Insights"]
    lines += [f"- {i}" for i in ins["insights"]]
    body = "\n".join(lines)
    db.insert("reports", title=title, body=body, created_at=db.now())
    return title, body
