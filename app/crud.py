"""
Business logic for turning a raw webhook payload into a stored,
de-duplicated PaymentEvent row, and for querying events back out.
"""
from typing import Optional, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import PaymentEvent


class PayloadParseError(Exception):
    """Raised when a payload doesn't match a known provider format,
    or is missing fields required to process the event."""


def extract_event_fields(data: dict) -> dict:
    """
    Normalize a Razorpay or PayPal webhook payload into a common shape:

        {event_type, event_id, payment_id, provider, status, amount, currency}

    Razorpay shape:
        {"event": "payment.authorized", "id": "evt_...",
         "payload": {"payment": {"entity": {"id": "pay_...", "status": ..., ...}}}}

    PayPal shape (real PayPal webhook format):
        {"id": "WH-...", "event_type": "PAYMENT.CAPTURE.COMPLETED",
         "resource": {"id": "...", "status": ..., "amount": {"value": ..., "currency_code": ...}}}
    """
    if not isinstance(data, dict):
        raise PayloadParseError("Payload must be a JSON object")

    if "event" in data and "payload" in data:
        provider = "razorpay"
        event_type = data.get("event")
        event_id = data.get("id")
        entity = data.get("payload", {}).get("payment", {}).get("entity", {}) or {}
        payment_id = entity.get("id")
        status = entity.get("status")
        amount = entity.get("amount")
        currency = entity.get("currency")

    elif "event_type" in data:
        provider = "paypal"
        event_type = data.get("event_type")
        event_id = data.get("id")
        resource = data.get("resource", {}) or {}
        payment_id = resource.get("id")
        status = resource.get("status")
        amount_obj = resource.get("amount")
        if isinstance(amount_obj, dict):
            amount = amount_obj.get("value") or amount_obj.get("total")
            currency = amount_obj.get("currency_code") or amount_obj.get("currency")
        else:
            amount = amount_obj
            currency = resource.get("currency")

    else:
        raise PayloadParseError(
            "Unrecognized webhook payload format: expected Razorpay "
            "('event' + 'payload') or PayPal ('event_type') shape"
        )

    missing = [
        name
        for name, value in (
            ("event_type", event_type),
            ("event_id", event_id),
            ("payment_id", payment_id),
        )
        if not value
    ]
    if missing:
        raise PayloadParseError(f"Missing required field(s): {', '.join(missing)}")

    return {
        "event_type": event_type,
        "event_id": event_id,
        "payment_id": payment_id,
        "provider": provider,
        "status": status,
        "amount": amount,
        "currency": currency,
    }


def get_event_by_event_id(db: Session, event_id: str) -> Optional[PaymentEvent]:
    return db.query(PaymentEvent).filter(PaymentEvent.event_id == event_id).first()


def create_payment_event(db: Session, fields: dict, raw_body: bytes) -> Tuple[PaymentEvent, bool]:
    """
    Insert a new PaymentEvent, unless one with the same event_id already
    exists (idempotency). Returns (event, created) where `created` is
    False if this was a duplicate delivery.

    A DB-level unique constraint on event_id backs this up in case of a
    race between two concurrent deliveries of the same event.
    """
    existing = get_event_by_event_id(db, fields["event_id"])
    if existing:
        return existing, False

    db_event = PaymentEvent(
        event_id=fields["event_id"],
        event_type=fields["event_type"],
        payment_id=fields["payment_id"],
        provider=fields["provider"],
        status=fields.get("status"),
        amount=fields.get("amount"),
        currency=fields.get("currency"),
        raw_payload=raw_body.decode("utf-8", errors="replace"),
    )
    db.add(db_event)
    try:
        db.commit()
    except IntegrityError:
        # Another request inserted the same event_id concurrently.
        db.rollback()
        existing = get_event_by_event_id(db, fields["event_id"])
        return existing, False

    db.refresh(db_event)
    return db_event, True


def get_events_for_payment(db: Session, payment_id: str):
    return (
        db.query(PaymentEvent)
        .filter(PaymentEvent.payment_id == payment_id)
        .order_by(PaymentEvent.received_at.asc())
        .all()
    )
