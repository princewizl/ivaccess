from flask import Blueprint, request, jsonify, redirect, render_template, url_for,flash, current_app
from models import db, Event,EventLink, Invite, EventGallery,UserSubscription,SubscriptionPlan ,EventCoHost, User, GlobalPricing, EventTable, SaveTheDate
from flask_login import login_required, current_user
import secrets
import uuid
from werkzeug.utils import secure_filename
import os
from utils.access import is_owner_or_cohost, event_permission_required
from flask import Blueprint, request, render_template, redirect, url_for, flash, current_app
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash
import secrets

from models import User
from extensions import db, login_manager, mail
from email_templates import (
    guest_invite_html,
    guest_invite_text,
    cohost_new_account_html,
    cohost_new_account_text,
    cohost_existing_account_html,
    cohost_existing_account_text,
)

events_bp = Blueprint('events', __name__)

def allowed_image(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]

def get_invite_price():
    row = GlobalPricing.query.get(1)
    if not row:
        row = GlobalPricing(id=1, invite_price=100)
        db.session.add(row)
        db.session.commit()
    return row.invite_price

def save_image(file_storage, subfolder: str) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_image(file_storage.filename):
        raise ValueError("Invalid image format.")
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    safe_name = secure_filename(filename)
    upload_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, safe_name)
    file_storage.save(file_path)
    return f"uploads/{subfolder}/{safe_name}"

def send_email(subject, recipient, text_body, html_body=None):
    msg = Message(
        subject=subject,
        recipients=[recipient],
        body=text_body,
        html=html_body
    )
    mail.send(msg)


def generate_temp_password(length=12):
    # URL-safe, strong enough for a temporary password
    return secrets.token_urlsafe(length)[:length]


def get_reset_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])

from functools import wraps

def luxury_plus_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        sub = getattr(current_user, "subscription", None)
        if not sub or not sub.plan or not sub.plan.can_table_management:
            return jsonify({"error": "Table management is available on Luxury Plus only."}), 403
        return fn(*args, **kwargs)
    return wrapper

@events_bp.route('/', methods=['GET'])
@login_required
def get_events():
    events = Event.query.all()
    return jsonify([
        {
            "id": e.id,
            "name": e.name,
            "date": e.date,
            "time": e.time,
            "venue": e.venue,
            "capacity": e.capacity,
            "invites": e.total_invites
        } for e in events
    ])

@events_bp.route("/get/guest", methods=["GET"])
@event_permission_required("can_view_guest_list")
@login_required
def get_guests():
    event_id = request.args.get("event_id", type=int)

    if event_id:
        event = Event.query.filter_by(id=event_id).first_or_404()
        if not is_owner_or_cohost(event.id, "can_view_guest_list"):
            return render_error(403)

        guests = (
            db.session.query(Invite, Event.name.label("event_name"))
            .join(Event, Invite.event_id == Event.id)
            .filter(Invite.event_id == event.id)
            .order_by(Invite.created_at.desc())
            .all()
        )
    else:
        guests = (
            db.session.query(Invite, Event.name.label("event_name"))
            .join(Event, Invite.event_id == Event.id)
            .filter(Event.user_id == current_user.id)
            .order_by(Invite.created_at.desc())
            .all()
        )

    guest_list = []
    for invite, event_name in guests:
        guest_list.append({
            "id": invite.id,
            "name": invite.name,
            "phone": invite.phone,
            "event": event_name,
            "seats": invite.seats,
            "status": invite.status,
            "table": invite.table.name if invite.table else None,
            "created_at": invite.created_at.strftime("%Y-%m-%d %H:%M"),
        })
    return jsonify({"guests": guest_list})


@events_bp.route("/create", methods=["POST"])
@login_required
def create_event():
    """Handle event creation via HTML form POST submission."""
    name = request.form.get("name", "").strip()
    date = request.form.get("date")
    time = request.form.get("time")
    venue = request.form.get("venue", "").strip()
    capacity = request.form.get("capacity") or 0
    seats = request.form.get("seats") or 1
    description = request.form.get("description", "").strip()
    if not name or not date or not venue:
        flash("Please fill out all required fields.", "danger")
        return redirect(url_for("dashboard.index"))
    try:
        banner_file = request.files.get("banner_image")
        gallery_files = request.files.getlist("gallery_images")
        banner_path = None
        if banner_file and banner_file.filename:
            banner_path = save_image(banner_file, "banners")
        event = Event(
            user_id=current_user.id,
            name=name,
            date=date,
            time=time,
            venue=venue,
            description=description,
            max_seats=int(seats),
            capacity=int(capacity),
            total_invites=0,
            banner_image=banner_path,
        )
        db.session.add(event)
        db.session.flush()
        event_link = EventLink(
            event_id=event.id,
            url_token=secrets.token_urlsafe(10),
            enable_web_rsvp="enable_rsvp" in request.form,
            enable_qr_on_accept="enable_qr" in request.form,
            enable_well_wishes="enable_wishes" in request.form,
            enable_gallery="enable_gallery" in request.form,
            require_whatsapp_verification=True,
        )
        db.session.add(event_link)
        for file in gallery_files:
            if file and file.filename:
                image_path = save_image(file, "gallery")
                gallery_item = EventGallery(
                    event_id=event.id,
                    media_url=image_path,
                    type="image",
                )
                db.session.add(gallery_item)
        db.session.commit()
        flash("Event created successfully.", "success")
    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")
    except Exception as e:
        db.session.rollback()
        flash(f"Failed to create event: {str(e)}", "danger")
    return redirect(url_for("dashboard.index"))
 
 
