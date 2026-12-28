"""Signatures as described by Standard Webhooks (https://www.standardwebhooks.com)."""

import base64
import hashlib
import hmac
import time

TOLERANCE_SECONDS = 5 * 60


def sign(secret: str, event_id: str, timestamp: int, body: bytes) -> str:
    signed = f"{event_id}.{timestamp}.".encode() + body
    digest = hmac.new(secret.encode(), signed, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode()


def is_valid(
    secret: str, event_id: str, timestamp: str, body: bytes, signatures: str, now: float | None = None
) -> bool:
    """`body` must be the raw bytes. Parsing and re-encoding the JSON would change them."""
    try:
        sent_at = int(timestamp)
    except ValueError:
        return False
    if not event_id or abs((time.time() if now is None else now) - sent_at) > TOLERANCE_SECONDS:
        return False
    expected = sign(secret, event_id, sent_at, body).encode()
    # A sender can list several signatures while it changes its secret.
    return any(hmac.compare_digest(expected, given.encode()) for given in signatures.split(" "))
