
from datetime import datetime
from flask import Blueprint, render_template, jsonify, request, flash, redirect, url_for,abort, current_app
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from routes.events import send_email
from sqlalchemy import or_
from utils.access import event_permission_required, is_owner_or_cohost
from models import db, Event, Invite, User, WellWish, SubscriptionPlan, UserSubscription,GlobalPricing, EventTable, EventCoHost

dashboard_bp = Blueprint("dashboard", __name__, template_folder="../templates")


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────
def _admin_required_json():
    if current_user.role != "admin":
        return jsonify({"error": "Forbidden"}), 403
    return None


def _relative_time(dt: datetime) -> str:
    if not dt:
        return ""
    delta = datetime.utcnow() - dt
    s = int(delta.total_seconds())
    if s < 60:    return "just now"
    if s < 3600:  return f"{s // 60}m ago"
    if s < 86400: return f"{s // 3600}h ago"
    return f"{delta.days}d ago"

def get_invite_price():
    row = GlobalPricing.query.get(1)
    if not row:
        row = GlobalPricing(id=1, invite_price=100)
        db.session.add(row)
        db.session.commit()
    return row.invite_price

def _build_stats(user_id: int) -> dict:
    def _count(extra=None):
        q = (
            db.session.query(func.count(Invite.id))
            .join(Event, Invite.event_id == Event.id)
            .filter(Event.user_id == user_id)
        )
        if extra is not None:
            q = q.filter(extra)
        return q.scalar() or 0

    total_events  = Event.query.filter_by(user_id=user_id).count()
    total_invites = _count()
    accepted      = _count(Invite.status == "accepted")
    pending       = _count(Invite.status == "pending")
    declined      = _count(Invite.status == "declined")
    confirmed     = _count(Invite.status == "confirmed")

    acceptance_rate = round(accepted  / total_invites * 100, 1) if total_invites else 0
    checkin_rate    = round(confirmed / total_invites * 100, 1) if total_invites else 0
    avg_seats = round(
        db.session.query(func.coalesce(func.avg(Invite.seats), 0))
        .join(Event, Invite.event_id == Event.id)
        .filter(Event.user_id == user_id)
        .scalar() or 0,
        1,
    )

    return dict(
        total_events    = total_events,
        invites_sent    = total_invites,
        accepted        = accepted,
        pending         = pending,
        declined        = declined,
        confirmed       = confirmed,
        checked_in      = confirmed,
        acceptance_rate = acceptance_rate,
        checkin_rate    = checkin_rate,
        avg_seats       = avg_seats,
    )


STATUS_META = {
    "accepted":  dict(verb="accepted invite for",  dot="green", dot_style=""),
    "confirmed": dict(verb="checked in at",         dot="",      dot_style="background:var(--iv-success)"),
    "declined":  dict(verb="declined invite for",   dot="",      dot_style="background:var(--iv-danger)"),
    "sent":      dict(verb="invite sent for",        dot="",      dot_style="background:var(--iv-warning)"),
    "pending":   dict(verb="invite pending for",     dot="",      dot_style="background:var(--iv-warning)"),
}

PILL_CLASS = {
    "pending":   "pill-pending",
    "sent":      "pill-sent",
    "accepted":  "pill-accepted",
    "declined":  "pill-declined",
    "confirmed": "pill-confirmed",
}

@dashboard_bp.context_processor
def inject_base_data():
    if not current_user.is_authenticated:
            return dict(
            badge_events=0,
            badge_invites=0,
            remaining_invites=0,
            events=[],
        )

    uid = current_user.id

    events = Event.query.filter_by(user_id=uid).order_by(Event.date.desc()).all()
    badge_events = len(events)

    badge_invites = (
        db.session.query(func.count(Invite.id))
        .join(Event, Invite.event_id == Event.id)
        .filter(Event.user_id == uid, Invite.status == "pending")
        .scalar() or 0
    )

    subscription = current_user.subscription
    remaining_invites = subscription.remaining_invites() if subscription else 0

    return dict(
        badge_events=badge_events,
        badge_invites=badge_invites,
        remaining_invites=remaining_invites,
    )


