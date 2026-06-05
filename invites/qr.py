import uuid

def make_invite_code():
    return f"IV-{uuid.uuid4().hex[:10].upper()}"

def make_qr_token():
    return uuid.uuid4().hex