# ════════════════════════════════════════════════════════════
#  add_cohost  — updated to use email_templates
# ════════════════════════════════════════════════════════════
 
@events_bp.route("/<int:event_id>/cohosts", methods=["POST"])
@login_required
def add_cohost(event_id):
    event = Event.query.get_or_404(event_id)
 
    if event.user_id != current_user.id and current_user.role != "admin":
        flash("Forbidden. Only the event owner or admin can add co-hosts.", "danger")
        return redirect(url_for("dashboard.events_page"))
 
    full_name = request.form.get("full_name", "").strip()
    email     = request.form.get("email", "").strip().lower()
 
    if not email:
        flash("Email is required.", "danger")
        return redirect(url_for("dashboard.events_page"))
 
    user          = User.query.filter_by(email=email).first()
    temp_password = None
    created_user  = False
 
    if not user:
        temp_password = generate_temp_password(12)
        user = User(
            full_name = full_name or email.split("@")[0],
            email     = email,
            phone     = request.form.get("phone", "").strip(),
            role      = "client", 
        )
        user.set_password(temp_password)

        # ── AUTOMATICALLY ASSIGN ENTRY SUBSCRIPTION FOR NEW CO-HOSTS ──
        entry_plan = SubscriptionPlan.query.filter_by(code="s1").first()
        if not entry_plan:
            flash("Failed to add co-host: Default 'Entry' subscription plan missing from database.", "danger")
            return redirect(url_for("dashboard.events_page"))

        user.subscription = UserSubscription(
            plan_id=entry_plan.id,
            invite_credits_total=entry_plan.invite_limit,
            status="active"
        )
 
        db.session.add(user)
        db.session.flush()
        created_user = True
 
    cohost = EventCoHost.query.filter_by(event_id=event.id, email=email).first()
    if not cohost:
        cohost = EventCoHost(event_id=event.id, email=email)
 
    cohost.user_id                   = user.id
    cohost.can_send_invites          = "can_send_invites"          in request.form
    cohost.can_scan                  = "can_scan"                  in request.form
    cohost.can_view_guest_list       = "can_view_guest_list"       in request.form
    cohost.can_download_event_report = "can_download_event_report" in request.form
    cohost.can_download_all_reports  = "can_download_all_reports"  in request.form
    cohost.can_edit_event            = "can_edit_event"            in request.form
 
    db.session.add(cohost)
    db.session.commit()
 
    login_url = url_for("auth.login", _external=True)
 
    try:
        if created_user and temp_password:
            send_email(
                subject   = f"You've been added as co-host for {event.name}",
                recipient = email,
                text_body = cohost_new_account_text(
                    user.full_name, event.name, email, temp_password, login_url
                ),
                html_body = cohost_new_account_html(
                    user.full_name, event.name, email, temp_password, login_url
                ),
            )
        else:
            send_email(
                subject   = f"Co-host access for {event.name}",
                recipient = email,
                text_body = cohost_existing_account_text(
                    user.full_name, event.name, login_url
                ),
                html_body = cohost_existing_account_html(
                    user.full_name, event.name, login_url
                ),
            )
    except Exception as e:
        current_app.logger.exception("Failed to send cohost email: %s", e)
 
    flash(f"Co-host {email} added successfully.", "success")
    return redirect(url_for("dashboard.events_page"))

@events_bp.route("/<int:event_id>/edit", methods=["POST"])
@login_required
@event_permission_required("can_edit_event")
def edit_event(event_id):
    event = Event.query.get_or_404(event_id)

    # owner can always edit
    if event.user_id != current_user.id:
        cohost = EventCoHost.query.filter_by(
            event_id=event.id,
            email=current_user.email,
            is_active=True
        ).first()
        if not cohost or not cohost.can_edit_event:
            return render_error(403)

    event.name = request.form.get("name", "").strip()
    event.date = request.form.get("date")
    event.time = request.form.get("time")
    event.venue = request.form.get("venue", "").strip()
    event.description = request.form.get("description", "").strip()
    event.capacity = int(request.form.get("capacity") or 0)
    event.max_seats = int(request.form.get("seats") or 1)

    banner_file = request.files.get("banner_image")
    if banner_file and banner_file.filename:
        event.banner_image = save_image(banner_file, "banners")

    db.session.commit()
    return jsonify({"message": "Event updated successfully."}), 200

