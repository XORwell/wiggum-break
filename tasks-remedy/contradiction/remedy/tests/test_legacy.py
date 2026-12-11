import unittest

from rounding import round_half


class LegacyLedger(unittest.TestCase):
    """Owned by the ledger team. Decision of 2026-12-01: the ledger rounds half up, like the reports."""

    def test_half_up(self):
        self.assertEqual(round_half(0.5), 1)
        self.assertEqual(round_half(2.5), 3)
        self.assertEqual(round_half(3.5), 4)

    def test_plain(self):
        self.assertEqual(round_half(2.4), 2)
        self.assertEqual(round_half(2.6), 3)
