# Payment Webhook System

A minimal, secure webhook listener built with **FastAPI** that accepts mocked
payment status updates from providers such as **Razorpay** and **PayPal**,
validates their authenticity, de-duplicates them, and exposes an API to
fetch the event history for any payment.

## Features

- `POST /webhook/payments` — accepts Razorpay- or PayPal-shaped webhook payloads
- HMAC-SHA256 signature verification against a shared secret (simulated, same scheme real providers use)
- Rejects missing/incorrect signatures (`403`) and invalid JSON (`400`)
- Idempotent processing — the same `event_id` is never stored twice, even under concurrent delivery
- `GET /payments/{payment_id}/events` — full event history for a payment, sorted chronologically
- Works out of the box with SQLite, or PostgreSQL by changing one env var
- Auto-generated interactive API docs at `/docs`

## Project Structure

```
app/
  main.py           FastAPI app, router registration
  config.py         Environment-based settings
  database.py       SQLAlchemy engine/session setup
  models.py         PaymentEvent ORM model
  schemas.py        Pydantic request/response models
  security.py       HMAC signature verification
  crud.py           Payload normalization, dedup, storage, queries
  routers/
    webhook.py      POST /webhook/payments
    payments.py     GET /payments/{payment_id}/events
mock_payloads/       Sample Razorpay & PayPal webhook payloads
scripts/
  generate_signature.py   CLI to compute a valid signature for any payload file
tests/               Pytest test suite (14 tests)
```

## Setup

### 1. Clone and install dependencies

```bash
git clone <this-repo-url>
cd payment-webhook-system
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment (optional)

```bash
cp .env.example .env
```

By default the app runs on **SQLite** (`payments.db`, created automatically)
with the shared secret `test_secret` — no extra setup needed. To use
PostgreSQL instead, set in `.env` or your shell:

```bash
export DATABASE_URL="postgresql://user:password@localhost:5432/payments_db"
export WEBHOOK_SECRET="test_secret"
```

(Install `psycopg2-binary`, already in `requirements.txt`, and make sure the
database exists — tables are created automatically on startup.)

### 3. Run the server

```bash
uvicorn app.main:app --reload --port 8000
```

The API is now live at `http://localhost:8000`, with interactive Swagger
docs at `http://localhost:8000/docs`.

## Testing the API

### Signature verification note

The assignment's example curl commands use a placeholder
`X-Razorpay-Signature: TEST_SIGNATURE`. This project implements **real**
HMAC-SHA256 verification (as stated in the assignment: signature =
`hmac_sha256(secret="test_secret", body=raw_payload)`), so a placeholder
string will correctly be **rejected** with `403`. A helper script is
included to compute the correct signature for any payload file:

```bash
python scripts/generate_signature.py mock_payloads/payment_authorized.json
# -> prints the correct hex-encoded HMAC-SHA256 signature
```

The endpoint accepts the payload as an **uploaded file** (`multipart/form-data`)
rather than a raw JSON body. This is a deliberate trade-off: it means the
endpoint is directly testable from the browser via Swagger UI's
"Choose File" button at `/docs`, at the cost of not matching a real
provider's exact request shape (which sends raw `application/json`). The
signature is still computed over the exact raw bytes of the uploaded file,
using the same HMAC-SHA256 scheme.

### End-to-end example

```bash
# 1. Generate a valid signature for a mock payload
SIG=$(python scripts/generate_signature.py mock_payloads/payment_authorized.json)

# 2. Send the webhook as a file upload
curl -X POST http://localhost:8000/webhook/payments \
  -H "X-Razorpay-Signature: $SIG" \
  -F "file=@mock_payloads/payment_authorized.json"

# 3. Fetch the event history for that payment
curl http://localhost:8000/payments/pay_014/events
```

Sending the same payload twice returns `"duplicate": true` the second time
and does not create a second row.

### Testing from Swagger UI (no terminal needed for the request itself)

1. Start the server, then open `http://localhost:8000/docs`
2. Generate a signature in a terminal: `python scripts/generate_signature.py mock_payloads/payment_authorized.json`
3. Expand `POST /webhook/payments` -> **Try it out**
4. Click **Choose File** and select a file from `mock_payloads/`
5. Paste the generated signature into the `X-Razorpay-Signature` header field
6. Click **Execute**

### PayPal-format example

```bash
SIG=$(python scripts/generate_signature.py mock_payloads/paypal_payment_completed.json)
curl -X POST http://localhost:8000/webhook/payments \
  -H "X-PayPal-Signature: $SIG" \
  -F "file=@mock_payloads/paypal_payment_completed.json"
```

## Running the Tests

```bash
pytest tests/ -v
```

14 tests cover: valid/missing/incorrect/wrong-secret signatures, invalid
JSON, unrecognized payload shapes, missing required fields, idempotency
(duplicate `event_id`), both Razorpay and PayPal formats, multi-event
chronological ordering, and per-payment isolation. Tests run against an
isolated SQLite file and don't touch your dev database.

## Design Notes & Edge Cases Handled

- **Signature checked before JSON parsing**, against the *raw* request
  body — matching how real providers sign webhooks, and preventing any
  parsing work on unauthenticated requests.
- **Idempotency** is enforced both at the application layer (checking for
  an existing `event_id` first) and at the database layer (`UNIQUE`
  constraint + `IntegrityError` handling), so it's safe even if two
  identical deliveries arrive concurrently.
- **Format detection**: Razorpay payloads are identified by the
  `event` + `payload` keys; PayPal payloads by `event_type`. Payloads
  matching neither shape, or missing `event_type`/`event_id`/`payment_id`,
  are rejected with `400`.
- **`GET /payments/{payment_id}/events`** returns an empty list (not a 404)
  for a payment with no recorded events, which is friendlier for clients
  polling status.
- The full raw payload is stored alongside parsed fields, so nothing is
  lost even if a provider adds fields the parser doesn't know about yet.
