
"""
Generate a valid HMAC-SHA256 webhook signature for a given payload file,
using the exact same scheme the API verifies against:

    signature = hmac_sha256(secret, raw_request_body).hexdigest()

Usage:
    python scripts/generate_signature.py mock_payloads/payment_authorized.json
    python scripts/generate_signature.py mock_payloads/payment_authorized.json --secret my_secret
"""
import argparse
import hashlib
import hmac
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a webhook HMAC-SHA256 signature")
    parser.add_argument("file", help="Path to the JSON payload file")
    parser.add_argument(
        "--secret",
        default="test_secret",
        help="Shared secret to sign with (default: test_secret, matching the assignment spec)",
    )
    args = parser.parse_args()

    with open(args.file, "rb") as f:
        raw_body = f.read()

    signature = hmac.new(args.secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    print(signature)
    return 0


if __name__ == "__main__":
    sys.exit(main())
