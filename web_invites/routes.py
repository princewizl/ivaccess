"""
web_invite/routes.py
Guest-facing invitation flow (no login required) with dual phone/email verification.

Routes
------
GET  /invite/e/<token>         → invite_lock.html  (gate page)
POST /verify                   → JSON  validate identifier (phone or email) vs guest list
GET  /invite/details/<token>   → invite_details.html
POST /rsvp                     → JSON  accept / decline
POST /wish                     → JSON  save well wish
GET  /api/gallery              → JSON  gallery items for an event
"""

import os
from datetime import datetime
from flask import (
    Blueprint, render_template, request, jsonify,
    abort, current_app, url_for, Response
)
from models import db, EventLink, Invite, InvitationAccessLog, WellWish, EventGallery, Event

web_invite_bp = Blueprint(
    "web_invite",
    __name__,
    template_folder="../invites/templates",   # points at invites/templates/
)


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────

def _clean_phone(raw: str) -> str:
    """Strip spaces, dashes, parentheses for consistent comparison."""
    if not raw:
        return ""
    for ch in (" ", "-", "(", ")", "."):
        raw = raw.replace(ch, "")
    return raw


def _find_invite(event_id: int, identifier: str):
    """
    Looks up a guest within a specific event using either phone or email.
    1. Tries exact case-insensitive email match first.
    2. Tries exact phone match.
    3. Falls back to matching the last 10 digits of the phone number.
    """
    if not identifier:
        return None
        
    target = identifier.strip()

    # 1. Try matching via Email (Case-Insensitive)
    invite = Invite.query.filter(
        Invite.event_id == event_id,
        db.func.lower(Invite.email) == target.lower()
    ).first()
    if invite:
        return invite

    # 2. Try matching via Phone (Exact Cleaned Match)
    cleaned_phone = _clean_phone(target)
    invite = Invite.query.filter_by(event_id=event_id, phone=cleaned_phone).first()
    if invite:
        return invite

    # 3. Try matching on last 10 digits of Phone
    if len(cleaned_phone) >= 10:
        suffix = cleaned_phone[-10:]
        for inv in Invite.query.filter_by(event_id=event_id).all():
            if inv.phone and _clean_phone(inv.phone).endswith(suffix):
                return inv

    return None


# ─────────────────────────────────────────────────────────────────────
# 1. Lock / Gate page
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/invite/e/<path:token>")
def invite_gate(token: str):
    # Clean bad WhatsApp placeholder if present
    token = token.replace("{{1}}", "").replace("%7B%7B1%7D%7D", "")

    link = EventLink.query.filter_by(url_token=token).first_or_404()

    if not link.enable_web_rsvp:
        return render_template("invite_closed.html", event=link.event), 410

    link.views = (link.views or 0) + 1
    db.session.commit()

    return render_template("invite_lock.html", link=link)


# ─────────────────────────────────────────────────────────────────────
# 2. Dual Verification (Phone or Email)
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/verify", methods=["POST"])
def verify_guest():
    """
    Body: { identifier, token }  -- identifier can be phone OR email
    Returns full invite payload on success.
    """
    data = request.get_json(silent=True) or {}
    
    # Accept 'identifier' but fall back to 'phone' or 'email' keys to maintain frontend compatibility
    identifier = data.get("identifier") or data.get("phone") or data.get("email") or ""
    identifier = identifier.strip()
    token = (data.get("token") or "").strip()

    if not identifier or not token:
        return jsonify({"valid": False, "message": "Verification entry and token are required."}), 400

    link = EventLink.query.filter_by(url_token=token).first()
    if not link:
        return jsonify({"valid": False, "message": "Invalid invitation link."}), 404

    if not link.enable_web_rsvp:
        return jsonify({"valid": False, "message": "RSVP is closed for this event."}), 403

    # Run the dual logic lookup scoped to this event
    invite = _find_invite(link.event_id, identifier)

    # Log attempt
    log = InvitationAccessLog(
        event_link_id = link.id,
        phone         = identifier[:50],  # Keeps track of whatever input string they used
        success       = invite is not None,
    )
    db.session.add(log)
    db.session.commit()

    if not invite:
        return jsonify({
            "valid":   False,
            "message": "This phone number or email address is not on the guest list. "
                       "Please contact the host.",
        }), 403

    event = link.event

    # Build QR url if already accepted/confirmed
    qr_url = None
    if invite.status in ("accepted", "confirmed"):
        qr_url = url_for("scanner.qr_image", code=invite.code, _external=False)

    return jsonify({
        "valid":          True,
        "token":          token,
        "event_id":       event.id,
        "invite_id":      invite.id,
        "identifier":     identifier,
        "guest_name":     invite.name,
        "seats":          invite.seats,
        "current_status": invite.status,
        "qr_url":         qr_url,
        "event": {
            "id":              event.id,
            "name":            event.name,
            "desc":            getattr(event, "description", "") or "",
            "date":            event.date or "",
            "time":            event.time or "",
            "venue":           event.venue or "",
            "wishes_enabled":  link.enable_well_wishes,
            "gallery_enabled": link.enable_gallery,
            "qr_on_accept":    link.enable_qr_on_accept,
        },
    })


