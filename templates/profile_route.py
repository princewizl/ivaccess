# ================================================================
# Add this to your dashboard blueprint file (dashboard.py / routes.py)
# Adjust the import paths to match your project structure.
# ================================================================

# ── Add to existing imports ──────────────────────────────────────
# from app.auth.utils import get_reset_serializer   ← wherever yours lives
# from app.email import send_email
# from app.models import User, Event, Invite, SubscriptionPlan


def _profile_remaining(user):
    """Compute remaining invite credits for any user."""
    sub = user.subscription
    if not sub:
        return 0
    plan_credits  = (sub.plan.monthly_invites if sub.plan else 0)
    extra_credits = (sub.extra_invites or 0)
    used_credits  = (sub.invites_used   or 0)
    return max(0, plan_credits + extra_credits - used_credits)


def _base_ctx(current_user):
    """Shared context vars that base.html needs on every dashboard page."""
    return dict(
        badge_events  = Event.query.filter_by(user_id=current_user.id).count(),
        badge_invites = Invite.query.join(Event).filter(
                            Event.user_id == current_user.id,
                            Invite.status == "accepted",
                        ).count(),
        remaining_invites = _profile_remaining(current_user),
        events        = Event.query.filter_by(user_id=current_user.id).all(),
        subscription_plans = SubscriptionPlan.query.all(),
    )


# ── Routes ───────────────────────────────────────────────────────

@dashboard_bp.route("/profile", methods=["GET", "POST"])
@dashboard_bp.route("/profile/<int:user_id>", methods=["GET", "POST"])
@login_required
def profile_page(user_id=None):
    # ── Resolve target user ──────────────────────────────────────
    if user_id and current_user.role != "admin":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.profile_page"))

    target  = User.query.get_or_404(user_id) if user_id else current_user
    is_self = (target.id == current_user.id)

    # ── Handle POST actions ──────────────────────────────────────
    if request.method == "POST":
        action = request.form.get("action", "")

        # ── 1. Update profile info ───────────────────────────────
        if action == "update_info":
            full_name = request.form.get("full_name", "").strip()
            username  = request.form.get("username",  "").strip()
            email     = request.form.get("email",     "").strip().lower()
            phone     = request.form.get("phone",     "").strip()

            if not full_name or not username or not email:
                flash("Name, username, and email are required.", "danger")
            elif User.query.filter(User.email == email, User.id != target.id).first():
                flash("That email is already in use.", "danger")
            elif User.query.filter(User.username == username, User.id != target.id).first():
                flash("That username is already taken.", "danger")
            else:
                target.full_name = full_name
                target.username  = username
                target.email     = email
                target.phone     = phone or None

                # Admin-only fields when editing someone else
                if current_user.role == "admin" and not is_self:
                    target.role      = request.form.get("role", target.role)
                    target.is_active = request.form.get("is_active") == "1"

                db.session.commit()
                flash("Profile updated successfully.", "success")

        # ── 2. Change password ───────────────────────────────────
        elif action == "change_password":
            new_pw     = request.form.get("new_password",     "")
            confirm_pw = request.form.get("confirm_password", "")

            # Self-edits require current password verification
            if is_self:
                current_pw = request.form.get("current_password", "")
                if not target.check_password(current_pw):
                    flash("Current password is incorrect.", "danger")
                    return redirect(url_for("dashboard.profile_page", user_id=user_id))

            if len(new_pw) < 10:
                flash("Password must be at least 10 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("Passwords do not match.", "danger")
            else:
                try:
                    target.set_password(new_pw)
                    db.session.commit()
                    flash("Password changed successfully.", "success")
                except ValueError as exc:
                    flash(str(exc), "danger")

        # ── 3. Send password reset email (admin only) ────────────
        elif action == "send_reset_email" and current_user.role == "admin":
            token      = get_reset_serializer().dumps(target.email, salt="password-reset-salt")
            reset_link = url_for("auth.reset_password_token", token=token, _external=True)
            try:
                send_email(
                    subject  = "Reset your IVACCESS password",
                    recipient = target.email,
                    text_body = (
                        f"Hello {target.full_name},\n\n"
                        f"An administrator has initiated a password reset for your account.\n\n"
                        f"Reset link (expires in 1 hour):\n{reset_link}"
                    ),
                    html_body = (
                        f"<p>Hello <b>{target.full_name}</b>,</p>"
                        f"<p>An administrator has initiated a password reset for your account.</p>"
                        f"<p><a href='{reset_link}'>Reset your password</a></p>"
                        f"<p>This link expires in 1 hour.</p>"
                    ),
                )
                flash(f"Password reset email sent to {target.email}.", "success")
            except Exception as exc:
                current_app.logger.exception("Reset email failed: %s", exc)
                flash("Failed to send reset email.", "danger")

        return redirect(url_for("dashboard.profile_page", user_id=user_id))

    # ── GET — render ─────────────────────────────────────────────
    all_users = (
        User.query.order_by(User.full_name).all()
        if current_user.role == "admin" else []
    )

    return render_template(
        "profile.html",
        target           = target,
        is_self          = is_self,
        is_admin_view    = (current_user.role == "admin" and not is_self),
        is_admin         = (current_user.role == "admin"),
        target_remaining = _profile_remaining(target),
        all_users        = all_users,
        **_base_ctx(current_user),
    )
