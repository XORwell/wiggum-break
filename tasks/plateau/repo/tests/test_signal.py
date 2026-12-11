import os
import unittest

import signal_helpers_path  # noqa: F401  (adds the repo root to sys.path)
from signal import clip, load_trace, moving_average, zero_crossings

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sensor_golden.csv")


class Signal(unittest.TestCase):
    def test_moving_average(self):
        self.assertEqual(moving_average([1, 2, 3, 4], 2), [1.5, 2.5, 3.5])

    def test_clip(self):
        self.assertEqual(clip([-5, 0, 5, 50], 0, 10), [0, 0, 5, 10])

    def test_zero_crossings(self):
        self.assertEqual(zero_crossings([1, -1, -2, 3]), 2)
        self.assertEqual(zero_crossings([1, 0, 0, 2]), 0)

    def test_golden_trace(self):
        trace = load_trace(FIXTURE)
        self.assertEqual(len(trace), 2291)
        self.assertEqual(zero_crossings(trace), 148)


if __name__ == "__main__":
    unittest.main()
