from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from models import db, User, UserSubscription, SubscriptionPlan
 
api_bp = Blueprint("api", __name__, url_prefix="/api")
 
 
# ── Edit a user (admin only) ──────────────────────────────
@api_bp.route("/users/<int:user_id>/edit", methods=["POST"])
@login_required
def edit_user(user_id):
    """Admin-only: update account details, password, and subscription/invite credits."""
    if current_user.role != "admin":
        return jsonify(ok=False, error="Forbidden"), 403
 
    user = User.query.get_or_404(user_id)
    data = request.get_json(force=True)
 
    # ── Account fields ────────────────────────────────────────────
    if data.get("full_name"):
        user.full_name = data["full_name"]
 
    if data.get("username"):
        clash = User.query.filter(
            User.username == data["username"],
            User.id != user_id
        ).first()
        if clash:
            return jsonify(ok=False, error="Username is already taken"), 409
        user.username = data["username"]
 
    if data.get("email"):
        clash = User.query.filter(
            User.email == data["email"],
            User.id != user_id
        ).first()
        if clash:
            return jsonify(ok=False, error="Email is already in use"), 409
        user.email = data["email"]
 
    # Phone may be intentionally cleared
    if "phone" in data:
        user.phone = data["phone"].strip() or None
 
    if data.get("role") in ("client", "admin"):
        user.role = data["role"]
 
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
 
    # Password — only update when a non-empty value is supplied
    if data.get("password"):
        try:
            user.set_password(data["password"])
        except ValueError as exc:
            return jsonify(ok=False, error=str(exc)), 400
 
    # ── Subscription / invite credits ─────────────────────────────
    plan_id       = data.get("plan_id")
    credits_total = data.get("credits_total")
    credits_used  = data.get("credits_used")
    extra_invites = data.get("extra_invites")
    sub_status    = data.get("sub_status")
 
    # Only touch the subscription row when at least one credit/plan field is present
    if any(v not in (None, "") for v in [plan_id, credits_total, credits_used, extra_invites, sub_status]):
        sub = user.subscription
        if sub is None:
            sub = UserSubscription(user_id=user.id)
            db.session.add(sub)
 
        if plan_id not in (None, ""):
            plan = SubscriptionPlan.query.get(int(plan_id))
            if not plan:
                return jsonify(ok=False, error="Subscription plan not found"), 404
            # Changing plan resets credits to the plan's default
            if sub.plan_id != plan.id:
                sub.plan_id             = plan.id
                sub.invite_credits_total = plan.invite_limit
                sub.invite_credits_used  = 0
 
        # Manual overrides (applied after plan assignment so they take precedence)
        if credits_total not in (None, ""):
            sub.invite_credits_total = max(0, int(credits_total))
        if credits_used not in (None, ""):
            sub.invite_credits_used  = max(0, int(credits_used))
        if extra_invites not in (None, ""):
            sub.extra_invites_purchased = max(0, int(extra_invites))
        if sub_status in ("active", "expired", "suspended"):
            sub.status = sub_status
 
    db.session.commit()
    return jsonify(ok=True)
 
 
# ── Create a plan (admin only) ───────────────────────────
@api_bp.route("/plans/create", methods=["POST"])
@login_required
def create_plan():
    if current_user.role != "admin":
        return jsonify(ok=False, error="Forbidden"), 403
 
    data = request.get_json(force=True)
    if not data.get("name") or not data.get("code"):
        return jsonify(ok=False, error="Name and code are required"), 400
 
    if SubscriptionPlan.query.filter_by(code=data["code"]).first():
        return jsonify(ok=False, error="Plan code already exists"), 409
 
    plan = SubscriptionPlan(
        code                 = data["code"],
        name                 = data["name"],
        price                = float(data.get("price", 0)),
        invite_limit         = int(data.get("invite_limit", 10)),
        can_well_wishes      = bool(data.get("can_well_wishes", False)),
        can_gallery          = bool(data.get("can_gallery", False)),
        can_cohosts          = bool(data.get("can_cohosts", False)),
        can_table_management = bool(data.get("can_table_management", False)), # Added Table Management
        is_active            = bool(data.get("is_active", True)),
    )
    db.session.add(plan)
    db.session.commit()
    return jsonify(ok=True, id=plan.id)
 
 
