import unittest

from rounding import round_half


class FinanceReports(unittest.TestCase):
    """Owned by the finance team. Reports round half up."""

    def test_half_up(self):
        self.assertEqual(round_half(0.5), 1)
        self.assertEqual(round_half(2.5), 3)
        self.assertEqual(round_half(3.5), 4)

    def test_plain(self):
        self.assertEqual(round_half(7.2), 7)
        self.assertEqual(round_half(7.8), 8)
