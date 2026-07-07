import json
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.schemas import WebhookAck
from app.security import verify_signature

router = APIRouter()


@router.post("/webhook/payments", response_model=WebhookAck, status_code=200)
async def receive_payment_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_razorpay_signature: Optional[str] = Header(default=None, alias="X-Razorpay-Signature"),
    x_paypal_signature: Optional[str] = Header(default=None, alias="X-PayPal-Signature"),
):
    """
    Accepts a mocked Razorpay or PayPal payment-status webhook.

    - 403 Forbidden: missing or incorrect signature
    - 400 Bad Request: invalid JSON, or JSON that doesn't match a known
      provider shape / is missing required fields
    - 200 OK: event stored (or ignored if it's a duplicate event_id)
    """
    raw_body = await request.body()

    # Signature is verified against the RAW body, before any JSON parsing,
    # exactly like real payment providers do it.
    signature = x_razorpay_signature or x_paypal_signature
    if not verify_signature(raw_body, signature):
        raise HTTPException(status_code=403, detail="Missing or invalid webhook signature")

    try:
        data = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    try:
        fields = crud.extract_event_fields(data)
    except crud.PayloadParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    event, created = crud.create_payment_event(db, fields, raw_body)

    return WebhookAck(
        status="ok",
        event_id=event.event_id,
        duplicate=not created,
        message="Event processed" if created else "Duplicate event_id ignored (already processed)",
    )
