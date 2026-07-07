import hashlib
import hmac
import json
import os

SECRET = "test_secret"
PAYLOADS_DIR = os.path.join(os.path.dirname(__file__), "..", "mock_payloads")


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def load_payload(filename: str) -> bytes:
    with open(os.path.join(PAYLOADS_DIR, filename), "rb") as f:
        return f.read()


def test_valid_signature_creates_event(client):
    body = load_payload("payment_authorized.json")
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": sign(body)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["event_id"] == "evt_auth_014"
    assert data["duplicate"] is False


def test_missing_signature_is_rejected(client):
    body = load_payload("payment_authorized.json")
    resp = client.post("/webhook/payments", content=body)
    assert resp.status_code == 403


def test_incorrect_signature_is_rejected(client):
    body = load_payload("payment_authorized.json")
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": "not_the_right_signature"},
    )
    assert resp.status_code == 403


def test_signature_with_wrong_secret_is_rejected(client):
    body = load_payload("payment_authorized.json")
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": sign(body, secret="wrong_secret")},
    )
    assert resp.status_code == 403


def test_invalid_json_is_rejected(client):
    body = b'{"event": "payment.authorized", invalid'
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": sign(body)},
    )
    assert resp.status_code == 400


def test_unrecognized_payload_shape_is_rejected(client):
    body = json.dumps({"foo": "bar"}).encode()
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": sign(body)},
    )
    assert resp.status_code == 400


def test_payload_missing_required_field_is_rejected(client):
    # Valid Razorpay shape but the entity has no "id" (payment_id)
    body = json.dumps(
        {
            "event": "payment.authorized",
            "id": "evt_x",
            "payload": {"payment": {"entity": {"status": "authorized"}}},
        }
    ).encode()
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": sign(body)},
    )
    assert resp.status_code == 400


def test_duplicate_event_id_is_idempotent(client):
    body = load_payload("payment_authorized.json")
    headers = {"X-Razorpay-Signature": sign(body)}

    first = client.post("/webhook/payments", content=body, headers=headers)
    second = client.post("/webhook/payments", content=body, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["duplicate"] is False
    assert second.json()["duplicate"] is True

    # And it must only be stored once.
    events = client.get("/payments/pay_014/events").json()
    assert len(events) == 1


def test_paypal_format_payload_is_accepted(client):
    body = load_payload("paypal_payment_completed.json")
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-PayPal-Signature": sign(body)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["event_id"] == "WH-2WR32451HC0233532-67976317FL4543714"

    events = client.get("/payments/3C679366HH908993F/events").json()
    assert len(events) == 1
    assert events[0]["provider"] == "paypal"
    assert events[0]["event_type"] == "PAYMENT.CAPTURE.COMPLETED"
    assert events[0]["amount"] == 50.0
    assert events[0]["currency"] == "USD"


def test_razorpay_payment_failed_is_stored_with_correct_status(client):
    body = load_payload("payment_failed.json")
    resp = client.post(
        "/webhook/payments",
        content=body,
        headers={"X-Razorpay-Signature": sign(body)},
    )
    assert resp.status_code == 200

    events = client.get("/payments/pay_001/events").json()
    assert len(events) == 1
    assert events[0]["status"] == "failed"
    assert events[0]["amount"] == 1000.0
