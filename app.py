"""
app.py — application factory
"""

import os
from dotenv import load_dotenv
from errors import register_error_handlers
# Load environment variables from .env file before anything else
load_dotenv()

from flask import Flask
from extensions import db, login_manager, bcrypt, mail
from models import User, Event, EventCoHost, Invite
from flask_login import current_user
from sqlalchemy import func


def create_app():
    app = Flask(__name__)
    register_error_handlers(app)
    app.config.from_object("config.Config")

    # ── WhatsApp config from .env ──────────────────────────────────
    app.config["WHATSAPP_TOKEN"] = os.getenv("WHATSAPP_TOKEN", "")
    app.config["WHATSAPP_PHONE_NUMBER_ID"] = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    app.config["WHATSAPP_BUSINESS_ACCOUNT_ID"] = os.getenv("WHATSAPP_BUSINESS_ACCOUNT_ID", "")
    app.config["WHATSAPP_VERIFY_TOKEN"] = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    app.config["META_APP_ID"] = os.getenv("META_APP_ID", "")
    app.config["META_APP_SECRET"] = os.getenv("META_APP_SECRET", "")
    app.config["FLW_PUBLIC_KEY"] = os.getenv("FLW_PUBLIC_KEY", "")
    app.config["FLW_SECRET_KEY"] = os.getenv("FLW_SECRET_KEY", "")
    app.config["FLW_WEBHOOK_SECRET"] = os.getenv("FLW_WEBHOOK_SECRET", "")
    app.config["FLW_REDIRECT_URL"] = os.getenv("FLW_REDIRECT_URL", "")
    app.config["PREFERRED_URL_SCHEME"] = "https"
    app.config["SERVER_NAME"] = "ivaccess.pythonanywhere.com"

    # Mail config
    app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER")
    app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", 465))
    app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "False").lower() == "true"
    app.config["MAIL_USE_SSL"] = os.getenv("MAIL_USE_SSL", "True").lower() == "true"
    app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME")
    app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD")
    app.config["MAIL_DEFAULT_SENDER"] = ("IVACCESS", os.getenv("MAIL_USERNAME"))
    mail.init_app(app)

    # ── Gallery config ─────────────────────────────────────────────
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))

    app.config["UPLOAD_FOLDER"] = os.path.join(
        BASE_DIR,
        "static",
        "uploads"
    )

    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

    app.config["ALLOWED_IMAGE_EXTENSIONS"] = {
        "png",
        "jpg",
        "jpeg",
        "gif",
        "webp"
    }

    # ── Extensions ────────────────────────────────────────────────
    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # ── Blueprints ────────────────────────────────────────────────
    from auth.routes import auth_bp
    from dashboard.routes import dashboard_bp
    from invites.routes import invites_bp
    from routes.events import events_bp
    from scanner.routes import scanner_bp
    from webhooks.routes import whatsapp_bp
    from web_invites.routes import web_invite_bp
    from reports.routes import reports_bp
    from invites.billing import billing_bp
    from api_routes import api_bp
    from payments.routes import payments_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp, url_prefix="/dashboard")
    app.register_blueprint(invites_bp)
    app.register_blueprint(events_bp, url_prefix="/events")
    app.register_blueprint(scanner_bp)
    app.register_blueprint(whatsapp_bp)
    app.register_blueprint(web_invite_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(payments_bp)

    # ── Create tables ─────────────────────────────────────────────
    with app.app_context():
        db.create_all()

    return app


# ── Entry point ───────────────────────────────────────────────────
app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False)