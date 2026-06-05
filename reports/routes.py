import csv
import io
from flask import Blueprint, send_file, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from models import db, Event, Invite, EventCoHost
from utils.access import is_owner_or_cohost, event_permission_required

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


def _csv_response(filename, headers, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)

    output = io.BytesIO(buffer.getvalue().encode("utf-8-sig"))
    output.seek(0)

    return send_file(
        output,
        mimetype="text/csv",
        as_attachment=True,
        download_name=filename,
    )


@reports_bp.route("/event/<int:event_id>.csv", methods=["GET"])
@event_permission_required("can_download_event_report")
@login_required
def download_event_report(event_id):
    event = Event.query.get_or_404(event_id)

    member = EventCoHost.query.filter_by(
        event_id=event.id,
        user_id=current_user.id,
        is_active=True
    ).first()

    allowed = (
        current_user.id == event.user_id
        or (member and member.can_download_event_report)
    )
    if not allowed:
        return render_error(403)

    invites = (
        Invite.query.filter_by(event_id=event.id)
        .order_by(Invite.created_at.desc())
        .all()
    )

    rows = [
        [
            i.id,
            i.name,
            i.phone,
            i.seats,
            i.status,
            i.code,
            "Yes" if i.is_attended else "No",
            i.created_at.strftime("%Y-%m-%d %H:%M") if i.created_at else "",
        ]
        for i in invites
    ]

    headers = ["ID", "Name", "Phone", "Seats", "Status", "Code", "Attended", "Created At"]
    return _csv_response(f"event_{event.id}_report.csv", headers, rows)


@reports_bp.route("/all.csv", methods=["GET"])
@event_permission_required("can_download_event_report")
@login_required
def download_all_reports():
    events = Event.query.filter_by(user_id=current_user.id).all()

    rows = []
    for event in events:
        total = Invite.query.filter_by(event_id=event.id).count()
        confirmed = Invite.query.filter_by(event_id=event.id, status="confirmed").count()
        accepted = Invite.query.filter_by(event_id=event.id, status="accepted").count()
        sent = Invite.query.filter_by(event_id=event.id, status="sent").count()
        declined = Invite.query.filter_by(event_id=event.id, status="declined").count()

        rows.append([
            event.id,
            event.name,
            event.date or "",
            event.venue or "",
            total,
            sent,
            accepted,
            confirmed,
            declined,
        ])

    headers = ["Event ID", "Event", "Date", "Venue", "Total Invites", "Sent", "Accepted", "Confirmed", "Declined"]
    return _csv_response("all_events_report.csv", headers, rows)