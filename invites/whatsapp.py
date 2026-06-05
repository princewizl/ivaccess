"""
invites/whatsapp.py
WhatsApp Cloud API helpers.
Every message attempt writes a WhatsappSmsLog row.
Delivery status is updated later via the webhook.
"""

import requests
from flask import current_app, url_for
from extensions import db
from models import WhatsappSmsLog, EventLink


def _post(payload: dict) -> dict:
    """POST to WhatsApp Cloud API — raises on non-2xx."""
    phone_id = current_app.config["WHATSAPP_PHONE_NUMBER_ID"]
    token    = current_app.config["WHATSAPP_TOKEN"]

    response = requests.post(
        f"https://graph.facebook.com/v20.0/{phone_id}/messages",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type":  "application/json",
        },
        json=payload,
        timeout=30,
    )

    try:
        data = response.json()
    except Exception:
        data = {"raw": response.text}

    if not response.ok:
        current_app.logger.error(
            "WhatsApp API error: status=%s body=%s",
            response.status_code, data,
        )
        raise Exception(f"WhatsApp API {response.status_code}: {data}")

    current_app.logger.info("WhatsApp API success: %s", data)
    return data


def _log(invite, message_id: str, status: str) -> None:
    """
    Write a WhatsappSmsLog row.
    Meta's webhook will later update status to delivered/read/failed.
    """
    log = WhatsappSmsLog(
        invite_id  = invite.id,
        message_id = message_id,
        status     = status,
    )
    db.session.add(log)
    invite.whatsapp_message_id = message_id or invite.whatsapp_message_id
    db.session.commit()


# ──────────────────────────────────────────────────────────────────────
# Step 1 — Acceptance request
# ──────────────────────────────────────────────────────────────────────
def send_whatsapp_invite(invite) -> None:
    event = invite.event
    link = EventLink.query.filter_by(event_id=invite.event_id).first()
    if not link:
        raise Exception(f"No EventLink found for event_id={invite.event_id}")
    url_token = link.url_token
    banner_path = event.banner_image or "img/event_placeholder.jpg"
    banner_url = url_for("static", filename=banner_path, _external=True)
    try:
        result = _post({
            "messaging_product": "whatsapp",
            "to": invite.phone,
            "type": "template",
            "template": {
                "name": "send_invitations_whatsapp_cloud",
                "language": {"code": "en"},
                "components": [
                    {
                        "type": "header",
                        "parameters": [
                            {
                                "type": "image",
                                "image": {
                                    "link": banner_url
                                }
                            }
                        ]
                    },
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": invite.name or ""},
                            {"type": "text", "text": event.name or ""},
                            {"type": "text", "text": event.date or "TBA"},
                            {"type": "text", "text": event.time or "TBA"},
                            {"type": "text", "text": event.venue or "TBA"},
                        ],
                    },
                    {
                        "type": "button",
                        "sub_type": "url",
                        "index": "0",
                        "parameters": [
                            {
                                "type": "text",
                                "text": url_token,
                            }
                        ],
                    },
                ],
            },
        })
        msg_id = result.get("messages", [{}])[0].get("id", "")
        _log(invite, msg_id, "sent")
    except Exception:
        _log(invite, "", "failed")
        raise


# ──────────────────────────────────────────────────────────────────────
# Step 2 — QR code + event details (sent after guest accepts)
# ──────────────────────────────────────────────────────────────────────
def send_qr_message(invite) -> None:
    """
    Send the confirmed invite + QR code template.
    Template: event_qr_invite
    Header:   image (QR code PNG)
    Body:     name, event name, date, seats, invite code
    """
    from flask import url_for
 
    # _external=True → produces https://yourdomain.com/scanner/qr/<code>
    qr_url = url_for("scanner.qr_image", code=invite.code, _external=True)
 
    try:
        result = _post({
            "messaging_product": "whatsapp",
            "to":   invite.phone,
            "type": "template",
            "template": {
                "name":     "event_qr_invite",
                "language": {"code": "en"},
                "components": [
                    {
                        "type": "header",
                        "parameters": [{
                            "type":  "image",
                            "image": {"link": qr_url},
                        }],
                    },
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": invite.name},
                            {"type": "text", "text": invite.event.name},
                            {"type": "text", "text": invite.event.date or "TBA"},
                            {"type": "text", "text": str(invite.seats)},
                            {"type": "text", "text": invite.code},
                        ],
                    },
                ],
            },
        })
        msg_id = result.get("messages", [{}])[0].get("id", "")
        _log(invite, msg_id, "sent")
    except Exception:
        _log(invite, "", "failed")
        raise