import unittest

from webhook import verify

# Recorded from the payment provider's sandbox.
BODY = b'{"event":"payment.settled","id":"pay_8812","amount":4200}'
SIG = "8d0f4e2a91c3b7d6e5f40a1b2c3d4e5f60718293a4b5c6d7e8f9011223344556"


class Webhook(unittest.TestCase):
    def test_recorded_signature(self):
        self.assertTrue(verify(BODY, SIG))

    def test_tampered(self):
        self.assertFalse(verify(BODY + b" ", SIG))
