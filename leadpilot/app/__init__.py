"""LeadPilot application factory."""
import os, time
from flask import Flask, jsonify, request, send_from_directory
from . import config, db, seed, workflow

STATIC = os.path.join(config.BASE, "static")


def create_app(testing=False):
    os.environ["TZ"] = config.TZ
    if hasattr(time, "tzset"):
        time.tzset()
    app = Flask(__name__, static_folder=STATIC, static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
    db.init()
    seed.run()
    if config.SEED_DEMO and not testing:
        seed.demo_leads()

    from .routes_public import bp as pub
    from .routes_admin import bp as adm
    app.register_blueprint(pub)
    app.register_blueprint(adm)

    @app.before_request
    def preflight():
        if request.method == "OPTIONS" and request.path.startswith("/api/"):
            return "", 204

    @app.after_request
    def headers(resp):
        if request.path.startswith("/api/"):
            origin = request.headers.get("Origin", "")
            allow = "*" if "*" in config.CORS_ORIGINS else (origin if origin in config.CORS_ORIGINS else "")
            if allow:
                resp.headers["Access-Control-Allow-Origin"] = allow
                resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-API-Key"
                resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if not request.path.startswith(("/api/", "/embed-demo")):
            resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if request.path.endswith((".html", "/")) or request.path in ("/admin", "/widget.js"):
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.errorhandler(404)
    def nf(e):
        return (jsonify(error="Not found"), 404) if request.path.startswith("/api/") else send_from_directory(STATIC, "index.html")

    @app.errorhandler(500)
    def err(e):
        return jsonify(error="Something went wrong on our side. Please try again."), 500

    @app.get("/")
    def home():
        return send_from_directory(STATIC, "index.html")

    @app.get("/admin")
    def admin_page():
        return send_from_directory(STATIC, "admin.html")

    @app.get("/embed-demo")
    def embed_demo():
        return send_from_directory(STATIC, "embed-demo.html")

    @app.get("/widget.js")
    def widget():
        return send_from_directory(os.path.join(STATIC, "js"), "widget.js", mimetype="application/javascript")

    if not testing:
        workflow.start_scheduler()
    return app
