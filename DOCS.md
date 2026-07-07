# API Documentation

Base URL (local): `http://localhost:8000`

Interactive Swagger UI is also available at `/docs` when the server is running.

---

## 1. `POST /webhook/payments`

Accepts a payment status webhook from Razorpay or PayPal, uploaded as a JSON file
(`multipart/form-data`). This shape was chosen deliberately so the endpoint is
directly testable from Swagger UI's file picker at `/docs`.

### Request

| Part                    | Required | Description                                                              |
|--------------------------|----------|----------------------------------------------------------------------------|
| `file` (form field)      | Yes      | The JSON payload file (Razorpay or PayPal shape)                          |
| `X-Razorpay-Signature`   | One of these two | HMAC-SHA256 signature of the file's raw bytes, for Razorpay payloads |
| `X-PayPal-Signature`     | One of these two | HMAC-SHA256 signature of the file's raw bytes, for PayPal payloads   |

### Signature Scheme

```
signature = HMAC_SHA256(secret, raw_file_bytes).hexdigest()
```

The shared secret (default `test_secret`, configurable via the
`WEBHOOK_SECRET` env var) must be used to sign the **exact raw bytes** of
the uploaded file. Use `scripts/generate_signature.py` to compute this:

```bash
python scripts/generate_signature.py mock_payloads/payment_authorized.json
```

### Accepted Payload Shapes

**Razorpay:**
```json
{
  "event": "payment.authorized",
  "id": "evt_auth_014",
  "payload": {
    "payment": {
      "entity": {
        "id": "pay_014",
        "status": "authorized",
        "amount": 5000,
        "currency": "INR"
      }
    }
  },
  "created_at": 1751889865
}
```

**PayPal:**
```json
{
  "id": "WH-2WR32451HC0233532-67976317FL4543714",
  "event_type": "PAYMENT.CAPTURE.COMPLETED",
  "resource": {
    "id": "3C679366HH908993F",
    "status": "COMPLETED",
    "amount": { "currency_code": "USD", "value": "50.00" }
  },
  "create_time": "2026-07-06T10:15:00Z"
}
```

From either shape, the API extracts: `event_type`, `event_id`,
`payment_id`, `status`, `amount`, `currency`, and tags the row with a
`provider` of `razorpay` or `paypal`.

### Responses

**`200 OK`** — event accepted (new or duplicate)
```json
{
  "status": "ok",
  "event_id": "evt_auth_014",
  "duplicate": false,
  "message": "Event processed"
}
```
If the same `event_id` is delivered again, `duplicate` is `true` and the
event is not stored a second time:
```json
{
  "status": "ok",
  "event_id": "evt_auth_014",
  "duplicate": true,
  "message": "Duplicate event_id ignored (already processed)"
}
```

**`403 Forbidden`** — missing or incorrect signature
```json
{ "detail": "Missing or invalid webhook signature" }
```

**`400 Bad Request`** — invalid JSON in the uploaded file
```json
{ "detail": "Invalid JSON payload" }
```

**`400 Bad Request`** — valid JSON, but unrecognized shape or missing required fields
```json
{ "detail": "Unrecognized webhook payload format: expected Razorpay ('event' + 'payload') or PayPal ('event_type') shape" }
```
```json
{ "detail": "Missing required field(s): payment_id" }
```

### Example (curl)

```bash
SIG=$(python scripts/generate_signature.py mock_payloads/payment_authorized.json)

curl -X POST http://localhost:8000/webhook/payments \
  -H "X-Razorpay-Signature: $SIG" \
  -F "file=@mock_payloads/payment_authorized.json"
```

### Example (Swagger UI)

1. Open `http://localhost:8000/docs`
2. Expand `POST /webhook/payments` -> Try it out
3. Click **Choose File**, select a file from `mock_payloads/`
4. Paste a signature (from `scripts/generate_signature.py`) into `X-Razorpay-Signature`
5. Execute

---

## 2. `GET /payments/{payment_id}/events`

Returns all stored events for a given `payment_id`, sorted chronologically
(oldest first) by `received_at`.

### Path Parameters

| Parameter    | Type   | Description                          |
|--------------|--------|---------------------------------------|
| `payment_id` | string | The provider's payment/resource ID   |

### Response — `200 OK`

Returns `[]` if no events exist for that `payment_id` (not a 404).

```json
[
  {
    "event_type": "payment.authorized",
    "event_id": "evt_auth_014",
    "payment_id": "pay_014",
    "provider": "razorpay",
    "status": "authorized",
    "amount": 5000.0,
    "currency": "INR",
    "received_at": "2026-07-06T07:30:28"
  },
  {
    "event_type": "payment.captured",
    "event_id": "evt_cap_014",
    "payment_id": "pay_014",
    "provider": "razorpay",
    "status": "captured",
    "amount": 5000.0,
    "currency": "INR",
    "received_at": "2026-07-06T07:30:41"
  }
]
```

### Example

```bash
curl http://localhost:8000/payments/pay_014/events
```

---

## 3. `GET /health`

Simple liveness check.

```json
{ "status": "healthy" }
```
