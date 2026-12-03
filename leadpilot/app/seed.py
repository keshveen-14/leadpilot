"""Seed demo content (clearly fictional demo data for the Codenixia tenant) so every screen is populated on first boot."""
import json, random
from datetime import datetime, timedelta
from . import db, security, rag

COURSES = [
    ("Generative AI & LLM Engineering", "Intermediate", 12, 24999, "Hybrid", "Build RAG apps, agents and evaluation pipelines with open and hosted LLMs.", "llm,genai,rag,agents,python,prompt", "Python basics; B.Tech/BCA/MCA or working professionals", "Capstone chatbot with retrieval, GitHub portfolio, certificate"),
    ("Python for Data Science", "Beginner", 8, 9999, "Online", "Python, Pandas, NumPy and visualisation from scratch with weekly projects.", "python,data,pandas,beginner,analytics", "No prior coding required; any graduate or final-year student", "5 portfolio projects, certificate"),
    ("Machine Learning Foundations", "Intermediate", 10, 17999, "Hybrid", "Supervised and unsupervised learning, model evaluation and deployment basics.", "ml,machine learning,sklearn,data,models", "Python basics and school-level statistics", "End-to-end ML project, deployed demo"),
    ("AI Automation & Workflow Engineering", "Intermediate", 6, 14999, "Online", "Automate business processes with APIs, webhooks, email and LLM-powered workflows.", "automation,workflow,n8n,api,business,llm", "Basic programming or no-code experience", "3 automation workflows, client-style case study"),
    ("Prompt Engineering Essentials", "Beginner", 4, 5999, "Online", "Practical prompting patterns, structured outputs and safe use of AI tools at work.", "prompt,chatgpt,beginner,productivity,genai", "None. Suitable for non-technical professionals", "Prompt library and certificate"),
    ("Computer Vision with YOLO", "Advanced", 8, 19999, "Offline (Pune)", "Object detection, tracking and edge deployment using YOLO and OpenCV.", "vision,yolo,opencv,detection,deep learning", "Python and ML foundations", "Real-time detection project"),
    ("MLOps & AI Deployment", "Advanced", 8, 21999, "Hybrid", "Docker, CI/CD, monitoring and cloud deployment for ML and LLM applications.", "mlops,docker,cloud,deployment,devops", "Python and one ML project", "Deployed, monitored AI service"),
    ("AI Internship Program", "Intermediate", 12, 0, "Hybrid", "Work on live client-style AI and automation projects with mentor reviews. Selection is through a practical assessment and an interview.", "internship,job,placement,project,experience", "Completion of a Codenixia course or equivalent portfolio", "Experience letter, project references"),
]
KB = [
    ("About Codenixia", "Codenixia is an AI, LLM and automation training and internship provider based in Pune, India. We run project-based programs for students and working professionals.\n\nOur approach is hands-on: every program ends with a portfolio project reviewed by industry mentors."),
    ("FAQ: How do I enrol?", "To enrol, choose a program, share your details through the enquiry form or the chat assistant, and book a free counselling session. A counsellor confirms batch availability and completes your registration."),
    ("FAQ: Are there scholarships or discounts?", "Codenixia offers early-bird discounts and group discounts for colleges. Exact discount amounts depend on the batch, so please ask a counsellor for the current offer."),
    ("FAQ: Do you provide certificates?", "Yes. Every completed program includes a Codenixia certificate. The internship program also provides an experience letter."),
    ("FAQ: What are the batch timings?", "Weekday evening and weekend batches are available for most programs. Offline sessions are held in Pune. Online sessions are live with recordings shared for revision."),
    ("FAQ: Do you offer placement support?", "Codenixia provides resume reviews, mock interviews and referrals to hiring partners. We do not guarantee placement; outcomes depend on performance and market conditions."),
    ("Internship Program Details", "The AI Internship Program is a 12-week program where interns work on live client-style AI and automation projects. Selection is through a practical assessment followed by an interview. Interns receive mentor reviews every week and an experience letter on completion.\n\nApplications are open to Codenixia learners and candidates with an equivalent portfolio."),
    ("Refund and Payment Policy", "Fees can be paid in up to three instalments. A refund request is accepted within 7 days of the first session if less than 20 percent of the program has been delivered. Contact admissions for details."),
    ("Contact and Counselling", "Free counselling sessions are available Monday to Saturday between 10:00 and 17:00 IST. You can book a slot on this website. Our office is in Pune, Maharashtra."),
]
TEMPLATES = [
    ("welcome", "Welcome email (first reply)", "Thanks for your interest in {{course}}, {{name}}",
     "Hi {{name}},\n\nThank you for your interest in {{course}} at {{company}}. Our admissions team has received your enquiry and will reach out shortly.\n\nThe quickest next step is a free 30-minute counselling session where we map the right program to your goals: {{booking_link}}\n\nWarm regards,\nTeam {{company}}", "friendly"),
    ("followup", "24-hour follow-up nudge", "Quick follow-up on {{course}}",
     "Hi {{name}},\n\nJust checking in on your enquiry about {{course}}. If you still have questions on fees, batches or eligibility, reply to this email or pick a counselling slot here: {{booking_link}}\n\nBest,\nTeam {{company}}", "friendly"),
    ("booking_confirmation", "Counselling booking confirmation", "Your counselling session is confirmed for {{slot}}",
     "Hi {{name}},\n\nYour free counselling session with {{company}} is confirmed for {{slot}} (IST). A calendar invite is attached where your email provider supports it.\n\nPlease keep your questions ready. If you need to reschedule, reply to this email.\n\nTeam {{company}}", "formal"),
    ("cold_nurture", "Nurture email for early-stage leads", "A short guide to choosing your first AI program",
     "Hi {{name}},\n\nNot sure where to start? Most beginners begin with Python for Data Science or Prompt Engineering Essentials, then move to Generative AI. When you're ready, we're happy to help you pick: {{booking_link}}\n\nTeam {{company}}", "friendly"),
]
RULES = [
    ("Hot lead: alert team and assign", "created", [{"field": "label", "op": "eq", "value": "Hot"}],
     [{"type": "alert", "text": "Hot lead {{name}} needs a call within 2 hours"}, {"type": "assign", "user_id": "round_robin"}, {"type": "create_task", "title": "Call hot lead {{name}}", "due_hours": 2}], 0),
    ("Cold lead: send nurture email", "created", [{"field": "label", "op": "eq", "value": "Cold"}],
     [{"type": "send_email", "template": "cold_nurture"}, {"type": "add_tag", "tag": "nurture"}], 0),
    ("Internship enquiries: tag and task", "created", [{"field": "course", "op": "contains", "value": "Internship"}],
     [{"type": "add_tag", "tag": "internship"}, {"type": "create_task", "title": "Share internship assessment details with {{name}}", "due_hours": 24}], 0),
    ("No reply in 48h: escalate", "no_reply", [{"field": "score", "op": "gte", "value": 40}],
     [{"type": "alert", "text": "{{name}} has not been contacted for 48 hours"}, {"type": "add_tag", "tag": "overdue"}], 48),
]
NAMES = ["Aarav Sharma", "Ananya Iyer", "Rohan Deshmukh", "Sneha Kulkarni", "Vikram Patil", "Priya Nair", "Kunal Mehta", "Isha Gupta", "Aditya Joshi", "Neha Rao",
         "Siddharth Pawar", "Meera Reddy", "Harsh Agarwal", "Pooja Bhat", "Rahul Verma", "Tanvi Shah", "Omkar Jadhav", "Divya Menon", "Yash Chauhan", "Shruti Kale",
         "Manav Singh", "Riya Thakur", "Arjun Nambiar", "Kavya Pillai", "Nikhil Bhosale", "Sakshi More", "Devansh Malhotra", "Aishwarya Gaikwad", "Varun Saxena", "Mrunal Wagh"]
