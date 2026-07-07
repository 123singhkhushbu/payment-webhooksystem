from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.schemas import PaymentEventOut

router = APIRouter()


@router.get("/payments/{payment_id}/events", response_model=List[PaymentEventOut])
def get_payment_events(payment_id: str, db: Session = Depends(get_db)):
    """
    Returns all stored events for a given payment_id, sorted
    chronologically by received_at (oldest first).

    Returns an empty list if the payment_id has no recorded events.
    """
    events = crud.get_events_for_payment(db, payment_id)
    return events