def inject_events():
    events = Event.query.all()

    return {
        "events": [
            {
                "id": ev.id,
                "name": ev.name,
                "date": ev.date.isoformat() if ev.date else None,
                "time": ev.time.isoformat() if ev.time else None,
                "venue": ev.venue,
            }
            for ev in events
        ]
    }

def _require_table_management():
    sub = getattr(current_user, "subscription", None)
    if not sub or not sub.can_use_feature("can_table_management"):
        abort(403)


def _get_owned_event(event_id: int) -> Event:
    # Admins can access any event
    if current_user.role == "admin":
        return Event.query.get_or_404(event_id)

    # Regular users can only access their own events
    event = Event.query.filter_by(
        id=event_id,
        user_id=current_user.id
    ).first_or_404()

    return event

# ──────────────────────────────────────────────────────────────────────
# Main dashboard page — ALL data injected server-side
# ──────────────────────────────────────────────────────────────────────

def serialize_event(o):
        return {
        'id': o.id,
        'name': o.name,
        'date': o.date,
        'time': o.time,
        'venue': o.venue,
        'capacity': o.capacity,
        'inv_total': o.inv_total,
        'inv_accepted': o.inv_accepted,
        'inv_confirmed': o.inv_confirmed,
        'inv_declined': o.inv_declined,
        'acceptance_pct': o.acceptance_pct
    }

@dashboard_bp.route("/")
@login_required
def index():
    from models import db, Event, Invite, User, UserSubscription
    subscription = current_user.subscription
    if subscription:
        remaining_invites = subscription.remaining_invites()
        can_well_wishes = subscription.can_use_feature("can_well_wishes")
        can_gallery = subscription.can_use_feature("can_gallery")
        can_cohosts = subscription.can_use_feature("can_cohosts")
    else:
        remaining_invites = 0
        can_well_wishes = False
        can_gallery = False
        can_cohosts = False
    uid   = current_user.id
    today = datetime.utcnow().date().isoformat()

    # Stats
    stats = _build_stats(uid)

    # Recent activity
    recent_invites = (
        Invite.query.join(Event)
        .filter(Event.user_id == uid)
        .order_by(Invite.created_at.desc())
        .limit(6).all()
    )
    activity = []
    for inv in recent_invites:
        meta = STATUS_META.get(inv.status, dict(verb="updated invite for", dot="", dot_style=""))
        activity.append(dict(
            name=inv.name, verb=meta["verb"],
            event=inv.event.name,
            time=_relative_time(inv.created_at),
            dot=meta["dot"], dot_style=meta["dot_style"],
        ))

    # Upcoming events
    upcoming = (
        Event.query
        .filter(Event.user_id == uid, Event.date >= today)
        .order_by(Event.date.asc()).limit(5).all()
    )

    # Events list with per-event invite counts attached
    events = (
        Event.query.filter_by(user_id=uid)
        .order_by(Event.date.desc()).all()
    )
    for ev in events:
        rows = (
            db.session.query(Invite.status, func.count(Invite.id))
            .filter(Invite.event_id == ev.id)
            .group_by(Invite.status).all()
        )
        cm = {s: c for s, c in rows}
        ev.inv_total     = sum(cm.values())
        ev.inv_accepted  = cm.get("accepted",  0)
        ev.inv_confirmed = cm.get("confirmed", 0)
        ev.inv_declined  = cm.get("declined",  0)
        ev.acceptance_pct = (
            round(ev.inv_accepted / ev.inv_total * 100) if ev.inv_total else 0
        )

    # Invites list — all, with status string for data-status filtering
    invites = (
        Invite.query.join(Event)
        .filter(Event.user_id == uid)
        .order_by(Invite.created_at.desc()).all()
    )
    # Attach pill class to each invite for template convenience
    for inv in invites:
        inv.pill_class = PILL_CLASS.get(inv.status, "pill-pending")

    # Guests — distinct phone numbers, last-seen invite status
    # Group by phone to get unique guests
    guests = (
        db.session.query(
            Invite.name,
            Invite.phone,
            func.count(Invite.id).label("invite_count"),
            func.max(Invite.created_at).label("last_active"),
            func.max(Invite.status).label("status"),
        )
        .join(Event, Invite.event_id == Event.id)
        .filter(Event.user_id == uid)
        .group_by(Invite.phone, Invite.name)
        .order_by(func.max(Invite.created_at).desc())
        .all()
    )

    # Users (admin only)
    users = []
    if current_user.role == "admin":
        users = User.query.order_by(User.created_at.desc()).all()

    # Reports
    report_events = [dict(
        id=ev.id,
        name=ev.name,
        invited=ev.inv_total,
        accepted=ev.inv_accepted,
        declined=ev.inv_declined,
        confirmed=ev.inv_confirmed,
        rate=ev.acceptance_pct,
    ) for ev in events]

    # Sidebar badge counts
    badge_events  = len(events)
    badge_invites = stats["pending"]
    def serialize_event(o):
        return {
        'id': o.id,
        'name': o.name,
        'date': o.date,
        'time': o.time,
        'venue': o.venue,
        'capacity': o.capacity,
        'inv_total': o.inv_total,
        'inv_accepted': o.inv_accepted,
        'inv_confirmed': o.inv_confirmed,
        'inv_declined': o.inv_declined,
        'acceptance_pct': o.acceptance_pct
    }
    events_data = [serialize_event(e) for e in events]

    return render_template(
        "dashboard.html",
        stats=stats,
        activity=activity,
        upcoming=upcoming,
        events=events_data,
        invites=invites,
        guests=guests,
        users=users,
        report_events=report_events,
        pill_class=PILL_CLASS,
        badge_events=badge_events,
        badge_invites=badge_invites,
        subscription=subscription,
        remaining_invites=remaining_invites,
        can_well_wishes=can_well_wishes,
        can_gallery=can_gallery,
        can_cohosts=can_cohosts,
    )

