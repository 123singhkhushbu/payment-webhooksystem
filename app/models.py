from sqlalchemy import Column, Integer, String, DateTime, Text, Numeric
from sqlalchemy.sql import func

from app.database import Base


class PaymentEvent(Base):
    """
    Stores every successfully-verified webhook event.

    `event_id` is unique so that re-delivery of the same webhook event
    (a very common occurrence with real payment providers) is a no-op
    at the database level -- this is what guarantees idempotency.
    """

    __tablename__ = "payment_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, index=True, nullable=False)
    event_type = Column(String, nullable=False)
    payment_id = Column(String, index=True, nullable=False)
    provider = Column(String, nullable=False)  # "razorpay" | "paypal"
    status = Column(String, nullable=True)
    amount = Column(Numeric, nullable=True)
    currency = Column(String, nullable=True)
    raw_payload = Column(Text, nullable=False)  # full original JSON body, for audit/replay
    received_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
