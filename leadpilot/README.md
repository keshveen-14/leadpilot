# LeadPilot by Codenixia

AI lead-capture and admissions assistant: public website with a chatbot, lead scoring, automated workflows, counselling bookings and an admin dashboard.

Author: Keshveen

## Features
- Public site with a left-side feature panel: Programs, Course finder, Book counselling, Enquire, FAQ
- Nova chatbot widget: retrieval answers from the knowledge base, general AI/tech answers, Hindi and English, voice input, human takeover
- Conversational lead capture, lead scoring, automation rules, email templates, workflows
- Admin dashboard: leads, pipeline, conversations, bookings, analytics, knowledge base, unanswered questions, AI observability, audit log
- Offline fallback: works without any API key

## How the chatbot answers
1. Codenixia facts (fees, dates, policies) come only from the knowledge base, so nothing is invented.
2. General AI, ML, LLM, Python and career questions come from the built-in pack (`app/general_kb.py`). With a Gemini or Groq key, the LLM answers any such question.
3. Unknown company-specific questions are logged under Unanswered questions for staff to answer.

## Run locally
```bash
pip install -r requirements.txt
cp .env.example .env      # optional: add GEMINI_API_KEY and/or GROQ_API_KEY
python run.py
```
Open http://localhost:8000 (site) and http://localhost:8000/admin (staff).

Demo logins:
- Admin: admin@codenixia.com / Admin@123
- Counsellor: counsellor@codenixia.com / Counsel@123

## Key settings (.env)
| Variable | Purpose |
|---|---|
| GEMINI_API_KEY / GROQ_API_KEY | Enable LLM answers (free tiers) |
| SECRET_KEY | Set a strong value in production |
| PUBLIC_BASE_URL | Your deployed URL |
| SMTP_* or RESEND_API_KEY | Real emails (otherwise simulated) |
| TELEGRAM_*, SLACK_WEBHOOK_URL, DISCORD_WEBHOOK_URL | Team alerts |
| SEED_DEMO | 1 loads demo data, 0 for a clean start |

## Deploy
Render: use `render.yaml`. Docker: `docker build -t leadpilot . && docker run -p 8000:8000 --env-file .env leadpilot`.

## Embed the chatbot on any site
```html
<script src="https://YOUR-HOST/widget.js"></script>
```

## Extend the knowledge
- Official info: Admin > Knowledge base.
- General topics: add `(title, text)` entries to `app/general_kb.py`.

## Structure
- `app/`: Flask backend (chat, rag, llm, leads, workflow, routes)
- `static/`: public site, admin UI, chat widget
- `tests/`: unit tests
