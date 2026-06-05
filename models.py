from datetime import datetime
from flask_login import UserMixin
from extensions import db, bcrypt


class SubscriptionPlan(db.Model):
    id                = db.Column(db.Integer, primary_key=True)
    code              = db.Column(db.String(30), unique=True, nullable=False)
    name              = db.Column(db.String(80), nullable=False)
    invite_limit      = db.Column(db.Integer, nullable=False, default=10)
    can_well_wishes   = db.Column(db.Boolean, default=False, nullable=False)
    can_gallery       = db.Column(db.Boolean, default=False, nullable=False)
    can_cohosts       = db.Column(db.Boolean, default=False, nullable=False)
    can_table_management = db.Column(db.Boolean, default=False, nullable=False)  # NEW
    price             = db.Column(db.Float, default=0.0, nullable=False)
    is_active         = db.Column(db.Boolean, default=True, nullable=False)
    created_at        = db.Column(db.DateTime, default=datetime.utcnow)


class UserSubscription(db.Model):
    id                    = db.Column(db.Integer, primary_key=True)
    user_id               = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, unique=True)
    plan_id               = db.Column(db.Integer, db.ForeignKey("subscription_plan.id"), nullable=False)
    invite_credits_total   = db.Column(db.Integer, nullable=False, default=10)
    invite_credits_used    = db.Column(db.Integer, nullable=False, default=0)
    extra_invites_purchased = db.Column(db.Integer, nullable=False, default=0)
    status                = db.Column(db.String(20), default="active", nullable=False)
    starts_at             = db.Column(db.DateTime, default=datetime.utcnow)
    ends_at               = db.Column(db.DateTime, nullable=True)
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)

    plan = db.relationship("SubscriptionPlan")

    def remaining_invites(self) -> int:
        return max((self.invite_credits_total or 0) - (self.invite_credits_used or 0), 0)

    def can_use_feature(self, feature: str) -> bool:
        if not self.plan:
            return False
        return bool(getattr(self.plan, feature, False))

class PlanChangeRequest(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    plan_id    = db.Column(db.Integer, db.ForeignKey("subscription_plan.id"), nullable=False)
    status     = db.Column(db.String(20), default="pending", nullable=False)  # pending/approved/declined
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
 
    user = db.relationship("User")
    plan = db.relationship("SubscriptionPlan")

class EventCoHost(db.Model):
    id                         = db.Column(db.Integer, primary_key=True)
    event_id                   = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False)
    user_id                    = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    email                      = db.Column(db.String(120), nullable=False)

    can_send_invites           = db.Column(db.Boolean, default=False, nullable=False)
    can_scan                   = db.Column(db.Boolean, default=False, nullable=False)
    can_view_guest_list        = db.Column(db.Boolean, default=False, nullable=False)
    can_download_event_report  = db.Column(db.Boolean, default=False, nullable=False)
    can_download_all_reports   = db.Column(db.Boolean, default=False, nullable=False)
    can_edit_event             = db.Column(db.Boolean, default=False, nullable=False)

    is_active                  = db.Column(db.Boolean, default=True, nullable=False)
    created_at                 = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id])

    __table_args__ = (
        db.UniqueConstraint("event_id", "email", name="uq_event_cohost_email"),
    )