# ─────────────────────────────────────────────────────────────────────
# 3. Invitation details page
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/invite/details/<token>")
def invite_details(token: str):
    """
    Renders invitation details page. Uses query parameters to load the safe guest session.
    """
    link = EventLink.query.filter_by(url_token=token).first_or_404()
    event = Event.query.filter_by(id=link.event_id).first()

    # Read tracking query param (can be phone, email, or a unified identifier)
    identifier = request.args.get("identifier") or request.args.get("phone") or request.args.get("email")

    invite = None
    if identifier:
        invite = _find_invite(event.id, identifier)

    return render_template(
        "invite_details.html",
        link=link,
        event=event,
        invite=invite
    )


# ─────────────────────────────────────────────────────────────────────
# 4. RSVP — accept or decline
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/rsvp", methods=["POST"])
def rsvp():
    """
    Body: { identifier, token, status ('accepted'|'declined'), seats }
    Updates status seamlessly via dual identity validation matching.
    """
    data   = request.get_json(silent=True) or {}
    identifier = data.get("identifier") or data.get("phone") or data.get("email") or ""
    token  = (data.get("token") or "").strip()
    status = (data.get("status") or "").strip()
    seats_req = int(data.get("seats") or 1)

    if status not in ("accepted", "declined"):
        return jsonify({"error": "status must be 'accepted' or 'declined'."}), 400

    link = EventLink.query.filter_by(url_token=token).first()
    if not link:
        return jsonify({"error": "Invalid invitation link."}), 404

    # Target the precise account using the adaptive lookup engine
    invite = _find_invite(link.event_id, identifier)
    if not invite:
        return jsonify({"error": "Guest not found."}), 404

    # Already checked in — just return QR
    if invite.status == "confirmed":
        return jsonify({
            "success": True,
            "status":  "confirmed",
            "qr_url":  url_for("scanner.qr_image", code=invite.code, _external=False),
            "code":    invite.code,
        })

    # Clamp seats to invite allocation
    if status == "accepted":
        invite.seats  = min(seats_req, invite.seats)
        invite.status = "accepted"
        db.session.commit()

        # Send QR via WhatsApp if toggle is on
        if link.enable_qr_on_accept:
            try:
                from invites.whatsapp import send_qr_message
                send_qr_message(invite)
                invite.status = "confirmed"
                db.session.commit()
            except Exception as exc:
                current_app.logger.warning("QR send failed (web RSVP): %s", exc)

        return jsonify({
            "success": True,
            "status":  invite.status,
            "qr_url":  url_for("scanner.qr_image", code=invite.code, _external=False),
            "code":    invite.code,
        })

    # Declined
    invite.status = "declined"
    db.session.commit()
    return jsonify({"success": True, "status": "declined"})


# ─────────────────────────────────────────────────────────────────────
# 5. Well Wishes — guest submits
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/wish", methods=["POST"])
def save_wish():
    data     = request.get_json(silent=True) or {}
    event_id = data.get("event_id")
    message  = (data.get("message") or "").strip()
    author   = (data.get("author_name") or "Anonymous").strip()

    if not message or not event_id:
        return jsonify({"error": "message and event_id are required."}), 400

    link = EventLink.query.filter_by(event_id=event_id).first()
    if not link or not link.enable_well_wishes:
        return jsonify({"error": "Well wishes are disabled for this event."}), 403

    wish = WellWish(
        event_id=event_id,
        message=message,
        author_name=author,
        approved=True,
    )
    db.session.add(wish)
    db.session.commit()

    return jsonify({"message": "Your wish has been sent! 🎉"})


# ─────────────────────────────────────────────────────────────────────
# 6. Gallery — read-only for guests
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/api/gallery")
def api_gallery():
    event_id = request.args.get("event_id", type=int)
    if not event_id:
        return jsonify({"items": []}), 400

    link = EventLink.query.filter_by(event_id=event_id).first()
    if not link or not link.enable_gallery:
        return jsonify({"items": []}), 403

    items = (
        EventGallery.query
        .filter_by(event_id=event_id, type="image")
        .order_by(EventGallery.created_at.desc())
        .all()
    )
    return jsonify({
        "items": [
            {
                "id": item.id,
                "media_url": url_for("static", filename=item.media_url),
                "type": item.type,
            }
            for item in items
        ]
    })


# ─────────────────────────────────────────────────────────────────────
# 7. Calendar .ics download
# ─────────────────────────────────────────────────────────────────────

@web_invite_bp.route("/invite/calendar/<token>")
def download_ics(token: str):
    """
    Generates and serves a .ics file so invitees can add the event
    to their calendar with one tap.
    """
    link  = EventLink.query.filter_by(url_token=token).first_or_404()
    event = link.event

    # Parse date/time strings (stored as "YYYY-MM-DD" and "HH:MM")
    try:
        dt_str  = f"{event.date} {event.time or '00:00'}"
        dt_start = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        dt_start = datetime.utcnow()

    dt_end = dt_start.replace(hour=min(dt_start.hour + 3, 23))  # default 3-hr duration

    def _fmt(dt):
        return dt.strftime("%Y%m%dT%H%M%S")

    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//IVACCESS//EN\r\n"
        "BEGIN:VEVENT\r\n"
         f"UID:{token}@theivaccess.com\r\n"
         f"DTSTART:{_fmt(dt_start)}\r\n"
         f"DTEND:{_fmt(dt_end)}\r\n"
         f"SUMMARY:{event.name}\r\n"
         f"LOCATION:{event.venue or ''}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )

    return Response(
        ics,
        mimetype  = "text/calendar",
        headers   = {"Content-Disposition": f'attachment; filename="event.ics"'},
    )