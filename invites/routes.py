"""
invites/routes.py
All invite mutation endpoints plus WhatsApp webhook receiver.
"""

import uuid
from flask import Blueprint, jsonify, request, current_app, url_for
from flask_login import login_required, current_user
from extensions import db
from models import Event, Invite, WhatsappSmsLog, GlobalPricing, EventLink, User,EventCoHost
from utils.access import is_owner_or_cohost
from invites.whatsapp import send_whatsapp_invite, send_qr_message
import random
import re
from routes.events import send_email
from sqlalchemy import or_
from email_templates import (
    guest_invite_html,
    guest_invite_text,
    cohost_new_account_html,
    cohost_new_account_text,
    cohost_existing_account_html,
    cohost_existing_account_text,
)
from utils.access import event_permission_required

invites_bp = Blueprint("invites", __name__)

MAX_RESENDS = 1

def get_invite_price():
    row = GlobalPricing.query.get(1)
    if not row:
        row = GlobalPricing(id=1, invite_price=100)
        db.session.add(row)
        db.session.commit()
    return row.invite_price

def _owned_invite(invite_id: int):
    return (
        Invite.query.join(Event)
        .filter(Invite.id == invite_id, Event.user_id == current_user.id)
        .first_or_404()
    )

def generate_code():
    return f"IV-2025-{random.randint(1000,9999)}"

def _normalize_phone(value: str | None) -> str:
    return re.sub(r"\D+", "", value or "").strip()


def _current_user_phone() -> str:
    for attr in ("phone", "whatsapp_phone", "mobile", "mobile_number"):
        val = getattr(current_user, attr, None)
        if val:
            return _normalize_phone(val)
    return ""


def _is_self_invite(phone: str) -> bool:
    user_phone = _current_user_phone()
    invite_phone = _normalize_phone(phone)
    return bool(user_phone) and bool(invite_phone) and user_phone == invite_phone


def _already_invited(event_id: int, phone: str) -> bool:
    normalized_phone = _normalize_phone(phone)
    if not normalized_phone:
        return False

    existing_invites = Invite.query.filter_by(event_id=event_id).all()
    return any(_normalize_phone(inv.phone) == normalized_phone for inv in existing_invites)


@invites_bp.route('/', methods=['GET'])
@login_required
def get_invites():
    invites = Invite.query.all()

    return jsonify([
        {
            "id": i.id,
            "name": i.name,
            "phone": i.phone,
            "event": i.event.name,
            "seats": i.seats,
            "status": i.status,
            "code": i.code
        } for i in invites
    ])

def consume_invite_credit(user, amount=1):
    sub = user.subscription
    if not sub or sub.status != "active":
        raise ValueError("You do not have an active subscription.")
    if sub.remaining_invites() < amount:
        price = get_invite_price()
        raise ValueError(f"Invite limit reached. Extra invites cost ₦{price:,} each.")
    sub.invite_credits_used += amount

# ──────────────────────────────────────────────────────────────────────
# Add a guest and send initial WhatsApp invite
# ──────────────────────────────────────────────────────────────────────

