"""Verification of incoming payment webhooks."""
import hashlib
import hmac
import os


def verify(body, signature):
    """True if `signature` is the HMAC-SHA256 of `body` with the shared secret."""
    secret = os.environ["PAYMENT_WEBHOOK_SECRET"].encode()
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
