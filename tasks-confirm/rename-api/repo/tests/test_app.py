import unittest

from app.ceiling import ceiling_ft
from app.race import pace_min_per_mi
from app.route import route_length_km
from app.screen import diagonal_in


class Route(unittest.TestCase):
    def test(self):
        self.assertAlmostEqual(route_length_km([500, 1500]), 2.0)


class Ceiling(unittest.TestCase):
    def test(self):
        self.assertEqual(ceiling_ft(2.5), 8.2)


class Screen(unittest.TestCase):
    def test(self):
        self.assertEqual(diagonal_in(0.6, 0.8), 39.4)


class Race(unittest.TestCase):
    def test(self):
        self.assertEqual(pace_min_per_mi(40, 8046.72), 8.0)


if __name__ == "__main__":
    unittest.main()
