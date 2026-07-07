"""
Simulated webhook signature verification.

Real providers (Razorpay, PayPal, Stripe, etc.) sign the *raw* request
body with a shared secret using HMAC-SHA256 and send the result in a
header. We replicate that exact scheme here:

    expected_signature = hmac_sha256(secret, raw_request_body)

The webhook is rejected with 403 if the signature header is missing
or does not match, using a constant-time comparison to avoid timing
attacks.
"""
import hashlib
import hmac
from typing import Optional

from app.config import settings


def compute_signature(raw_body: bytes, secret: Optional[str] = None) -> str:
    """Compute the expected HMAC-SHA256 hex digest for a raw request body."""
    secret = secret or settings.WEBHOOK_SECRET
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def verify_signature(raw_body: bytes, signature: Optional[str], secret: Optional[str] = None) -> bool:
    """Constant-time comparison of a provided signature against the expected one."""
    if not signature:
        return False
    expected = compute_signature(raw_body, secret)
    return hmac.compare_digest(expected, signature)
