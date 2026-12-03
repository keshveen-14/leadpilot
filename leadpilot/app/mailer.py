"""Email delivery. SMTP or Resend when configured; otherwise messages are stored in the Outbox as 'simulated'
so every workflow stays demonstrable without credentials."""
import json, re, smtplib, urllib.request
from email.message import EmailMessage
from . import config, db


def render(text, **vars):
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: str(vars.get(m.group(1), "")), text or "")


def template(key):
    return db.query("SELECT * FROM templates WHERE key=?", (key,), one=True)


def mode():
    return "smtp" if config.SMTP["host"] else "resend" if config.RESEND_KEY else "simulated"


def make_ics(summary, start, end, description=""):
    f = lambda s: s.replace("-", "").replace(":", "").replace(" ", "T")
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Codenixia//LeadPilot//EN\r\nBEGIN:VEVENT\r\n"
            f"UID:{f(start)}@codenixia\r\nDTSTAMP:{f(db.now())}\r\nDTSTART:{f(start)}\r\nDTEND:{f(end)}\r\n"
            f"SUMMARY:{summary}\r\nDESCRIPTION:{description}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


def send(to, subject, body, lead_id=None, ics=None):
    """Send (or simulate) one email. Always records an outbox row and returns its status."""
    status, error = "simulated", ""
    try:
        if config.SMTP["host"]:
            msg = EmailMessage()
            msg["From"], msg["To"], msg["Subject"] = config.SMTP["sender"], to, subject
            msg.set_content(body)
            if ics:
                msg.add_attachment(ics.encode(), maintype="text", subtype="calendar", filename="counselling.ics")
            with smtplib.SMTP(config.SMTP["host"], config.SMTP["port"], timeout=15) as s:
                s.starttls()
                if config.SMTP["user"]:
                    s.login(config.SMTP["user"], config.SMTP["password"])
                s.send_message(msg)
            status = "sent"
        elif config.RESEND_KEY:
            req = urllib.request.Request("https://api.resend.com/emails", method="POST",
                                         data=json.dumps({"from": config.SMTP["sender"], "to": [to], "subject": subject, "text": body}).encode(),
                                         headers={"Authorization": f"Bearer {config.RESEND_KEY}", "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=15).read()
            status = "sent"
    except Exception as e:
        status, error = "failed", f"{type(e).__name__}: {str(e)[:150]}"
    db.insert("outbox", lead_id=lead_id, to_email=to, subject=subject, body=body, status=status, error=error, created_at=db.now())
    return status, error
