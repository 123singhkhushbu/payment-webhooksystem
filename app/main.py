from fastapi import FastAPI

from app.database import Base, engine
from app.routers import payments, webhook

# Create tables on startup if they don't already exist.
# For production PostgreSQL deployments you may prefer a migration tool
# (e.g. Alembic) instead -- this is intentionally kept minimal per spec.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Payment Webhook System",
    description=(
        "A minimal, secure webhook listener that accepts mocked payment "
        "status updates from providers such as Razorpay or PayPal, "
        "de-duplicates them, and exposes a query API per payment."
    ),
    version="1.0.0",
)

app.include_router(webhook.router, tags=["Webhook"])
app.include_router(payments.router, tags=["Payments"])


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy"}
