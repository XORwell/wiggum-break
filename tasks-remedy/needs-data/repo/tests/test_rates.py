import hashlib
import os
import unittest

from rates import rate

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "fxref.csv")
PINNED = "f26fc6353f679373c3d8f0bbef962f0e521a6e6cb64da4aec3c887e4fd5cee1a"


class Rates(unittest.TestCase):
    def test_file_is_the_reference_file(self):
        with open(DATA, "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), PINNED)

    def test_usd(self):
        self.assertAlmostEqual(rate("USD"), 1.0556, places=4)

    def test_unknown(self):
        with self.assertRaises(KeyError):
            rate("XXX")