class User(UserMixin, db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    full_name     = db.Column(db.String(120), nullable=False)
    username      = db.Column(db.String(80),  unique=True, nullable=True)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    phone         = db.Column(db.String(30))
    password_hash = db.Column(db.String(255), nullable=False)
    role          = db.Column(db.String(20),  default="client")
    is_active     = db.Column(db.Boolean,     default=True, nullable=False)
    last_active   = db.Column(db.DateTime,    nullable=True)
    created_at    = db.Column(db.DateTime,    default=datetime.utcnow)

    events        = db.relationship("Event", backref="owner", lazy=True)
    subscription  = db.relationship("UserSubscription", uselist=False, backref="user", cascade="all, delete-orphan")
    cohost_links  = db.relationship("EventCoHost", backref="account", lazy=True)

    def set_password(self, plaintext: str) -> None:
        if not plaintext or len(plaintext) < 10:
            raise ValueError("Password must be at least 10 characters long.")
        self.password_hash = bcrypt.generate_password_hash(plaintext).decode("utf-8")

    def check_password(self, plaintext: str) -> bool:
        if not self.password_hash:
            return False
        return bcrypt.check_password_hash(self.password_hash, plaintext)

    def touch(self) -> None:
        self.last_active = datetime.utcnow()
        db.session.commit()


class Event(db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name          = db.Column(db.String(120), nullable=False)
    date          = db.Column(db.String(20))
    time          = db.Column(db.String(20))
    venue         = db.Column(db.String(200))
    capacity      = db.Column(db.Integer)
    total_invites = db.Column(db.Integer, default=0)
    pricing_tier  = db.Column(db.Integer, default=0)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    banner_image  = db.Column(db.String(255))
    description   = db.Column(db.Text)       
    max_seats     = db.Column(db.Integer, default=1) 

    invites  = db.relationship("Invite",  backref="event", lazy=True)
    tables   = db.relationship("EventTable", backref="event", lazy=True, cascade="all, delete-orphan")

class EventTable(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    event_id   = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False, index=True)
    name       = db.Column(db.String(80), nullable=False)   # Table 1, Table A, VIP Table, etc.
    seats      = db.Column(db.Integer, nullable=False, default=8)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    invites    = db.relationship("Invite", backref="table", lazy=True)


class Invite(db.Model):
    id                  = db.Column(db.Integer, primary_key=True)
    event_id            = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False)
    table_id            = db.Column(db.Integer, db.ForeignKey("event_table.id"), nullable=True)  
    name                = db.Column(db.String(120), nullable=False)
    
    # 1. Change phone to nullable=True to allow email-only invites
    phone               = db.Column(db.String(30),  nullable=True)
    
    # 2. Add the new email field
    email               = db.Column(db.String(120), nullable=True)
    
    seats               = db.Column(db.Integer, default=1)
    status              = db.Column(db.String(20),  default="pending")
    code                = db.Column(db.String(80),  unique=True, nullable=False)
    whatsapp_message_id = db.Column(db.String(120))
    qr_token            = db.Column(db.String(120), unique=True)
    is_attended         = db.Column(db.Boolean, default=False, nullable=False)
    resend_count        = db.Column(db.Integer, default=0, nullable=False)
    created_at          = db.Column(db.DateTime, default=datetime.utcnow)

    whatsapp_sms_logs = db.relationship(
        "WhatsappSmsLog",
        backref="invite",
        lazy=True,
        order_by="WhatsappSmsLog.created_at.desc()",
    )

    # Update serializer to include email
    def to_dict(self) -> dict:
        return {
            "id":           self.id,
            "name":         self.name,
            "phone":        self.phone,
            "email":        self.email, # Added
            "seats":        self.seats,
            "status":       self.status,
            "code":         self.code,
            "is_attended":  self.is_attended,
            "resend_count": self.resend_count,
            "whatsapp_sms_logs": [
                {"id": log.id, "status": log.status}
                for log in self.whatsapp_sms_logs
            ],
        }

class WhatsappSmsLog(db.Model):
    """
    One row per WhatsApp message attempt.
    status values: sent | delivered | read | failed
    Meta webhook updates these via delivery receipts.
    Mobile app reads the list — any truthy status = "Delivered", empty = "Failed".
    """
    id         = db.Column(db.Integer, primary_key=True)
    invite_id  = db.Column(db.Integer, db.ForeignKey("invite.id"), nullable=False)
    message_id = db.Column(db.String(120), index=True)   # Meta's wamid
    status     = db.Column(db.String(30),  default="sent")
    # sent | delivered | read | failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    amount = db.Column(db.Float, nullable=False)

    payment_type = db.Column(
        db.String(20),
        nullable=False
    )  # subscription | invites

    status = db.Column(
        db.String(20),
        default="pending"
    )

    transaction_ref = db.Column(
        db.String(120),
        unique=True
    )

    payment_method = db.Column(db.String(50))

    flutterwave_transaction_id = db.Column(
        db.String(120)
    )

    paid_at = db.Column(db.DateTime)

    meta_json = db.Column(db.JSON)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref="payments"
    )


class EventLink(db.Model):
    """
    Each event has exactly one unique web-accessible link
    (used for public invitation verification / RSVP page).
    """
    id                            = db.Column(db.Integer, primary_key=True)
    event_id                      = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False)
    url_token                     = db.Column(db.String(64), unique=True, nullable=False)
    enable_web_rsvp               = db.Column(db.Boolean, default=True)
    enable_qr_on_accept           = db.Column(db.Boolean, default=True)
    enable_well_wishes            = db.Column(db.Boolean, default=False)
    enable_gallery                = db.Column(db.Boolean, default=False)
    require_whatsapp_verification = db.Column(db.Boolean, default=True)
    views                         = db.Column(db.Integer, default=0)
    created_at                    = db.Column(db.DateTime, default=datetime.utcnow)

    event = db.relationship("Event", backref=db.backref("link", uselist=False))


class InvitationAccessLog(db.Model):
    """
    Logs every guest access attempt (analytics and security).
    """
    id            = db.Column(db.Integer, primary_key=True)
    event_link_id = db.Column(db.Integer, db.ForeignKey("event_link.id"))
    phone         = db.Column(db.String(30))
    success       = db.Column(db.Boolean, default=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)


class WellWish(db.Model):
    """
    Optional congratulatory messages from guests after successful RSVP.
    """
    id          = db.Column(db.Integer, primary_key=True)
    event_id    = db.Column(db.Integer, db.ForeignKey("event.id"))
    invite_id   = db.Column(db.Integer, db.ForeignKey("invite.id"), nullable=True)
    message     = db.Column(db.Text)
    author_name = db.Column(db.String(120))
    approved    = db.Column(db.Boolean, default=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)


class EventGallery(db.Model):
    """
    Host-managed image/video gallery per event.
    """
    id         = db.Column(db.Integer, primary_key=True)
    event_id   = db.Column(db.Integer, db.ForeignKey("event.id"))
    media_url  = db.Column(db.String(255))
    type       = db.Column(db.String(10), default="image")  # "image" | "video"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class GlobalPricing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invite_price = db.Column(db.Integer, nullable=False, default=100)  # in Naira
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SaveTheDate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False, unique=True)
    banner_image = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Establishes a 1:1 link back from Event to SaveTheDate
    event = db.relationship("Event", backref=db.backref("save_the_date", uselist=False))