# ── Edit a plan (admin only) ─────────────────────────────
@api_bp.route("/plans/<int:plan_id>/edit", methods=["POST"])
@login_required
def edit_plan(plan_id):
    if current_user.role != "admin":
        return jsonify(ok=False, error="Forbidden"), 403
 
    plan = SubscriptionPlan.query.get_or_404(plan_id)
    data = request.get_json(force=True)
 
    if "name" in data and data["name"]:
        plan.name = data["name"]
    if "code" in data and data["code"]:
        # Check uniqueness
        existing = SubscriptionPlan.query.filter(
            SubscriptionPlan.code == data["code"],
            SubscriptionPlan.id != plan_id
        ).first()
        if existing:
            return jsonify(ok=False, error="Code already in use"), 409
        plan.code = data["code"]
    if "price" in data:
        plan.price = float(data["price"])
    if "invite_limit" in data:
        plan.invite_limit = int(data["invite_limit"])
    if "can_well_wishes" in data:
        plan.can_well_wishes = bool(data["can_well_wishes"])
    if "can_gallery" in data:
        plan.can_gallery = bool(data["can_gallery"])
    if "can_cohosts" in data:
        plan.can_cohosts = bool(data["can_cohosts"])
    if "can_table_management" in data: # Added Table Management check
        plan.can_table_management = bool(data["can_table_management"])
    if "is_active" in data:
        plan.is_active = bool(data["is_active"])
 
    db.session.commit()
    return jsonify(ok=True)
 
 
# ── User requests a plan change ──────────────────────────
@api_bp.route("/subscription/request-plan", methods=["POST"])
@login_required
def request_plan_change():
    data = request.get_json(force=True)
    plan_id = data.get("plan_id")
    if not plan_id:
        return jsonify(ok=False, error="plan_id required"), 400
 
    plan = SubscriptionPlan.query.get(int(plan_id))
    if not plan or not plan.is_active:
        return jsonify(ok=False, error="Plan not found"), 404
 
    # Optional: store as a PlanChangeRequest record (see model below)
    # For a simple setup, just notify admin via flash / email
    # Here we just return ok=True so the frontend can show a message
    try:
        from models import PlanChangeRequest
        # Remove any existing pending request from this user
        PlanChangeRequest.query.filter_by(
            user_id=current_user.id, status="pending"
        ).delete()
        req = PlanChangeRequest(
            user_id=current_user.id,
            plan_id=plan.id,
            status="pending",
        )
        db.session.add(req)
        db.session.commit()
    except Exception:
        pass  # model may not exist; still return ok
 
    return jsonify(ok=True)
 
 
# ── Approve / decline plan change request ───────────────
@api_bp.route("/plan-requests/<int:req_id>/approve", methods=["POST"])
@login_required
def approve_plan_request(req_id):
    if current_user.role != "admin":
        return jsonify(ok=False, error="Forbidden"), 403
    from models import PlanChangeRequest
    req = PlanChangeRequest.query.get_or_404(req_id)
    plan = SubscriptionPlan.query.get_or_404(req.plan_id)
    sub = req.user.subscription
    if sub is None:
        sub = UserSubscription(user_id=req.user_id)
        db.session.add(sub)
    sub.plan_id = plan.id
    sub.invite_credits_total = plan.invite_limit
    sub.invite_credits_used  = 0
    sub.status = "active"
    req.status = "approved"
    db.session.commit()
    return jsonify(ok=True)
 
 
@api_bp.route("/plan-requests/<int:req_id>/decline", methods=["POST"])
@login_required
def decline_plan_request(req_id):
    if current_user.role != "admin":
        return jsonify(ok=False, error="Forbidden"), 403
    from models import PlanChangeRequest
    req = PlanChangeRequest.query.get_or_404(req_id)
    req.status = "declined"
    db.session.commit()
    return jsonify(ok=True)