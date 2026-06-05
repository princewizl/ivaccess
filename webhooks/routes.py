from flask import Blueprint, request, jsonify
from models import Invite, db

whatsapp_bp = Blueprint("whatsapp", __name__)


@whatsapp_bp.route("/", methods=["GET", "POST"])
def webhook():

    # Meta webhook verification
    if request.method == "GET":
        return request.args.get("hub.challenge", ""), 200

    data = request.get_json(silent=True) or {}

    # Parse WhatsApp status updates here
    # Example:
    #
    # invite = Invite.query.filter_by(code="xyz").first()
    # if invite:
    #     invite.status = "accepted"
    #     db.session.commit()

    return jsonify({"ok": True}), 200