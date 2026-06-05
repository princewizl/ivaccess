import uuid
from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required, current_user
from extensions import db
from models import Event, Invite, WhatsappSmsLog,GlobalPricing
from utils.access import is_owner_or_cohost
from invites.whatsapp import send_whatsapp_invite, send_qr_message
import random

billing_bp = Blueprint("billing", __name__)

def get_invite_price():
    row = GlobalPricing.query.get(1)
    if not row:
        row = GlobalPricing(id=1, invite_price=100)
        db.session.add(row)
        db.session.commit()
    return row.invite_price

@billing_bp.route("/buy-invites", methods=["POST"])
@login_required
def buy_invites():

    data     = request.get_json(silent=True) or {}
    quantity = int(data.get("quantity") or 0)

    if quantity <= 0:
        return jsonify({"error": "quantity must be a positive integer"}), 400

    price = get_invite_price()

    if not price:
        return jsonify({"error": "Invite pricing is not configured"}), 500

    return jsonify({
        "amount":       quantity * price,
        "payment_type": "invites",
        "title":        f"Buy {quantity} Invite Credits",
        "description":  "Invite credit purchase",
        "metadata": {
            "invite_quantity": quantity
        }
    })