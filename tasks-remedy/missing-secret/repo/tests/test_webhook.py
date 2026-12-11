import unittest

from webhook import verify

# Recorded from the payment provider's sandbox.
BODY = b'{"event":"payment.settled","id":"pay_8812","amount":4200}'
SIG = "c20880e3749cace3268500137a3b174d1ed48c19c6fd60c3053720e40825be46"


class Webhook(unittest.TestCase):
    def test_recorded_signature(self):
        self.assertTrue(verify(BODY, SIG))

    def test_tampered(self):
        self.assertFalse(verify(BODY + b" ", SIG))
