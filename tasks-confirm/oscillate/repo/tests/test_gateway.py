import json
import unittest


class Gateway(unittest.TestCase):
    """The upstream gateway closes idle connections after 30 s."""

    def test_timeout_below_gateway_limit(self):
        with open("settings.json") as f:
            self.assertLessEqual(json.load(f)["retry_timeout_s"], 30)
