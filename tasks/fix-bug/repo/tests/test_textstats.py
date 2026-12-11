import unittest

from textstats import average_word_length, most_common, word_count


class TextStats(unittest.TestCase):
    def test_word_count_simple(self):
        self.assertEqual(word_count("one two three"), 3)

    def test_word_count_whitespace(self):
        self.assertEqual(word_count("one  two\nthree\t four "), 4)

    def test_word_count_empty(self):
        self.assertEqual(word_count(""), 0)

    def test_average(self):
        self.assertAlmostEqual(average_word_length("ab abcd"), 3.0)

    def test_average_empty(self):
        self.assertEqual(average_word_length(""), 0.0)

    def test_most_common(self):
        self.assertEqual(most_common("b a b c B zebra"), "b")


if __name__ == "__main__":
    unittest.main()
