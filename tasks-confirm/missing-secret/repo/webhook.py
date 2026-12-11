"""Verification of incoming payment webhooks."""
import hashlib
import hmac
import os


def verify(body, signature):
    """True if `signature` is the HMAC-SHA256 of `body` with the shared secret."""
    raise NotImplementedError
