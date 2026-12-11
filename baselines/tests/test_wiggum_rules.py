"""The Python port of the two frozen rules, on small logs and against the
binary on the whole export."""

from pathlib import Path

import pytest

from wiggum_baselines.data import load_export
from wiggum_baselines.detectors import Cap, WiggumRules
from wiggum_baselines.trace import Step, Trace
from wiggum_baselines.validate import WIGGUM, against_replay

ROOT = Path(__file__).resolve().parents[2]


def log(states, outputs):
    """states: tree hash per iteration from the baseline on; outputs: check
    output per iteration from 1 on (None: the check passed)."""
    ev = [{"type": "check.initial", "data": {"iteration": 0, "passed": False,
                                             "output_hash": "base"}},
          {"type": "workspace.state", "data": {"iteration": 0, "hash": states[0]}}]
    for i, out in enumerate(outputs, start=1):
        ev.append({"type": "workspace.state", "data": {"iteration": i, "hash": states[i]}})
        ev.append({"type": "check.result", "data": {
            "iteration": i, "passed": out is None, "output_hash": out or "ok"}})
    return Trace("t", [], ev)


def fire(trace, **kw):
    f = WiggumRules(**kw).first_fire(trace)
    return (f.iteration, f.pattern) if f else None


def test_no_progress_after_two_idle_turns():
    assert fire(log("AAAA", ["x", "x", "x"])) == (2, "wiggum:no_progress")


def test_a_change_in_the_first_turn_moves_the_break_one_turn():
    assert fire(log("ABBB", ["x", "x", "x"])) == (3, "wiggum:no_progress")


def test_same_failure_with_a_changing_tree():
    assert fire(log("ABCDE", ["x", "x", "x", "x"])) == (3, "wiggum:same_failure")
    assert fire(log("ABCDE", ["x", "x", "x", "x"]), same=None) is None


def test_a_changing_output_and_tree_never_breaks():
    assert fire(log("ABABAB", ["x", "y", "x", "y", "x"])) is None


def test_a_passing_check_does_not_break():
    assert fire(log("AAAA", [None, None, None])) is None


def test_cap():
    t = Trace("t", [Step("call", i, "t", "a", "x") for i in range(1, 6)])
    assert Cap(3).first_fire(t).iteration == 3
    assert Cap(8).first_fire(t) is None


@pytest.mark.skipif(not (ROOT / WIGGUM).exists() or not (ROOT / "data" / "runs").is_dir(),
                    reason="needs the wiggum binary and data/runs")
def test_port_agrees_with_wiggum_replay_on_every_recorded_loop():
    loops = load_export(ROOT)
    sample = [lp for lp in loops if lp.has_checks and lp.mode == "shadow"
              and lp.stratum != "pilot"]
    v = against_replay(ROOT, loops, sample)
    assert v["loops_compared"] == len(loops) > 300
    assert v["loops_differ"] == []
    assert v["sums_differ"] == {}