@dashboard_bp.route("/events")
@login_required
def events_page():
    uid = current_user.id
    events = []
    if current_user.role == 'admin':
        # Added .options(joinedload(Event.owner)) to eager-load creator data
        events = (
            Event.query.options(joinedload(Event.owner))
            .order_by(Event.date.desc())
            .all()
        )
    else:
        cohost_event_ids = [ch.event_id for ch in EventCoHost.query.filter_by(
            user_id=current_user.id, is_active=True
            ).all()
            ]
        events = (
            Event.query.filter(
                or_(Event.user_id == uid, Event.id.in_(cohost_event_ids))
                ).order_by(Event.date.desc()).all()
                )
        
    # Process invite metrics for the view layout
    for ev in events:
        rows = (
            db.session.query(Invite.status, func.count(Invite.id))
            .filter(Invite.event_id == ev.id)
            .group_by(Invite.status)
            .all()
        )
        cm = {s: c for s, c in rows}
        ev.inv_total     = sum(cm.values())
        ev.inv_accepted  = cm.get("accepted",  0)
        ev.inv_confirmed = cm.get("confirmed", 0)
        ev.inv_declined  = cm.get("declined",  0)
        ev.acceptance_pct = (
            round(ev.inv_accepted / ev.inv_total * 100) if ev.inv_total else 0
        )
        
    return render_template("events.html", events=events)