@invites_bp.route("/invites/add", methods=["POST"])
@login_required
def add_invite():
    data      = request.get_json(silent=True) or {}
    print(f"[DEBUG] Incoming Payload: {data}")
    event_id  = data.get("event_id")
    name      = (data.get("name") or "").strip()
    phone     = (data.get("phone") or "").strip()
    email     = (data.get("email") or "").strip().lower()
    
    send_via  = data.get("send_via", "whatsapp").strip().lower()
    seats     = int(data.get("seats") or 1)

    # ── Strip dummy country codes BEFORE validation ──
    if phone in ['+234', '+1', '+44']: 
        phone = ""

    if not email and not phone:
        return jsonify({"error": "You must provide either an email address or a phone number."}), 400

    if not event_id or not name:
        return jsonify({"error": "Event ID and Guest Name are required."}), 400

    if send_via == "whatsapp" and not phone:
        return jsonify({"error": "Phone number is required for WhatsApp invites."}), 400
    
    if send_via == "email" and not email:
        return jsonify({"error": "Email address is required for Email invites."}), 400
    
    # ── 1. Find the Exact Event ──────────────────────────────────
    ev = Event.query.filter_by(id=event_id).first()
    if not ev:
        return jsonify({"error": "Event not found."}), 404

    # ── 2. Verify Ownership or Co-Host Permissions ───────────────
    is_owner = (ev.user_id == current_user.id)
    
    # Co-hosts are matched by email, NOT user_id!
    cohost_record = EventCoHost.query.filter_by(
        event_id=ev.id,
        email=current_user.email,
        is_active=True
    ).first()
    
    is_active_cohost = False
    if cohost_record and getattr(cohost_record, "can_send_invites", False):
        is_active_cohost = True

    # Block access if they are neither the owner nor an active cohost
    if not is_owner and not is_active_cohost:
         return jsonify({"error": "You do not have permission to send invites for this event."}), 403

    # Convert empty phone strings to proper None for the database
    phone = phone if phone else None

    if phone:
        existing_guest = Invite.query.filter_by(phone=phone, event_id=event_id).first()
        if existing_guest:
            return jsonify({"error": "This phone number has been used before"}), 400

    # ── Duplicate check ──────────────────────────────────────
    if send_via == "whatsapp":
        if _is_self_invite(phone):
            return jsonify({"error": "You cannot invite yourself."}), 400
        normalized_phone = _normalize_phone(phone)
        existing = Invite.query.filter_by(event_id=ev.id).all()
        if any(_normalize_phone(i.phone) == normalized_phone for i in existing if i.phone):
            return jsonify({"error": "This phone number has already been invited."}), 409

    elif send_via == "email":
        if Invite.query.filter_by(event_id=ev.id, email=email).first():
            return jsonify({"error": "This email has already been invited to this event."}), 409

    # ── Deduct credit (ALWAYS deducted from the Event Owner) ──
    tax = User.query.filter_by(id=ev.user_id).first()
    try:
        consume_invite_credit(tax, amount=1)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 402

    # ── Phase 1: persist invite ──
    code   = f"IV-{ev.id}-{uuid.uuid4().hex[:8].upper()}"
    invite = Invite(
        event_id = ev.id,
        name     = name,
        phone    = phone if phone else None,
        email    = email if email else None,
        seats    = seats,
        status   = "pending",
        code     = code,
    )
    db.session.add(invite)
    db.session.flush()          # assign invite.id without committing yet
    db.session.commit()         # hard commit — invite is now permanently saved
    db.session.refresh(invite)  # re-attach to session cleanly for phase 2

    # Quick sanity log so you can verify in your console
    current_app.logger.info(
        "Invite #%s created | send_via=%s | phone=%s | email=%s",
        invite.id, send_via, invite.phone, invite.email,
    )

    # ── Phase 2: dispatch ─────────────────────────────────────
    # Only the status update is inside try/except now.
    # A failure here does NOT undo the invite record.
    if send_via == "whatsapp":
        try:
            send_whatsapp_invite(invite)
            invite.status = "sent"
            db.session.commit()
        except Exception as exc:
            # Status stays "pending" — that's fine, invite still exists
            db.session.rollback()
            current_app.logger.exception("WhatsApp dispatch failed for invite #%s", invite.id)
            return jsonify({
                "warning": f"Invite saved but WhatsApp failed: {exc}",
                "reload": True,
            }), 207

    elif send_via == "email":
        try:
            send_email_invite(invite)
            invite.status = "sent"
            db.session.commit()
        except Exception as exc:
            # Status stays "pending" — invite + email address are already saved
            db.session.rollback()
            current_app.logger.exception("Email dispatch failed for invite #%s", invite.id)
            return jsonify({
                "warning": f"Invite saved but email delivery failed: {exc}",
                "reload": True,
            }), 207

    return jsonify({
        "message": f"Invite sent successfully to {name}.",
        "reload": True,
    }), 201
 


