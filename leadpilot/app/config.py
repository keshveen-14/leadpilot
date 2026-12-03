"""Central configuration. Reads environment variables (and an optional .env file)."""
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_dotenv():
    path = os.path.join(BASE, ".env")
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def env(key, default=""):
    return os.environ.get(key, default)


COMPANY = env("COMPANY_NAME", "Codenixia")
PRODUCT = "LeadPilot"
DATA_DIR = env("DATA_DIR", os.path.join(BASE, "data"))
DB_PATH = env("DB_PATH", os.path.join(DATA_DIR, "leadpilot.db"))
SECRET = env("SECRET_KEY", "dev-secret-change-me")
BASE_URL = env("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
TZ = env("TZ", "Asia/Kolkata")
CORS_ORIGINS = [o.strip() for o in env("CORS_ORIGINS", "*").split(",") if o.strip()]

LLM_ORDER = [p.strip() for p in env("LLM_ORDER", "gemini,groq").split(",") if p.strip()]
GEMINI_KEY, GEMINI_MODEL = env("GEMINI_API_KEY"), env("GEMINI_MODEL", "gemini-3.5-flash")
GROQ_KEY, GROQ_MODEL = env("GROQ_API_KEY"), env("GROQ_MODEL", "llama-3.3-70b-versatile")

SMTP = dict(host=env("SMTP_HOST"), port=int(env("SMTP_PORT", "587") or 587),
            user=env("SMTP_USER"), password=env("SMTP_PASS"), sender=env("MAIL_FROM", "admissions@codenixia.com"))
RESEND_KEY = env("RESEND_API_KEY")
ADMIN_ALERT_EMAIL = env("ADMIN_ALERT_EMAIL")
TELEGRAM_TOKEN, TELEGRAM_CHAT = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
DISCORD_WEBHOOK, SLACK_WEBHOOK = env("DISCORD_WEBHOOK_URL"), env("SLACK_WEBHOOK_URL")
SHEETS_WEBHOOK = env("SHEETS_WEBHOOK_URL")
SEED_DEMO = env("SEED_DEMO", "1") == "1"