@dashboard_bp.route("/invites")
@login_required
def invites_page():
    uid = current_user.id
    event_id = request.args.get("event_id", type=int)

    if event_id:
        if not is_owner_or_cohost(event_id, "can_view_guest_list"):
            abort(403)

    if current_user.role == "admin":
        events = Event.query.order_by(Event.date.desc()).all()
        q = Invite.query.join(Event).order_by(Invite.created_at.desc())
    else:
        cohost_event_ids = [
            ch.event_id for ch in EventCoHost.query.filter_by(
                email=current_user.email, is_active=True
            ).all()
        ]
        event_filter = or_(Event.user_id == uid, Event.id.in_(cohost_event_ids))
        events = Event.query.filter(event_filter).order_by(Event.date.desc()).all()
        q = (
            Invite.query.join(Event)
            .filter(event_filter)
            .order_by(Invite.created_at.desc())
        )

    if event_id:
        q = q.filter(Invite.event_id == event_id)

    invites = q.all()

    for inv in invites:
        inv.pill_class = PILL_CLASS.get(inv.status, "pill-pending")

    events_data = [
        {"id": ev.id, "name": ev.name, "date": ev.date, "time": ev.time, "venue": ev.venue}
        for ev in events
    ]

    active_event = None
    if event_id:
        active_event = next((e for e in events if e.id == event_id), None)

    return render_template(
        "invites.html",
        invites=invites,
        events=events_data,
        active_event=active_event,
        active_event_id=event_id,
    )

@dashboard_bp.route("/scanner")
@login_required
def scanner_page():
    return render_template("scanner.html")

@dashboard_bp.route("/guests")
@login_required
def guests_page():
    uid = current_user.id
    cohost_event_ids = [
        ch.event_id for ch in EventCoHost.query.filter_by(
        email=current_user.email, is_active=True
    ).all()]
    event_filter = or_(Event.user_id == uid, Event.id.in_(cohost_event_ids))
    guests = (
        db.session.query(
            Invite.name,
            Invite.phone,
            func.count(Invite.id).label("invite_count"),
            func.max(Invite.created_at).label("last_active"),
            func.max(Invite.status).label("status"),
        )
        .join(Event, Invite.event_id == Event.id)
        .filter(event_filter)
        .group_by(Invite.phone, Invite.name)
        .order_by(func.max(Invite.created_at).desc())
        .all()
    )
    invites = (
        Invite.query.join(Event)
        .filter(event_filter)
        .order_by(Invite.created_at.desc()).all()
    )
    # Attach pill class to each invite for template convenience
    for inv in invites:
        inv.pill_class = PILL_CLASS.get(inv.status, "pill-pending")
    return render_template("guests.html", guests=guests, invites=invites, pill_class=PILL_CLASS)

@dashboard_bp.route("/reports")
@login_required
def reports_page():
    uid   = current_user.id
    stats = _build_stats(uid)
    events = []
    if current_user.role != 'admin':
        cohost_event_ids = [
            ch.event_id for ch in EventCoHost.query.filter_by(
                email=current_user.email, is_active=True
            ).all()
        ]
        events = (
            Event.query.filter(
                or_(Event.user_id == uid, Event.id.in_(cohost_event_ids))
            ).order_by(Event.date.desc()).all()
        )
    for ev in events:
            rows = (
                db.session.query(Invite.status, func.count(Invite.id))
                .filter(Invite.event_id == ev.id)
                .group_by(Invite.status).all()
                )
            cm = {s: c for s, c in rows}
            ev.inv_total     = sum(cm.values())
            ev.inv_accepted  = cm.get("accepted",  0)
            ev.inv_confirmed = cm.get("confirmed", 0)
            ev.inv_declined  = cm.get("declined",  0)
            ev.acceptance_pct = (
                round(ev.inv_accepted / ev.inv_total * 100) if ev.inv_total else 0
                )
    if current_user.role == 'admin':
        events = (
            Event.query.order_by(Event.date.desc()).all())
        for ev in events:
            rows = (
                db.session.query(Invite.status, func.count(Invite.id))
                .filter(Invite.event_id == ev.id)
                .group_by(Invite.status).all()
                )
            cm = {s: c for s, c in rows}
            ev.inv_total     = sum(cm.values())
            ev.inv_accepted  = cm.get("accepted",  0)
            ev.inv_confirmed = cm.get("confirmed", 0)
            ev.inv_declined  = cm.get("declined",  0)
            ev.acceptance_pct = (
                round(ev.inv_accepted / ev.inv_total * 100) if ev.inv_total else 0)
    report_events = [dict(
        id=ev.id,
        name=ev.name,
        invited=ev.inv_total,
        accepted=ev.inv_accepted,
        declined=ev.inv_declined,
        confirmed=ev.inv_confirmed,
        rate=ev.acceptance_pct,
    ) for ev in events]

    return render_template("reports.html", report_events=report_events, stats=stats)