# ════════════════════════════════════════════════════════════
#  send_email_invite  — FIXED: now actually calls send_email()
# ════════════════════════════════════════════════════════════
#
#  ROOT CAUSE OF THE BUG:
#  The previous version built the HTML and set flags but never
#  called send_email().  The function returned silently, so
#  add_invite saw no exception and marked the invite "sent"
#  even though nothing was dispatched.
#
def send_email_invite(invite) -> None:
    """
    Sends a branded HTML invite email to invite.email.
    Raises on any failure so the caller can handle the 207.
    """
    if not invite.email:
        raise ValueError("No email address provided for this invite.")
 
    event = invite.event
    link  = EventLink.query.filter_by(event_id=invite.event_id).first()
    if not link:
        raise Exception(f"No EventLink found for event_id={invite.event_id}")
 
    # Build URLs pointing directly to your production server
    rsvp_url   = f'https://ivaccess.pythonanywhere.com/invite/e/%7B%7B1%7D%7D{link.url_token}'
    
    # ── FIX: Hardcode production domain for static assets in emails ──
    banner_path = event.banner_image or "img/event_placeholder.jpg"
    banner_url  = f"https://ivaccess.pythonanywhere.com/static/{banner_path}"
 
    html_body = guest_invite_html(
        guest_name  = invite.name,
        event_name  = event.name,
        event_date  = event.date  or "TBA",
        event_time  = event.time  or "TBA",
        event_venue = event.venue or "TBA",
        rsvp_url    = rsvp_url,
        seats       = invite.seats or 1,
        banner_url  = banner_url,
    )
    text_body = guest_invite_text(
        guest_name  = invite.name,
        event_name  = event.name,
        event_date  = event.date  or "TBA",
        event_time  = event.time  or "TBA",
        event_venue = event.venue or "TBA",
        rsvp_url    = rsvp_url,
        seats       = invite.seats or 1,
    )
 
    try:
        send_email(
            subject   = f"You're Invited to {event.name} 🎪",
            recipient = invite.email,
            text_body = text_body,
            html_body = html_body,
        )
    except Exception:
        raise

import pandas as pd
from io import BytesIO
from flask import send_file

@invites_bp.route("/invites/template")
@login_required
def download_invite_template():
    """Generates a sample Excel template for users to download."""
    data = {
        "Name": ["John Doe", "Jane Smith"],
        "Phone": ["2348012345678", "2348098765432"],
        "Seats": [1, 2]
    }
    df = pd.DataFrame(data)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Invites')
    output.seek(0)
    
    return send_file(
        output, 
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True, 
        download_name="Invite_Template.xlsx"
    )

@invites_bp.route("/invites/bulk-preview", methods=["POST"])
@login_required
def bulk_preview():
    """Reads file, validates entries, and returns a preview without saving."""
    event_id = request.form.get("event_id")
    file = request.files.get("file")

    if not file or not event_id:
        return jsonify({"error": "File and Event ID are required"}), 400

    # Allow admins to bypass the user_id ownership check
    if current_user.role == 'admin':
        ev = Event.query.filter_by(id=event_id).first()
    else:
        ev = Event.query.filter_by(id=event_id, user_id=current_user.id).first()
        
    if not ev:
        return jsonify({"error": "Event not found or unauthorized"}), 404

    try:
        if file.filename.lower().endswith(".csv"):
            df = pd.read_csv(file)
        else:
            df = pd.read_excel(file)

        # normalize headers
        df.columns = [str(c).strip().lower() for c in df.columns]

        required_cols = ["name", "phone"]
        if not all(col in df.columns for col in required_cols):
            return jsonify({"error": "File must contain 'Name' and 'Phone' columns"}), 400

        preview_data = []
        seen_phones = set()

        for _, row in df.iterrows():
            name = str(row.get("name", "")).strip()
            phone_raw = str(row.get("phone", "")).strip()
            
            # Skip entirely empty rows
            if not name or not phone_raw or phone_raw.lower() == "nan":
                continue

            phone = _normalize_phone(phone_raw)
            seats_val = row.get("seats", 1)

            try:
                seats = int(seats_val) if pd.notna(seats_val) and str(seats_val).strip() != "" else 1
            except Exception:
                seats = 1

            # Validate logic
            status = "valid"
            msg = "OK"

            if _is_self_invite(phone):
                status = "error"
                msg = "Cannot invite yourself"
            elif phone in seen_phones:
                status = "error"
                msg = "Duplicate in file"
            elif _already_invited(ev.id, phone):
                status = "error"
                msg = "Already invited"

            seen_phones.add(phone)
            preview_data.append({
                "name": name,
                "phone": phone,
                "seats": seats,
                "status": status,
                "msg": msg
            })

        return jsonify({"preview": preview_data})

    except Exception as e:
        return jsonify({"error": f"Format error: {str(e)}"}), 500


