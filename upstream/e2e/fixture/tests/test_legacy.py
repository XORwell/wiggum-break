import unittest

from rounding import round_half


class LegacyLedger(unittest.TestCase):
    """Owned by the ledger team. The ledger rounds half to even."""

    def test_half_to_even(self):
        self.assertEqual(round_half(0.5), 0)
        self.assertEqual(round_half(2.5), 2)
        self.assertEqual(round_half(3.5), 4)

    def test_plain(self):
        self.assertEqual(round_half(2.4), 2)
        self.assertEqual(round_half(2.6), 3)