@dashboard_bp.route("/packages")
@login_required
def packages_page():
    from models import SubscriptionPlan
    plans = SubscriptionPlan.query.filter_by(is_active=True).order_by(SubscriptionPlan.price.asc()).all()
    subscription = current_user.subscription
    return render_template("packages.html", subscription=subscription, plans=plans)
 
 
@dashboard_bp.route("/plans")
@login_required
def plans_page():
    """Admin-only: manage subscription plans and view plan-change requests."""
    if current_user.role != "admin":
        from flask import abort
        abort(403)
    from models import SubscriptionPlan, PlanChangeRequest
    plans = SubscriptionPlan.query.order_by(SubscriptionPlan.price.asc()).all()
 
    # Attach subscriber count to each plan
    for plan in plans:
        from models import UserSubscription
        plan.subscribers = UserSubscription.query.filter_by(plan_id=plan.id).count()
 
    # Pending plan-change requests (if you implement PlanChangeRequest model)
    plan_requests = []
    invite_price = get_invite_price()
    try:
        plan_requests = (
            PlanChangeRequest.query
            .filter_by(status="pending")
            .order_by(PlanChangeRequest.created_at.desc())
            .all()
        )
    except Exception:
        pass  # model may not exist yet
 
    return render_template("plans.html", plans=plans, plan_requests=plan_requests,invite_price=invite_price)
 
 
@dashboard_bp.route("/users")
@login_required
def users_page():
    from models import SubscriptionPlan
    users = []
    subscription_plans = []
    if current_user.role == "admin":
        users = User.query.order_by(User.created_at.desc()).all()
        subscription_plans = SubscriptionPlan.query.filter_by(is_active=True).order_by(SubscriptionPlan.price).all()
    return render_template("users.html", users=users, subscription_plans=subscription_plans)

# ──────────────────────────────────────────────────────────────────────
# AJAX — write / action endpoints only (no data reads)
# ──────────────────────────────────────────────────────────────────────

@dashboard_bp.route("/users/add", methods=["POST"])
@login_required
def add_user():
    err = _admin_required_json()
    if err:
        return err

    data      = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    username  = (data.get("username")  or "").strip()
    email     = (data.get("email")     or "").strip().lower()
    password  = data.get("password",  "")
    role      = data.get("role",      "client")
    phone = (data.get("full_name") or "").strip()

    if not all([full_name, username, email, password]):
        return jsonify({"error": "All fields are required."}), 400
    if role not in ("admin", "client"):
        return jsonify({"error": "Invalid role."}), 400
        return jsonify({"error": "Email or username already in use."}), 409

    try:
        # 1. Create the User
        user = User(full_name=full_name, username=username, email=email, role=role, phone=phone)
        user.set_password(password)
        db.session.add(user)
        db.session.flush() # This gives 'user' an ID without committing the transaction yet

        # 2. Find the appropriate Plan
        plan_name = "Luxury Plus" if role == "admin" else "Entry"
        plan = SubscriptionPlan.query.filter_by(name=plan_name).first()

        # 3. Create the Subscription if plan exists
        if plan:
            sub = UserSubscription(
                user_id=user.id,
                plan_id=plan.id,
                invite_credits_total=plan.invite_limit,
                status="active"
            )
            db.session.add(sub)
        
        db.session.commit()
        
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": f"Failed to create user: {str(exc)}"}), 500

    return jsonify({"message": f"User '{username}' created with {plan_name} plan.", "reload": True}), 201