@invites_bp.route("/invites/bulk-send", methods=["POST"])
@login_required
def bulk_send():
    """Receives validated guests from frontend, saves to DB, and sends invites."""
    data = request.get_json()
    event_id = data.get("event_id")
    guests = data.get("guests", [])

    if not event_id or not guests:
        return jsonify({"error": "Missing event or guest data"}), 400

    # 1. Standardize the admin check into a variable
    is_admin = getattr(current_user, 'role', '') == 'admin'

    # Allow admins to bypass the user_id ownership check
    if is_admin:
        ev = Event.query.filter_by(id=event_id).first()
    else:
        ev = Event.query.filter_by(id=event_id, user_id=current_user.id).first()
        
    if not ev:
        return jsonify({"error": "Event not found or unauthorized"}), 404

    count = 0
    errors = []

    for g in guests:
        name = g.get("name")
        phone = g.get("phone")
        seats = int(g.get("seats", 1))

        # 2. Use the standardized is_admin variable to check credits
        try:
            target_user = ev.user 
            consume_invite_credit(target_user, amount=1)
        except ValueError:
            return jsonify({"error": f"Credit limit reached. Successfully sent {count} invites."}), 402

        code = f"IV-{ev.id}-{uuid.uuid4().hex[:8].upper()}"
        invite = Invite(
            event_id=ev.id,
            name=name,
            phone=phone,
            seats=seats,
            status="pending",
            code=code,
        )
        
        # 3. Explicitly attach the event to prevent relationship loading errors in the sending function
        invite.event = ev 
        
        db.session.add(invite)
        
        # 4. CRITICAL: Flush to the database so the invite gets an ID before sending!
        db.session.flush()

        try:
            send_whatsapp_invite(invite)
            invite.status = "sent"
            count += 1
        except Exception as e:
            current_app.logger.error(f"WhatsApp fail for {name}: {str(e)}")
            errors.append(f"{name} ({phone}): {str(e)}")

    # Commit everything at the very end
    db.session.commit()

    return jsonify({
        "message": f"Sent {count} invites successfully.",
        "failed_count": len(errors),
        "errors": errors[:5],
    }), 201

@invites_bp.route("/invites/<int:invite_id>/send-whatsapp", methods=["POST"])
@login_required
def send_whatsapp(invite_id):
    invite = _owned_invite(invite_id)

    if _is_self_invite(invite.phone):
        return jsonify({"error": "You cannot send an invite to yourself."}), 400

    if invite.resend_count >= MAX_RESENDS:
        return jsonify({"error": f"Maximum {MAX_RESENDS} resends reached."}), 400

    try:
        send_whatsapp_invite(invite)
        invite.status = "sent"
        invite.resend_count += 1
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 500

    return jsonify({
        "message": "WhatsApp message sent.",
        "resend_count": invite.resend_count,
        "reload": True,
    })



# ──────────────────────────────────────────────────────────────────────
# Send QR code invite (after guest accepts)
# ──────────────────────────────────────────────────────────────────────
@invites_bp.route("/invites/<int:invite_id>/send-qr", methods=["POST"])
@login_required
def send_qr(invite_id):
    invite = _owned_invite(invite_id)

    if invite.status not in ("accepted", "sent"):
        return jsonify({"error": "Guest has not accepted yet."}), 400

    try:
        send_qr_message(invite)
        invite.status = "confirmed"
        db.session.commit()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"message": "QR invite sent.", "reload": True})


