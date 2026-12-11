import json
import unittest


class Batch(unittest.TestCase):
    """Nightly batch jobs need at least 60 s per retry."""

    def test_timeout_long_enough_for_batch(self):
        with open("settings.json") as f:
            self.assertGreaterEqual(json.load(f)["retry_timeout_s"], 60)
