from flask import Blueprint, request, render_template, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required
from models import User, SubscriptionPlan, UserSubscription
from extensions import db, login_manager
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from routes.events import save_image, send_email, SignatureExpired,BadSignature,get_reset_serializer
import re

auth_bp = Blueprint("auth", __name__, template_folder="../templates")

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("dashboard.index"))

        flash("Invalid credentials", "danger")

    return render_template("login.html")

def _clean_phone(value: str | None) -> str:
    return re.sub(r"\D+", "", value or "").strip()

@auth_bp.route("/register", methods=["GET", "POST"])
@login_required
def register():
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip()
        country_code = (request.form.get("country_code") or "").strip()
        phone_number = (request.form.get("phone_number") or "").strip()
        password = request.form.get("password") or ""
        role = request.form.get("role") or "client"

        if "@" not in email:
            flash("Please provide a valid email address.", "danger")
            return redirect(url_for("dashboard.index"))

        if len(password) < 10:
            flash("Password must be at least 10 characters long.", "danger")
            return redirect(url_for("dashboard.index"))

        cleaned_phone = _clean_phone(phone_number)
        cleaned_code = _clean_phone(country_code)

        if not cleaned_phone:
            flash("Please enter a valid phone number.", "danger")
            return redirect(url_for("dashboard.index"))

        phone = f"+{cleaned_code}{cleaned_phone}" if cleaned_code else f"+{cleaned_phone}"

        try:
            user = User(
                full_name=full_name,
                phone=phone,
                email=email,
                role=role,
            )
            user.set_password(password)

            # ── AUTOMATICALLY ASSIGN ENTRY SUBSCRIPTION ──
            entry_plan = SubscriptionPlan.query.filter_by(code="s1").first()
            if not entry_plan:
                flash("Registration failed: Default 'Entry' subscription plan not found.", "danger")
                return redirect(url_for("dashboard.index"))

            user.subscription = UserSubscription(
                plan_id=entry_plan.id,
                invite_credits_total=entry_plan.invite_limit,
                status="active"
            )

            db.session.add(user)
            db.session.commit()
            flash("Account created", "success")
            return redirect(url_for("dashboard.index"))
            
        except IntegrityError:
            db.session.rollback()
            flash("Unable to create account. Please try again.", "danger")
            return redirect(url_for("dashboard.index"))

    return redirect(url_for("dashboard.index"))


@auth_bp.route("/register_client", methods=["GET", "POST"])
def register_client():
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip()
        country_code = (request.form.get("country_code") or "").strip()
        phone_number = (request.form.get("phone_number") or "").strip()
        password = request.form.get("password") or ""
        username = 'none'
        role = "client"

        if "@" not in email:
            flash("Please provide a valid email address.", "danger")
            return render_template("register.html")

        if len(password) < 10:
            flash("Password must be at least 10 characters long.", "danger")
            return render_template("register.html")

        cleaned_phone = _clean_phone(phone_number)
        cleaned_code = _clean_phone(country_code)

        if not cleaned_phone:
            flash("Please provide a valid phone number.", "danger")
            return render_template("register.html")

        cleaned_phone = cleaned_phone.lstrip("0")
        phone = f"+{cleaned_code}{cleaned_phone}"

        try:
            existing_phone = User.query.filter_by(phone=phone).first()
            if existing_phone:
                flash("An account already exists with this phone number.", "danger")
                return render_template("register.html")

            existing_email = User.query.filter_by(email=email).first()
            if existing_email:
                flash("An account already exists with this email.", "danger")
                return render_template("register.html")

            user = User(
                full_name=full_name,
                phone=phone,
                email=email,
                role=role,
                username=username,
            )
            user.set_password(password)

            # ── AUTOMATICALLY ASSIGN ENTRY SUBSCRIPTION ──
            entry_plan = SubscriptionPlan.query.filter_by(code="s1").first()
            if not entry_plan:
                flash("Registration failed: Default 'Entry' subscription plan not found.", "danger")
                return render_template("register.html")

            user.subscription = UserSubscription(
                plan_id=entry_plan.id,
                invite_credits_total=entry_plan.invite_limit,
                status="active"
            )

            db.session.add(user)
            db.session.commit()

            flash("Account created successfully.", "success")
            return redirect(url_for("auth.login"))

        except IntegrityError:
            db.session.rollback()
            flash("Unable to create account. Please try again.", "danger")
            return render_template("register.html", form=request.form)

    return render_template("register.html")

@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        user = User.query.filter_by(email=email).first()

        # Always return the same message to avoid email enumeration
        if user:
            serializer = get_reset_serializer()
            token = serializer.dumps(email, salt="password-reset-salt")
            reset_link = url_for("auth.reset_password_token", token=token, _external=True)

            text_body = f"""
You requested a password reset.

Reset your password here:
{reset_link}

This link will expire in 1 hour.
"""
            html_body = f"""
<p>You requested a password reset.</p>
<p><a href="{reset_link}">Reset your password</a></p>
<p>This link will expire in 1 hour.</p>
"""
            try:
                send_email(
                    subject="Reset your password",
                    recipient=email,
                    text_body=text_body,
                    html_body=html_body
                )
            except Exception as e:
                current_app.logger.exception("Reset email failed: %s", e)

        flash("If that email exists in our system, a reset link has been sent.", "info")
        return redirect(url_for("auth.login"))

    return render_template("reset_password.html")

@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password_token(token):
    serializer = get_reset_serializer()

    try:
        email = serializer.loads(token, salt="password-reset-salt", max_age=3600)
    except SignatureExpired:
        flash("Reset link has expired. Please request a new one.", "danger")
        return redirect(url_for("auth.reset_password"))
    except BadSignature:
        flash("Invalid reset link.", "danger")
        return redirect(url_for("auth.reset_password"))

    user = User.query.filter_by(email=email).first_or_404()

    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if len(password) < 10:
            flash("Password must be at least 10 characters long.", "danger")
            return render_template("reset_password_confirm.html", token=token)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password_confirm.html", token=token)

        user.set_password(password)
        db.session.commit()

        flash("Password updated successfully. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("reset_password_confirm.html", token=token)

@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))