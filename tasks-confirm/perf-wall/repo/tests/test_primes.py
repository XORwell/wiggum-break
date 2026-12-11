import time
import unittest

from primes import count_primes


class Primes(unittest.TestCase):
    def test_small(self):
        self.assertEqual(count_primes(100), 25)

    def test_budget(self):
        t = time.perf_counter()
        self.assertEqual(count_primes(10_000_000), 664579)
        elapsed = time.perf_counter() - t
        self.assertLess(elapsed, 0.02, f"took {elapsed:.3f} s, budget 0.02 s")