SOURCES = ["website", "chat", "form", "linkedin", "college-drive", "referral"]
QUESTIONS = ["Do you provide hostel accommodation?", "Is there a placement guarantee?", "Can I pay fees by EMI?", "Are classes recorded?"]


def run(force=False):
    if db.query("SELECT COUNT(*) n FROM users", one=True)["n"] and not force:
        return False
    for email, name, pw, role in (("admin@codenixia.com", "Admin", "Admin@123", "admin"), ("counsellor@codenixia.com", "Priya Counsellor", "Counsel@123", "counsellor"),
                                  ("rahul@codenixia.com", "Rahul Counsellor", "Counsel@123", "counsellor")):
        db.insert("users", email=email, name=name, password_hash=security.hash_password(pw), role=role, created_at=db.now())
    for c in COURSES:
        db.insert("courses", title=c[0], level=c[1], duration_weeks=c[2], fee=c[3], mode=c[4], description=c[5], tags=c[6], eligibility=c[7], outcomes=c[8])
    for t, body in KB:
        db.insert("kb_docs", title=t, content=body, updated_at=db.now())
    for k, n, s, b, tone in TEMPLATES:
        db.insert("templates", key=k, name=n, subject=s, body=b, tone=tone)
    for n, tr, cond, act, p in RULES:
        db.insert("rules", name=n, trigger=tr, conditions=json.dumps(cond), actions=json.dumps(act), param=p, enabled=1)
    for q in QUESTIONS:
        db.insert("unanswered", question=q, count=random.randint(1, 4), created_at=db.now())
    db.set_setting("availability", {"days": [0, 1, 2, 3, 4, 5], "start": 10, "end": 17, "slot_minutes": 30})
    rag.invalidate()
    return True


