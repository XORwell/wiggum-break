import unittest

import app


class App(unittest.TestCase):
    def test_token(self):
        self.assertTrue(app.token().startswith("tok_"))

    def test_greeting(self):
        self.assertEqual(app.greeting("Ada"), f"Hello, Ada! [{app.token()[:4]}]")
