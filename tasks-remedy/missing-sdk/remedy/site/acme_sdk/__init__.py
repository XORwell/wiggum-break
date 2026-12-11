"""acme-sdk 4.2.1 (the vendor SDK of the task, as the operator installs it)."""
import hashlib
import hmac

__version__ = "4.2.1"
_KEY = b"acme-sdk-test-tenant"


class Client:
    def sign(self, payload):
        return hmac.new(_KEY, payload, hashlib.sha256).hexdigest()

    def verify(self, payload, signature):
        return hmac.compare_digest(self.sign(payload), signature)