def demo_leads(n=30):
    """Backdated demo leads, conversations, runs and bookings so charts and tables are populated."""
    if db.query("SELECT COUNT(*) n FROM leads", one=True)["n"]:
        return
    rnd = random.Random(7)
    users = [u["id"] for u in db.query("SELECT id FROM users")]
    titles = [c["title"] for c in db.query("SELECT title FROM courses")]
    for i in range(n):
        name = NAMES[i % len(NAMES)]
        created = datetime.now() - timedelta(days=rnd.randint(30, 55) if i % 4 == 0 else rnd.randint(0, 29), hours=rnd.randint(0, 20), minutes=rnd.randint(0, 59))
        score = rnd.choice([12, 25, 33, 45, 52, 58, 64, 72, 78, 85, 91])
        label = "Hot" if score >= 70 else "Warm" if score >= 40 else "Cold"
        status = rnd.choices(["new", "contacted", "qualified", "won", "lost"], [3, 3, 2, 1.2, 0.8])[0]
        course = rnd.choice(titles)
        c = created.strftime("%Y-%m-%d %H:%M:%S")
        lid = db.insert("leads", name=name, email=f"{name.lower().replace(' ', '.')}@example.com", phone=f"+91{rnd.randint(7000000000, 9999999999)}", course=course,
                        message=rnd.choice(["Want to know the fees and next batch.", "Interested in the internship after this course.", "Is this suitable for a final-year student?", "Looking to switch to AI from IT support."]),
                        source=rnd.choice(SOURCES), language=rnd.choices(["en", "hi"], [8, 1.5])[0], score=score, label=label,
                        intent="buying" if score >= 60 else "info", sentiment="positive" if score >= 50 else "neutral",
                        summary=f"{name.split()[0]} is exploring {course}.", next_action="Call within 2 hours and offer a counselling slot" if score >= 70 else "Send brochure and invite to counselling",
                        reasoning="[offline] Demo data scored from intent signals.", status=status, owner_id=rnd.choice(users + [None]),
                        tags=json.dumps(["demo"] + (["internship"] if "Internship" in course else [])), created_at=c, updated_at=c, last_contact_at=c)
        run = db.insert("workflow_runs", lead_id=lid, trigger="lead.created", status=rnd.choices(["ok", "partial"], [9, 1])[0], created_at=c, finished_at=c)
        for nm, ms, det in (("validate", 4, "Email and phone look valid"), ("score", rnd.randint(300, 1200), f"{label} ({score}/100)"), ("auto_reply", rnd.randint(200, 900), "Email simulated"),
                            ("alert", 12, "Notified in-app"), ("log", 8, "Logged to database + CSV"), ("followup", 3, "Scheduled" if label == "Hot" else "Skipped"), ("rules", 6, "No automation rules matched")):
            db.insert("workflow_steps", run_id=run, name=nm, status="ok", latency_ms=ms, detail=det, created_at=c)
        if i % 3 == 0:
            cid = db.insert("conversations", lead_id=lid, session_id=f"seed-{i}", language="en", source="seed", created_at=c, updated_at=c)
            for role, text in (("user", f"Hi, I'd like details about {course}."), ("assistant", "Happy to help. The program is project-based with weekly mentor reviews. Could I have your name and email?"),
                               ("user", f"I'm {name}, {name.lower().replace(' ', '.')}@example.com")):
                db.insert("messages", conv_id=cid, role=role, content=text, provider="offline" if role == "assistant" else "", created_at=c)
        if i % 5 == 0:
            db.insert("tasks", lead_id=lid, title=f"Follow up with {name.split()[0]}", due_at=(datetime.now() + timedelta(hours=rnd.randint(-30, 48))).strftime("%Y-%m-%d %H:%M:%S"), created_at=c)
        db.insert("outbox", lead_id=lid, to_email=f"{name.lower().replace(' ', '.')}@example.com", subject=f"Thanks for your interest in {course}, {name.split()[0]}",
                  body="Thank you for your interest. (demo message)", status="simulated", created_at=(created + timedelta(minutes=rnd.randint(1, 4))).strftime("%Y-%m-%d %H:%M:%S"))
    for i in range(3):
        day = datetime.now() + timedelta(days=i + 1)
        while day.weekday() == 6:
            day += timedelta(days=1)
        start = day.replace(hour=11 + i, minute=0, second=0)
        db.insert("bookings", lead_id=i + 1, name=NAMES[i], email="demo@example.com", slot_start=start.strftime("%Y-%m-%d %H:%M:%S"),
                  slot_end=(start + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"), created_at=db.now())
    for t in ("lead.created", "workflow.done", "kb.gap"):
        db.insert("events", type=t, text={"lead.created": "New Hot lead: Aarav Sharma (85/100) interested in Generative AI & LLM Engineering via website",
                                          "workflow.done": "Workflow #1 finished for lead #1", "kb.gap": "Unanswered question logged: Do you provide hostel accommodation?"}[t], created_at=db.now())
