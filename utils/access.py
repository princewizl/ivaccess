from datetime import datetime, date
from flask_login import current_user
from models import EventCoHost, Event
from functools import wraps
from flask import abort


def parse_event_date(raw):
    if not raw:
        return None
    if isinstance(raw, date):
        return raw
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(str(raw), fmt).date()
        except ValueError:
            pass
    return None


def is_event_day_or_later(event: Event) -> bool:
    event_date = parse_event_date(event.date)
    if not event_date:
        return False
    return date.today() >= event_date


def is_owner_or_cohost(event_id, permission=None):
    event = Event.query.get_or_404(event_id)

    # Owner always allowed
    if event.user_id == current_user.id:
        return True

    # Cohost must match by email and be active
    cohost = EventCoHost.query.filter_by(
        event_id=event.id,
        email=current_user.email,
        is_active=True
    ).first()

    if not cohost:
        return False

    # If no specific permission is required, cohost can enter
    if permission is None:
        return True

    return bool(getattr(cohost, permission, False))


def event_permission_required(permission=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(event_id, *args, **kwargs):
            if not is_owner_or_cohost(event_id, permission):
                abort(403)
            return fn(event_id, *args, **kwargs)
        return wrapper
    return decorator