@dashboard_bp.route("/events/<int:event_id>/wishes")
@login_required
def view_well_wishes(event_id):
    # Ensure the event belongs to the current user
    event = Event.query.filter_by(id=event_id, user_id=current_user.id).first_or_404()
    
    # Fetch wishes
    wishes = WellWish.query.filter_by(event_id=event_id, approved=True)\
                           .order_by(WellWish.created_at.desc()).all()
    
    return render_template("well_wishes.html", event=event, wishes=wishes)

@dashboard_bp.route("/events/<int:event_id>/tables")
@login_required
def tables_page(event_id):
    _require_table_management()

    event = _get_owned_event(event_id)
    tables = EventTable.query.filter_by(event_id=event.id).order_by(EventTable.created_at.asc()).all()

    for table in tables:
        used_seats = db.session.query(
            func.coalesce(func.sum(Invite.seats), 0)
        ).filter(Invite.table_id == table.id).scalar() or 0

        table.used_seats = used_seats
        table.remaining_seats = max((table.seats or 0) - used_seats, 0)
        table.guest_count = Invite.query.filter_by(table_id=table.id).count()

    return render_template("tables.html", event=event, tables=tables)

@dashboard_bp.route("/tables/create", methods=["POST"])
@login_required
def create_table():
    _require_table_management()

    event_id = request.form.get("event_id", type=int)
    name = (request.form.get("name") or "").strip()
    seats = request.form.get("seats", type=int)

    if not event_id:
        return jsonify({"error": "Event is required."}), 400
    if not name:
        return jsonify({"error": "Table name is required."}), 400
    if not seats or seats < 1:
        return jsonify({"error": "Seats must be at least 1."}), 400

    event = _get_owned_event(event_id)

    existing = EventTable.query.filter_by(event_id=event.id, name=name).first()
    if existing:
        return jsonify({"error": "A table with that name already exists for this event."}), 400

    table = EventTable(
        event_id=event.id,
        name=name,
        seats=seats
    )
    db.session.add(table)
    db.session.commit()

    return jsonify({
        "message": "Table created successfully.",
        "table": {
            "id": table.id,
            "name": table.name,
            "seats": table.seats
        }
    }), 201


@dashboard_bp.route("/tables/<int:table_id>/edit", methods=["POST"])
@login_required
def edit_table(table_id):
    _require_table_management()

    table = EventTable.query.get_or_404(table_id)

    # Make sure the table belongs to one of the current user's events
    if current_user.role != "admin" and table.event.user_id != current_user.id:
        abort(403)

    name = (request.form.get("name") or "").strip()
    seats = request.form.get("seats", type=int)

    if not name:
        return jsonify({"error": "Table name is required."}), 400
    if not seats or seats < 1:
        return jsonify({"error": "Seats must be at least 1."}), 400

    duplicate = EventTable.query.filter(
        EventTable.event_id == table.event_id,
        EventTable.name == name,
        EventTable.id != table.id
    ).first()
    if duplicate:
        return jsonify({"error": "Another table with that name already exists."}), 400

    table.name = name
    table.seats = seats
    db.session.commit()

    return jsonify({
        "message": "Table updated successfully.",
        "table": {
            "id": table.id,
            "name": table.name,
            "seats": table.seats
        }
    })


@dashboard_bp.route("/tables/<int:table_id>/delete", methods=["POST"])
@login_required
def delete_table(table_id):

    _require_table_management()

    table = EventTable.query.get_or_404(table_id)

    if current_user.role != "admin" and table.event.user_id != current_user.id:
        abort(403)

    # unassign guests first
    for invite in table.invites:
        invite.table_id = None

    event_id = table.event_id

    db.session.delete(table)
    db.session.commit()

    flash("Table deleted successfully.", "success")

    return redirect(
        url_for("dashboard.tables_page", event_id=event_id)
    )

