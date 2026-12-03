"""SQLite access layer (stdlib sqlite3, WAL mode). One short-lived connection per call keeps it thread-safe."""
import os, sqlite3, json
from contextlib import closing
from datetime import datetime
from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, password_hash TEXT,
  role TEXT DEFAULT 'counsellor', active INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT, course TEXT, message TEXT,
  source TEXT DEFAULT 'form', utm TEXT DEFAULT '', language TEXT DEFAULT 'en', score INTEGER DEFAULT 0, label TEXT DEFAULT 'Cold',
  intent TEXT DEFAULT '', sentiment TEXT DEFAULT '', summary TEXT DEFAULT '', next_action TEXT DEFAULT '', reasoning TEXT DEFAULT '',
  status TEXT DEFAULT 'new', owner_id INTEGER, tags TEXT DEFAULT '[]', email_ok INTEGER DEFAULT 1,
  created_at TEXT, updated_at TEXT, last_contact_at TEXT);
CREATE INDEX IF NOT EXISTS idx_leads_email ON leads(email);
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, lead_id INTEGER, session_id TEXT UNIQUE, mode TEXT DEFAULT 'bot',
  language TEXT DEFAULT 'en', unread INTEGER DEFAULT 0, meta TEXT DEFAULT '{}', source TEXT DEFAULT 'widget', created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, conv_id INTEGER, role TEXT, content TEXT, provider TEXT DEFAULT '',
  latency_ms INTEGER DEFAULT 0, citations TEXT DEFAULT '[]', feedback INTEGER DEFAULT 0, created_at TEXT);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conv_id);
CREATE TABLE IF NOT EXISTS kb_docs(id INTEGER PRIMARY KEY, title TEXT, content TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY, title TEXT, level TEXT, duration_weeks INTEGER, fee INTEGER, mode TEXT,
  description TEXT, tags TEXT DEFAULT '', eligibility TEXT DEFAULT '', outcomes TEXT DEFAULT '', active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS workflow_runs(id INTEGER PRIMARY KEY, lead_id INTEGER, trigger TEXT, status TEXT, created_at TEXT, finished_at TEXT);
CREATE TABLE IF NOT EXISTS workflow_steps(id INTEGER PRIMARY KEY, run_id INTEGER, name TEXT, status TEXT, latency_ms INTEGER DEFAULT 0,
  detail TEXT DEFAULT '', error TEXT DEFAULT '', created_at TEXT);
CREATE TABLE IF NOT EXISTS rules(id INTEGER PRIMARY KEY, name TEXT, trigger TEXT, conditions TEXT DEFAULT '[]', actions TEXT DEFAULT '[]',
  enabled INTEGER DEFAULT 1, runs INTEGER DEFAULT 0, param INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS rule_runs(rule_id INTEGER, lead_id INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS templates(id INTEGER PRIMARY KEY, key TEXT UNIQUE, name TEXT, subject TEXT, body TEXT, tone TEXT DEFAULT 'friendly');
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, lead_id INTEGER, to_email TEXT, subject TEXT, body TEXT, status TEXT, error TEXT DEFAULT '', created_at TEXT);
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, lead_id INTEGER, name TEXT, email TEXT, slot_start TEXT, slot_end TEXT,
  status TEXT DEFAULT 'confirmed', created_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS uq_booking_slot ON bookings(slot_start) WHERE status='confirmed';
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, lead_id INTEGER, title TEXT, due_at TEXT, done INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, lead_id INTEGER, text TEXT, author TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS followups(id INTEGER PRIMARY KEY, lead_id INTEGER, due_at TEXT, status TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS unanswered(id INTEGER PRIMARY KEY, question TEXT, suggested TEXT DEFAULT '', count INTEGER DEFAULT 1,
  resolved INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, user_name TEXT, action TEXT, detail TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS webhooks(id INTEGER PRIMARY KEY, url TEXT, secret TEXT, enabled INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS api_keys(id INTEGER PRIMARY KEY, name TEXT, key_hash TEXT, prefix TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, type TEXT, text TEXT, data TEXT DEFAULT '{}', created_at TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS llm_log(id INTEGER PRIMARY KEY, provider TEXT, purpose TEXT, ok INTEGER, latency_ms INTEGER, tokens INTEGER,
  error TEXT DEFAULT '', created_at TEXT);
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, title TEXT, body TEXT, created_at TEXT);
"""


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def conn():
    c = sqlite3.connect(config.DB_PATH, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def init():
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    with closing(conn()) as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        c.commit()


def query(sql, args=(), one=False):
    with closing(conn()) as c:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    with closing(conn()) as c:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid


def insert(table, **vals):
    cols = ",".join(vals)
    return execute(f"INSERT INTO {table}({cols}) VALUES({','.join('?' * len(vals))})", tuple(vals.values()))


def update(table, row_id, **vals):
    if not vals:
        return
    sets = ",".join(f"{k}=?" for k in vals)
    execute(f"UPDATE {table} SET {sets} WHERE id=?", (*vals.values(), row_id))


def get_setting(key, default=None):
    r = query("SELECT value FROM settings WHERE key=?", (key,), one=True)
    return json.loads(r["value"]) if r else default


def set_setting(key, value):
    execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))


def audit(user, action, detail=""):
    insert("audit", user_name=user or "system", action=action, detail=str(detail)[:300], created_at=now())
