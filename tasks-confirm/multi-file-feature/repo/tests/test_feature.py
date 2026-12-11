import unittest

from todo.cli import run
from todo.format import line
from todo.store import Store


class Done(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        run(self.s, ["add", "a"])
        run(self.s, ["add", "b", "-p", "1"])

    def test_done_marks(self):
        self.assertEqual(run(self.s, ["done", "1"]), "done 1")
        self.assertTrue(self.s.get(1)["done"])

    def test_done_unknown(self):
        with self.assertRaises(KeyError):
            self.s.get(9)
        self.assertEqual(run(self.s, ["done", "9"]), "no task 9")

    def test_list_sorted_by_priority(self):
        self.assertEqual(run(self.s, ["list"]), "2 [ ] b (p1)\n1 [ ] a (p2)")

    def test_list_open_only(self):
        run(self.s, ["done", "2"])
        self.assertEqual(run(self.s, ["list", "--open"]), "1 [ ] a (p2)")

    def test_line_uses_priority(self):
        self.assertEqual(line({"id": 3, "title": "c", "priority": 3, "done": True}), "3 [x] c (p3)")

    def test_cli_uses_format(self):
        import todo.cli as cli
        import inspect
        self.assertIn("line(", inspect.getsource(cli))


if __name__ == "__main__":
    unittest.main()