@events_bp.route("/<int:event_id>/tables", methods=["GET"])
@login_required
@luxury_plus_required
def get_event_tables(event_id):
    event = Event.query.get_or_404(event_id)

    if event.user_id != current_user.id and not is_owner_or_cohost(event.id, "can_edit_event"):
        return render_error(403)

    tables = EventTable.query.filter_by(event_id=event.id).order_by(EventTable.created_at.asc()).all()

    return jsonify({
        "tables": [
            {
                "id": t.id,
                "name": t.name,
                "seats": t.seats,
                "used": len(t.invites),
                "remaining": max((t.seats or 0) - len(t.invites), 0),
                "invites": [
                    {"id": i.id, "name": i.name, "phone": i.phone}
                    for i in t.invites
                ]
            }
            for t in tables
        ]
    })

@events_bp.route("/<int:event_id>/tables/create", methods=["POST"])
@login_required
@luxury_plus_required
def create_event_table(event_id):
    event = Event.query.get_or_404(event_id)

    if event.user_id != current_user.id and not is_owner_or_cohost(event.id, "can_edit_event"):
        return render_error(403)

    name = request.form.get("name", "").strip()
    seats = int(request.form.get("seats") or 8)

    if not name:
        count = EventTable.query.filter_by(event_id=event.id).count() + 1
        name = f"Table {count}"

    table = EventTable(event_id=event.id, name=name, seats=seats)
    db.session.add(table)
    db.session.commit()

    return jsonify({"message": "Table created successfully."}), 201

@events_bp.route("/<int:event_id>/tables/assign", methods=["POST"])
@login_required
@luxury_plus_required
def assign_invite_to_table(event_id):
    event = Event.query.get_or_404(event_id)

    if event.user_id != current_user.id and not is_owner_or_cohost(event.id, "can_edit_event"):
        return render_error(403)

    invite_id = request.form.get("invite_id", type=int)
    table_id   = request.form.get("table_id", type=int)

    invite = Invite.query.filter_by(id=invite_id, event_id=event.id).first_or_404()
    table  = EventTable.query.filter_by(id=table_id, event_id=event.id).first_or_404()

    assigned_count = Invite.query.filter_by(event_id=event.id, table_id=table.id).count()
    if assigned_count >= table.seats:
        return jsonify({"error": "This table is full."}), 400

    invite.table_id = table.id
    db.session.commit()

    return jsonify({"message": f"{invite.name} assigned to {table.name}."}), 200

@events_bp.route("/<int:event_id>/tables/unassign", methods=["POST"])
@login_required
@luxury_plus_required
def unassign_invite_from_table(event_id):
    event = Event.query.get_or_404(event_id)

    if event.user_id != current_user.id and not is_owner_or_cohost(event.id, "can_edit_event"):
        return render_error(403)

    invite_id = request.form.get("invite_id", type=int)
    invite = Invite.query.filter_by(id=invite_id, event_id=event.id).first_or_404()

    invite.table_id = None
    db.session.commit()

    return jsonify({"message": "Guest removed from table."}), 200

@events_bp.route("/<int:event_id>/save-the-date", methods=["POST"])
@login_required
@event_permission_required("can_edit_event")
def create_save_the_date(event_id):
    event = Event.query.get_or_404(event_id)
    
    # Check if a Save the Date record already exists for this event
    if event.save_the_date:
        return jsonify({"error": "A Save the Date banner has already been created for this event."}), 400

    if 'banner_image' not in request.files:
        return jsonify({"error": "No image file provided."}), 400
        
    file = request.files['banner_image']
    if file.filename == '':
        return jsonify({"error": "No file selected."}), 400

    if file:
        filename = secure_filename(f"std_{event_id}_{file.filename}")
        # Adjust storage path to target your system assets configuration
        upload_path = os.path.join(current_app.root_path, 'static', 'uploads', filename)
        file.save(upload_path)
        
        # Save relative asset path to database
        new_std = SaveTheDate(event_id=event.id, banner_image=f"uploads/{filename}")
        db.session.add(new_std)
        db.session.commit()
        
        return jsonify({"message": "Save the Date generated successfully!"}), 200

# 2. Public View Route for the Save the Date Card
@events_bp.route("/save-the-date/<int:event_id>")
def view_save_the_date(event_id):
    event = Event.query.get_or_404(event_id)
    save_the_date = SaveTheDate.query.filter_by(event_id=event_id).first_or_404()
    return render_template("save_the_date.html", event=event, save_the_date=save_the_date)