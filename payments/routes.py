from flask import Blueprint, jsonify, request, redirect, flash, url_for
from flask_login import login_required, current_user
from datetime import datetime

from extensions import db
from models import Payment
from payments.flutterwave_service import FlutterwaveService

payments_bp = Blueprint("payments", __name__)

VALID_PAYMENT_TYPES = {"subscription", "invites"}


@payments_bp.route("/payments/init", methods=["POST"])
@login_required
def initialize_payment():

    data = request.get_json(silent=True) or {}

    amount       = float(data.get("amount", 0))
    payment_type = data.get("payment_type", "")
    title        = data.get("title", "IVACCESS Payment")
    description  = data.get("description", "Payment")
    event_id     = data.get("event_id")
    metadata     = data.get("metadata") or {}

    if amount <= 0:
        return jsonify({"error": "Invalid amount"}), 400

    if payment_type not in VALID_PAYMENT_TYPES:
        return jsonify({"error": f"payment_type must be one of {VALID_PAYMENT_TYPES}"}), 400

    # Extra validation per type
    if payment_type == "invites":
        quantity = int(metadata.get("invite_quantity", 0))
        if quantity <= 0:
            return jsonify({"error": "invite_quantity must be a positive integer"}), 400

    if payment_type == "subscription":
        if not metadata.get("plan_id"):
            return jsonify({"error": "plan_id is required for subscription payments"}), 400

    try:
        result = FlutterwaveService.initialize_payment(
            user=current_user,
            amount=amount,
            payment_type=payment_type,   # ✅ passed through — no duplicate record
            title=title,
            description=description,
            event_id=event_id,
            metadata=metadata
        )

        return jsonify({
            "ok": True,
            "payment_link": result["payment_link"],
            "tx_ref": result["tx_ref"]
        })

    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@payments_bp.route("/payments/flutterwave/callback")
def flutterwave_callback():

    transaction_id = request.args.get("transaction_id")
    tx_ref         = request.args.get("tx_ref")
    # status param from Flutterwave is informational only — always verify server-side
    flw_status     = request.args.get("status")

    if not transaction_id or not tx_ref:
        flash("Invalid payment response.", "danger")
        return redirect(url_for("dashboard.index"))

    payment = Payment.query.filter_by(transaction_ref=tx_ref).first()

    if not payment:
        flash("Payment record not found.", "danger")
        return redirect(url_for("dashboard.index"))

    # Idempotency guard — don't reprocess or re-verify
    if payment.status == "successful":
        flash("Payment already processed.", "info")
        return redirect(url_for("dashboard.index"))

    try:
        verify      = FlutterwaveService.verify_payment(transaction_id)
        flw_data    = verify.get("data", {})
        flw_amount  = float(flw_data.get("amount", 0))
        flw_currency = flw_data.get("currency", "")

        is_successful = (
            flw_data.get("status") == "successful"
            and flw_data.get("tx_ref") == tx_ref                  # ref matches
            and abs(flw_amount - payment.amount) < 0.01           # amount matches
            and flw_currency == "NGN"                             # currency matches
        )

        if is_successful:

            payment.status                    = "successful"
            payment.payment_method            = flw_data.get("payment_type")
            payment.flutterwave_transaction_id = transaction_id
            payment.paid_at                   = datetime.utcnow()

            _fulfill_payment(payment)   # ✅ fulfillment in its own function

            db.session.commit()
            flash("Payment successful!", "success")

        else:
            payment.status = "failed"
            db.session.commit()
            flash("Payment could not be verified.", "danger")

    except Exception as exc:
        payment.status = "failed"
        db.session.commit()
        flash(f"Payment error: {exc}", "danger")

    return redirect(url_for("dashboard.index"))


# ---------------------------------------------------------------------------
# Internal fulfillment — kept separate so it's easy to extend
# ---------------------------------------------------------------------------

def _fulfill_payment(payment: Payment):
    """
    Grants the user whatever they paid for.
    Called only after successful Flutterwave verification.
    payment.meta_json is already committed to the DB at this point.
    """

    if payment.payment_type == "invites":
        _fulfill_invite_purchase(payment)

    elif payment.payment_type == "subscription":
        _fulfill_subscription(payment)

    else:
        raise Exception(f"Unknown payment_type: {payment.payment_type}")


def _fulfill_invite_purchase(payment: Payment):

    quantity = int((payment.meta_json or {}).get("invite_quantity", 0))

    if quantity <= 0:
        raise Exception("invite_quantity missing or zero in payment metadata.")

    sub = payment.user.subscription

    if not sub:
        raise Exception(
            f"User {payment.user_id} has no subscription — cannot credit invites."
        )

    sub.invite_credits_total    += quantity
    sub.extra_invites_purchased += quantity


def _fulfill_subscription(payment: Payment):

    plan_id = (payment.meta_json or {}).get("plan_id")

    if not plan_id:
        raise Exception("plan_id missing from subscription payment metadata.")

    # TODO: look up the plan and upgrade the user's subscription
    # plan = Plan.query.get(plan_id)
    # sub  = payment.user.subscription or Subscription(user_id=payment.user_id)
    # sub.plan_id    = plan.id
    # sub.expires_at = datetime.utcnow() + timedelta(days=plan.duration_days)
    # db.session.add(sub)
    raise NotImplementedError("Subscription fulfillment not yet implemented.")