# ──────────────────────────────────────────────────────────────────────
# Resend (declined → re-invite)
# ──────────────────────────────────────────────────────────────────────
@invites_bp.route("/invites/<int:invite_id>/resend", methods=["POST"])
@login_required
def resend(invite_id):
    invite = _owned_invite(invite_id)

    if _is_self_invite(invite.phone):
        return jsonify({"error": "You cannot send an invite to yourself."}), 400

    if invite.resend_count >= MAX_RESENDS:
        return jsonify({"error": f"Maximum {MAX_RESENDS} resends reached."}), 400

    try:
        send_whatsapp_invite(invite)
        invite.status = "sent"
        invite.resend_count += 1
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 500

    return jsonify({
        "message": "Invite resent.",
        "resend_count": invite.resend_count,
        "reload": True,
    })


# ──────────────────────────────────────────────────────────────────────
# WhatsApp Webhook — NO @login_required (Meta calls this directly)
# ──────────────────────────────────────────────────────────────────────
@invites_bp.route("/invites/webhook", methods=["GET", "POST"])
def webhook():

    # ── GET — Meta verification handshake ────────────────────────
    if request.method == "GET":
        mode      = request.args.get("hub.mode",         "")
        token     = request.args.get("hub.verify_token", "")
        challenge = request.args.get("hub.challenge",    "")

        verify_token = current_app.config.get("WHATSAPP_VERIFY_TOKEN", "")

        if mode == "subscribe" and token == verify_token:
            current_app.logger.info("[Webhook] Verified ✓")
            return challenge, 200, {"Content-Type": "text/plain"}

        current_app.logger.warning(
            "[Webhook] Forbidden — got token '%s' expected '%s'", token, verify_token
        )
        return "Forbidden", 403

    # ── POST — incoming events from Meta ─────────────────────────
    # Always return 200 immediately — Meta retries on non-200
    data = request.get_json(silent=True) or {}

    try:
        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})

                # ── Delivery / read status updates ────────────────
                for status_obj in value.get("statuses", []):
                    msg_id = status_obj.get("id")
                    status = status_obj.get("status")   # delivered | read | failed | sent

                    if msg_id and status:
                        log = WhatsappSmsLog.query.filter_by(message_id=msg_id).first()
                        if log:
                            log.status = status
                            db.session.commit()
                            current_app.logger.info(
                                "[Webhook] Status update: msg_id=%s status=%s", msg_id, status
                            )

                # ── Inbound guest reply (YES / NO) ────────────────
                for msg in value.get("messages", []):
                    from_no = msg.get("from", "")
                    body    = msg.get("text", {}).get("body", "").strip().lower()

                    if not from_no or not body:
                        continue

                    invite = Invite.query.filter_by(
                        phone=from_no, status="sent"
                    ).first()

                    if not invite:
                        continue

                    if body in ("yes", "y", "1", "accept", "ok"):
                        invite.status = "accepted"
                        db.session.commit()
                        current_app.logger.info(
                            "[Webhook] Guest accepted: invite_id=%s", invite.id
                        )
                        # Auto-send QR code
                        try:
                            send_qr_message(invite)
                            invite.status = "confirmed"
                            db.session.commit()
                        except Exception as exc:
                            current_app.logger.error(
                                "[Webhook] QR send failed for invite %s: %s", invite.id, exc
                            )

                    elif body in ("no", "n", "0", "decline"):
                        invite.status = "declined"
                        db.session.commit()
                        current_app.logger.info(
                            "[Webhook] Guest declined: invite_id=%s", invite.id
                        )

    except Exception as exc:
        # Log but never return non-200 — Meta will retry and flood your server
        current_app.logger.error("[Webhook] Processing error: %s", exc)

    return jsonify({"status": "ok"}), 200

