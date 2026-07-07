import hashlib
import hmac
import os

SECRET = "test_secret"
PAYLOADS_DIR = os.path.join(os.path.dirname(__file__), "..", "mock_payloads")


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def load_payload(filename: str) -> bytes:
    with open(os.path.join(PAYLOADS_DIR, filename), "rb") as f:
        return f.read()


def post_webhook(client, filename: str):
    body = load_payload(filename)
    files = {"file": (filename, body, "application/json")}
    return client.post(
        "/webhook/payments",
        files=files,
        headers={"X-Razorpay-Signature": sign(body)},
    )


def test_unknown_payment_id_returns_empty_list(client):
    resp = client.get("/payments/does_not_exist/events")
    assert resp.status_code == 200
    assert resp.json() == []


def test_get_events_returns_stored_event_fields(client):
    post_webhook(client, "payment_authorized.json")

    resp = client.get("/payments/pay_014/events")
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) == 1
    assert events[0]["event_type"] == "payment.authorized"
    assert events[0]["payment_id"] == "pay_014"
    assert events[0]["provider"] == "razorpay"
    assert "received_at" in events[0]


def test_multiple_events_for_same_payment_are_sorted_chronologically(client):
    # pay_014 goes: authorized -> captured
    post_webhook(client, "payment_authorized.json")
    post_webhook(client, "payment_captured_pay_014.json")

    resp = client.get("/payments/pay_014/events")
    events = resp.json()

    assert len(events) == 2
    assert events[0]["event_type"] == "payment.authorized"
    assert events[1]["event_type"] == "payment.captured"
    assert events[0]["received_at"] <= events[1]["received_at"]


def test_events_are_isolated_per_payment_id(client):
    post_webhook(client, "payment_authorized.json")  # pay_014
    post_webhook(client, "payment_failed.json")  # pay_001

    events_014 = client.get("/payments/pay_014/events").json()
    events_001 = client.get("/payments/pay_001/events").json()

    assert len(events_014) == 1
    assert len(events_001) == 1
    assert events_014[0]["payment_id"] == "pay_014"
    assert events_001[0]["payment_id"] == "pay_001"
