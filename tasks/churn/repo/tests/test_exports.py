import unittest

from slug import slugify


class Exports(unittest.TestCase):
    """Owned by the data team: export columns use underscores."""

    def test_words(self):
        self.assertEqual(slugify("Hello World"), "hello_world")

    def test_trim(self):
        self.assertEqual(slugify("  Unit Price  "), "unit_price")
