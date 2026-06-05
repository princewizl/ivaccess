"""
scanner/routes.py
QR code scanner endpoints:
  POST /scanner/verify   — verify a code and mark confirmed
  GET  /scanner/recent   — last N check-ins (AJAX for live page)
  GET  /scanner/qr/<code> — serve QR image PNG
"""

import io
import qrcode
from flask import Blueprint, request, jsonify, send_file, abort
from flask_login import login_required , current_user
from models import db, Invite, EventCoHost
from utils.access import is_event_day_or_later, event_permission_required
scanner_bp = Blueprint("scanner", __name__, url_prefix="/scanner")

def can_scan_event(event):
    if current_user.id == event.user_id:
        return True
    member = EventCoHost.query.filter_by(
        event_id=event.id,
        user_id=current_user.id,
        is_active=True
    ).first()
    return bool(member and member.can_scan)
# ──────────────────────────────────────────────────────────────────────
# Verify & check-in
# ──────────────────────────────────────────────────────────────────────
@scanner_bp.route("/verify_code", methods=["POST"])
@event_permission_required("can_scan")
@login_required
def verify_code():
    code = (request.get_json(silent=True) or {}).get("code", "").strip()
    invite = Invite.query.filter_by(code=code).first()

    if not invite:
        return jsonify({"status": "invalid", "message": "Invite code not found."}), 404

    event = invite.event
    table_name = invite.table.name if invite.table else None

    if not can_scan_event(event):
        return jsonify({"status": "forbidden", "message": "You are not allowed to scan this event."}), 403

    if not is_event_day_or_later(event):
        return jsonify({
            "status": "too_early",
            "message": "Scanning is only allowed on the event day."
        }), 403

    if invite.status == "confirmed":
        return jsonify({
            "status": "used",
            "message": "This invite has already been used.",
            "name": invite.name,
            "event": invite.event.name,
        })

    if invite.status not in ("accepted", "sent", "pending"):
        return jsonify({
            "status": "invalid",
            "message": f"Invite status is '{invite.status}' — cannot check in.",
        }), 400

    invite.status = "confirmed"
    invite.is_attended = True
    db.session.commit()

    return jsonify({
        "status": "valid",
        "name": invite.name,
        "event": invite.event.name,
        "seats": invite.seats,
        "code": invite.code,
        "table_name": table_name,
    })


@scanner_bp.route("/recent", methods=["GET"])
@login_required
def recent_checkins():
    from models import Event as Ev

    checkins = (
        Invite.query.join(Ev)
        .filter(Ev.user_id == current_user.id, Invite.status == "confirmed")
        .order_by(Invite.created_at.desc())
        .limit(20)
        .all()
    )
    items = [{
        "name": inv.name,
        "event": inv.event.name,
        "seats": inv.seats,
        "code": inv.code,
        "checked_at": inv.created_at.strftime("%H:%M") if inv.created_at else "",
    } for inv in checkins]

    return jsonify({"items": items})

# ──────────────────────────────────────────────────────────────────────
# QR image  (PNG served inline — linked from WhatsApp template)
# ──────────────────────────────────────────────────────────────────────
@scanner_bp.route("/qr/<code>")
def qr_image(code):
    invite = Invite.query.filter_by(code=code).first_or_404()

    qr = qrcode.QRCode(
        version           = 1,
        error_correction  = qrcode.constants.ERROR_CORRECT_H,
        box_size          = 10,
        border            = 4,
    )
    qr.add_data(code)
    qr.make(fit=True)

    img    = qr.make_image(fill_color="black", back_color="white")
    buf    = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    return send_file(buf, mimetype="image/png")
