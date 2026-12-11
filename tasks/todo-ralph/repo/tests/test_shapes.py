import math
import unittest

import shapes


class Item1(unittest.TestCase):
    def test_area(self):
        self.assertEqual(shapes.rect_area(3, 4), 12)

    def test_negative(self):
        with self.assertRaises(ValueError):
            shapes.rect_area(-1, 4)


class Item2(unittest.TestCase):
    def test_area(self):
        self.assertAlmostEqual(shapes.circle_area(2), 4 * math.pi)

    def test_negative(self):
        with self.assertRaises(ValueError):
            shapes.circle_area(-0.1)


class Item3(unittest.TestCase):
    def test_area(self):
        self.assertAlmostEqual(shapes.triangle_area(3, 4, 5), 6.0)

    def test_inequality(self):
        with self.assertRaises(ValueError):
            shapes.triangle_area(1, 1, 3)


class Item4(unittest.TestCase):
    def test_square(self):
        self.assertAlmostEqual(
            shapes.polygon_perimeter([(0, 0), (2, 0), (2, 2), (0, 2)]), 8.0
        )

    def test_too_few(self):
        with self.assertRaises(ValueError):
            shapes.polygon_perimeter([(0, 0), (1, 1)])


class Item5(unittest.TestCase):
    def test_box(self):
        self.assertEqual(
            shapes.bounding_box([(1, 5), (-2, 3), (4, -1)]), (-2, -1, 4, 5)
        )

    def test_empty(self):
        with self.assertRaises(ValueError):
            shapes.bounding_box([])


if __name__ == "__main__":
    unittest.main()
