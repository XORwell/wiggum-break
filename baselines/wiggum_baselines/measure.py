"""The two-sided measure of the study, and exact intervals.

A stop after iteration k of a recorded shadow loop means (as `wiggum replay`
and paper_numbers.py judge it):

- the check never passed in the loop: the iterations after k are saved;
- the check passed later than k: the loop is cut off;
- otherwise (no stop, or a stop at or after the end, or after the pass): no
  effect.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import comb


def judge(iterations: int, solved_at: int | None, stop: int | None) -> tuple[str, int]:
    if stop is None or stop >= iterations:
        return "none", 0
    if solved_at is not None:
        return ("cut_off" if stop < solved_at else "none"), 0
    return "saved", iterations - stop


def _binom_cdf(k: int, n: int, p: float) -> float:
    return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


def _solve(f, target: float) -> float:
    """p in [0, 1] with f(p) = target, for f decreasing in p (bisection)."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k: int, n: int, confidence: float = 0.95) -> tuple[float, float]:
    """The exact (Clopper-Pearson) two-sided interval for k successes in n
    trials. (0, 1) when n is 0."""
    if n == 0:
        return 0.0, 1.0
    a = (1 - confidence) / 2
    # lower: P(X >= k | p) = a, i.e. cdf(k-1; p) = 1 - a; upper: cdf(k; p) = a
    lower = 0.0 if k == 0 else _solve(lambda p: _binom_cdf(k - 1, n, p), 1 - a)
    upper = 1.0 if k == n else _solve(lambda p: _binom_cdf(k, n, p), a)
    return lower, upper


@dataclass
class Totals:
    """One stopping rule over a set of shadow loops."""

    stuck: int = 0               # never passed, ran to the cap
    stuck_iterations: int = 0
    stopped: int = 0             # of the stuck loops: stopped before their end
    saved: int = 0               # iterations of stuck loops not run
    passing: int = 0             # the check passed in some iteration
    cut_off: int = 0             # of the passing loops: stopped before the pass
    other: int = 0               # never passed, ended for another reason
    other_stopped: int = 0
    stops: list[int] = field(default_factory=list)       # stop iteration, stuck loops stopped
    patterns: dict[str, int] = field(default_factory=dict)  # of stops with an effect
    stopped_ids: set[str] = field(default_factory=set)
    cut_ids: set[str] = field(default_factory=set)

    def add(self, loop, fire) -> None:
        stop = fire.iteration if fire else None
        effect, n = judge(loop.iterations, loop.solved_at, stop)
        cls = loop.cls
        if cls == "passing":
            self.passing += 1
            if effect == "cut_off":
                self.cut_off += 1
                self.cut_ids.add(loop.key)
        elif cls == "stuck":
            self.stuck += 1
            self.stuck_iterations += loop.iterations
            if effect == "saved":
                self.stopped += 1
                self.saved += n
                self.stops.append(stop)
                self.stopped_ids.add(loop.key)
        else:
            self.other += 1
            if effect == "saved":
                self.other_stopped += 1
        if effect != "none" and cls != "other":
            self.patterns[fire.pattern] = self.patterns.get(fire.pattern, 0) + 1
