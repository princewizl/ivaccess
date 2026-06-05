from flask import Blueprint, request, jsonify
from models import db, Invite
from utils.access import event_permission_required

scanner_bp = Blueprint('scanner', __name__)


@scanner_bp.route('/verify_code2', methods=['POST'])
@event_permission_required("can_scan")
def verify_code():
    code = request.json.get('code')

    invite = Invite.query.filter_by(code=code).first()

    if not invite:
        return jsonify({"status": "invalid"}), 404

    if invite.status == 'confirmed':
        return jsonify({"status": "used"})

    invite.status = 'confirmed'
    db.session.commit()

    return jsonify({
        "status": "valid",
        "name": invite.name,
        "event": invite.event.name,
        "seats": invite.seats
    })