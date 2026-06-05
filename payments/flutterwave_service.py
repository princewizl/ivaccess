import uuid
import requests
from flask import current_app
from datetime import datetime

from extensions import db
from models import Payment


class FlutterwaveService:

    BASE_URL = "https://api.flutterwave.com/v3"

    @staticmethod
    def initialize_payment(
        *,
        user,
        amount,
        payment_type,
        title="IVACCESS Payment",
        description="Payment",
        event_id=None,
        metadata=None
    ):
        """
        Creates a Payment record and returns a Flutterwave checkout link.
        payment_type: 'subscription' | 'invites'
        """

        tx_ref = f"IVA-{uuid.uuid4().hex[:12].upper()}"
        meta = metadata or {}

        # Single payment record — owns payment_type and meta_json from the start
        payment = Payment(
            user_id=user.id,
            amount=amount,
            payment_type=payment_type,
            status="pending",
            transaction_ref=tx_ref,
            meta_json=meta,
            created_at=datetime.utcnow()
        )

        db.session.add(payment)
        db.session.commit()

        payload = {
            "tx_ref": tx_ref,
            "amount": amount,
            "currency": "NGN",
            "redirect_url": current_app.config["FLW_REDIRECT_URL"],
            "customer": {
                "email": user.email,
                "name": user.full_name,
                "phonenumber": user.phone or ""
            },
            "customizations": {
                "title": title,
                "description": description
            },
            "meta": meta
        }

        headers = {
            "Authorization": f"Bearer {current_app.config['FLW_SECRET_KEY']}",
            "Content-Type": "application/json"
        }

        try:
            response = requests.post(
                f"{FlutterwaveService.BASE_URL}/payments",
                json=payload,
                headers=headers,
                timeout=60
            )
            data = response.json()
        except requests.exceptions.RequestException as exc:
            payment.status = "failed"
            db.session.commit()
            raise Exception(f"Network error reaching Flutterwave: {exc}")

        if response.status_code not in [200, 201] or data.get("status") != "success":
            payment.status = "failed"
            db.session.commit()
            raise Exception(data.get("message", "Flutterwave initialization failed"))

        return {
            "payment": payment,
            "payment_link": data["data"]["link"],
            "tx_ref": tx_ref
        }

    @staticmethod
    def verify_payment(transaction_id):
        """
        Verifies a transaction with Flutterwave by transaction_id.
        Returns the full response dict.
        """

        headers = {
            "Authorization": f"Bearer {current_app.config['FLW_SECRET_KEY']}"
        }

        try:
            response = requests.get(
                f"{FlutterwaveService.BASE_URL}/transactions/{transaction_id}/verify",
                headers=headers,
                timeout=60
            )
            data = response.json()
        except requests.exceptions.RequestException as exc:
            raise Exception(f"Network error verifying payment: {exc}")

        if response.status_code != 200 or data.get("status") != "success":
            raise Exception(
                data.get("message", "Flutterwave verification failed")
            )

        return data