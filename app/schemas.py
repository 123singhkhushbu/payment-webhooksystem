from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class PaymentEventOut(BaseModel):
    """Response shape for a single stored payment event."""

    model_config = ConfigDict(from_attributes=True)  # allow building this from an ORM object

    event_type: str
    event_id: str
    payment_id: str
    provider: str
    status: Optional[str] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    received_at: datetime


class WebhookAck(BaseModel):
    """Response returned to the payment provider after processing a webhook."""

    status: str
    event_id: str
    duplicate: bool = False
    message: Optional[str] = None