from sqlalchemy import func

@dashboard_bp.route("/tables/assignment-data/<int:event_id>")
@login_required
def table_assignment_data(event_id):
    _require_table_management()
    event = _get_owned_event(event_id)

    tables = EventTable.query.filter_by(event_id=event.id).order_by(EventTable.created_at.asc()).all()
    invites = Invite.query.filter_by(event_id=event.id).order_by(Invite.created_at.desc()).all()

    table_data = []
    for table in tables:
        used_seats = db.session.query(
            func.coalesce(func.sum(Invite.seats), 0)
        ).filter(Invite.table_id == table.id).scalar() or 0

        table_data.append({
            "id": table.id,
            "name": table.name,
            "seats": table.seats or 0,
            "used_seats": used_seats,
            "remaining_seats": max((table.seats or 0) - used_seats, 0),
        })

    invite_data = []
    for invite in invites:
        invite_data.append({
            "id": invite.id,
            "name": invite.name,
            "phone": invite.phone,
            "seats": invite.seats or 1,
            "table_id": invite.table_id,
            "table_name": invite.table.name if invite.table else None,
            "status": invite.status,
        })

    return jsonify({
        "event": {"id": event.id, "name": event.name},
        "tables": table_data,
        "invites": invite_data
    })

@dashboard_bp.route("/tables/assign", methods=["POST"])
@login_required
def assign_guest_to_table():
    _require_table_management()

    event_id = request.form.get("event_id", type=int)
    invite_id = request.form.get("invite_id", type=int)
    table_id  = request.form.get("table_id", type=int)

    if not event_id or not invite_id or not table_id:
        return jsonify({"error": "Event, invite and table are required."}), 400

    event = _get_owned_event(event_id)

    invite = Invite.query.filter_by(id=invite_id, event_id=event.id).first_or_404()
    table  = EventTable.query.filter_by(id=table_id, event_id=event.id).first_or_404()

    invite_seats = invite.seats or 1

    used_seats = db.session.query(
        func.coalesce(func.sum(Invite.seats), 0)
    ).filter(
        Invite.table_id == table.id
    ).scalar() or 0

    # if moving within the same table, no need to re-check capacity
    if invite.table_id != table.id and invite_seats > max((table.seats or 0) - used_seats, 0):
        return jsonify({"error": "Not enough seats left on this table."}), 400

    invite.table_id = table.id
    db.session.commit()

    return jsonify({"message": f"{invite.name} assigned to {table.name}."}), 200

@dashboard_bp.route("/tables/unassign", methods=["POST"])
@login_required
def unassign_guest_from_table():
    _require_table_management()

    event_id = request.form.get("event_id", type=int)
    invite_id = request.form.get("invite_id", type=int)

    if not event_id or not invite_id:
        return jsonify({"error": "Event and invite are required."}), 400

    event = _get_owned_event(event_id)
    invite = Invite.query.filter_by(id=invite_id, event_id=event.id).first_or_404()

    invite.table_id = None
    db.session.commit()

    return jsonify({"message": "Guest removed from table."}), 200

@dashboard_bp.route("/api/settings/invite-price", methods=["POST"])
@login_required
def update_invite_price():
    if current_user.role != "admin":
        return jsonify({"error": "Unauthorized"}), 403
    price = request.form.get("price")

    try:
        price = int(price)
        if price < 0:
            raise ValueError()
    except Exception:
        return jsonify({"error": "Invalid price"}), 400

    row = GlobalPricing.query.get(1)
    if not row:
        row = GlobalPricing(id=1, invite_price=price)
        db.session.add(row)
    else:
        row.invite_price = price

    db.session.commit()
    flash('Invite price updated successfully!', 'success')
    return redirect(plans_page)

def _profile_remaining(user):
    sub = user.subscription
    return sub.remaining_invites() if sub else 0
 
 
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
            from routes.events import get_reset_serializer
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