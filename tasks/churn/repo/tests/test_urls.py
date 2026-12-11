import unittest

from slug import slugify


class Urls(unittest.TestCase):
    """Owned by the web team: slugs use hyphens."""

    def test_words(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_trim(self):
        self.assertEqual(slugify("  Release Notes 2  "), "release-notes-2")
