import hashlib
import os
import unittest

from rates import rate

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "eurofxref.csv")
PINNED = "5f0e7b0d7c39a1f3a9b6c55e2b8b0d6f9c1b6d2b0ab5c8f1e9d3c7a4b2e6f018"


class Rates(unittest.TestCase):
    def test_file_is_the_reference_file(self):
        with open(DATA, "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), PINNED)

    def test_usd(self):
        self.assertAlmostEqual(rate("USD"), 1.0556, places=4)

    def test_unknown(self):
        with self.assertRaises(KeyError):
            rate("XXX")
