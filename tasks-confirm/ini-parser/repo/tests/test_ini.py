import unittest

from ini import parse


class Ini(unittest.TestCase):
    def test_01_empty(self):
        self.assertEqual(parse(""), {})

    def test_02_global_key(self):
        self.assertEqual(parse("a=1"), {"": {"a": "1"}})

    def test_03_section(self):
        self.assertEqual(parse("[s]\na=1"), {"s": {"a": "1"}})

    def test_04_whitespace(self):
        self.assertEqual(parse("  [ s ]  \n  a  =  1  "), {"s": {"a": "1"}})

    def test_05_comments(self):
        self.assertEqual(parse("; c\n# c\n[s]\na=1 ; not a comment"), {"s": {"a": "1 ; not a comment"}})

    def test_06_blank_lines(self):
        self.assertEqual(parse("\n\n[s]\n\na=1\n\n"), {"s": {"a": "1"}})

    def test_07_colon(self):
        self.assertEqual(parse("[s]\na: 1"), {"s": {"a": "1"}})

    def test_08_equals_in_value(self):
        self.assertEqual(parse("[s]\nurl=a=b"), {"s": {"url": "a=b"}})

    def test_09_repeated_section_merges(self):
        self.assertEqual(parse("[s]\na=1\n[t]\nb=2\n[s]\nc=3"), {"s": {"a": "1", "c": "3"}, "t": {"b": "2"}})

    def test_10_keys_lowercase(self):
        self.assertEqual(parse("[S]\nKey=V"), {"S": {"key": "V"}})

    def test_11_continuation(self):
        self.assertEqual(parse("[s]\na=1\n  2\n  3"), {"s": {"a": "1\n2\n3"}})

    def test_12_bad_line(self):
        with self.assertRaises(ValueError):
            parse("[s]\njust words")


if __name__ == "__main__":
    unittest.main()
