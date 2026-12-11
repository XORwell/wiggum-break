"""The candidate rules: `first_repeat` and `terse_check: skip` in the Python
port, the count parser of the measurement, and all of it against the binary
on the whole export."""

from pathlib import Path

import pytest

from wiggum_baselines import candidates, candidates_report, report
from wiggum_baselines.counts import failing_count, output_format
from wiggum_baselines.data import load_export
from wiggum_baselines.detectors import WiggumRules, is_terse
from wiggum_baselines.trace import Trace
from wiggum_baselines.validate import WIGGUM

ROOT = Path(__file__).resolve().parents[2]
ALONE = {"idle": None, "same": None, "first_repeat": 1}


def log(iterations, baseline=("T0", "base"), tail=None):
    """iterations: (tree, output) per iteration; the output None is a passing
    check. `tail` is the recorded output of every failing check."""
    ev = [{"type": "check.initial", "data": {"iteration": 0, "passed": False,
                                             "output_hash": baseline[1]}},
          {"type": "workspace.state", "data": {"iteration": 0, "hash": baseline[0]}}]
    for i, (tree, out) in enumerate(iterations, start=1):
        ev.append({"type": "workspace.state", "data": {"iteration": i, "hash": tree}})
        d = {"iteration": i, "passed": out is None, "output_hash": out or "ok"}
        if tail is not None and out is not None:
            d["output_tail"] = tail
        ev.append({"type": "check.result", "data": d})
    return Trace("t", [], ev)


def fire(trace, **kw):
    f = WiggumRules(**kw).first_fire(trace)
    return (f.iteration, f.pattern) if f else None


# --- first_repeat -----------------------------------------------------------

def test_first_repeat_stops_at_the_first_repeated_state():
    assert fire(log([("A", "x"), ("A", "x")]), **ALONE) == (2, "wiggum:first_repeat")


def test_the_repeat_need_not_be_the_iteration_before():
    t = log([("A", "x"), ("B", "y"), ("C", "z"), ("A", "x")])
    assert fire(t, **ALONE) == (4, "wiggum:first_repeat")


def test_the_baseline_is_not_a_state():
    # iteration 1 leaves everything as it was: no repeat; iteration 2 does it again: a repeat
    t = log([("T0", "base"), ("T0", "base")])
    assert fire(log([("T0", "base")]), **ALONE) is None
    assert fire(t, **ALONE) == (2, "wiggum:first_repeat")
    assert fire(t, baseline_is_a_state=True, **ALONE) == (1, "wiggum:first_repeat")


def test_tree_and_output_both_have_to_repeat():
    assert fire(log([("A", "x"), ("A", "y"), ("A", "z")]), **ALONE) is None
    assert fire(log([("A", "x"), ("B", "x")]), **ALONE) is None


def test_a_passing_check_has_no_state():
    assert fire(log([("A", None), ("A", None), ("A", None)]), **ALONE) is None


def test_a_missing_hash_is_no_state():
    assert fire(log([(None, "x"), (None, "x")]), **ALONE) is None


def test_with_the_frozen_rules_the_earlier_rule_names_the_break():
    # nothing changes from the baseline on: no_progress and first_repeat both hold at 2
    assert fire(log([("T0", "base"), ("T0", "base")]), first_repeat=1) == (2, "wiggum:no_progress")
    # the tree changes once: first_repeat at 2, no_progress only at 3
    assert fire(log([("A", "x"), ("A", "x"), ("A", "x")]), first_repeat=1) == \
        (2, "wiggum:first_repeat")
    assert fire(log([("A", "x"), ("A", "x"), ("A", "x")])) == (3, "wiggum:no_progress")


# --- terse_check ------------------------------------------------------------

def test_is_terse():
    assert is_terse("INCOMPLETE") and is_terse("  tests failed, see above\n")
    assert not is_terse("") and not is_terse(None) and not is_terse(" \n")
    assert not is_terse("FAILED (failures=3)") and not is_terse("FAILED\nsomething else")


def test_skip_drops_same_failure_on_a_terse_output_only():
    moving = [("A", "x"), ("B", "x"), ("C", "x"), ("D", "x")]
    assert fire(log(moving, tail="INCOMPLETE")) == (3, "wiggum:same_failure")
    assert fire(log(moving, tail="INCOMPLETE"), terse_skip=True) is None
    assert fire(log(moving, tail="Ran 4 tests in 0.1s\n\nFAILED (failures=4)"),
                terse_skip=True) == (3, "wiggum:same_failure")
    # a log that did not record the output is left to the frozen rules
    assert fire(log(moving), terse_skip=True) == (3, "wiggum:same_failure")


def test_skip_keeps_no_progress():
    idle = [("A", "x"), ("A", "x"), ("A", "x")]
    assert fire(log(idle, tail="INCOMPLETE"), terse_skip=True) == (3, "wiggum:no_progress")


# --- counts -----------------------------------------------------------------

UNITTEST = "x\n----------\nRan 12 tests in 0.003s\n\nFAILED (failures=3, errors=1, skipped=2)\n"


def test_unittest_summary_as_the_last_line():
    assert failing_count(UNITTEST) == 4
    assert failing_count("Ran 1 test in 0.001s\n\nFAILED (errors=1)") == 1
    assert output_format(UNITTEST) == "unittest"


def test_pytest_summary_as_the_last_line():
    assert failing_count("....F\n=========== 1 failed, 4 passed in 0.12s ===========") == 1
    assert failing_count("2 failed, 1 passed, 1 error in 1.02s") == 3
    assert failing_count("===== 2 errors in 0.50s (0:00:01) =====") == 2
    assert output_format("1 failed in 0.1s") == "pytest"


def test_no_count_sooner_than_a_wrong_one():
    # a summary that is not the last line: several suites, the task's own last line
    assert failing_count(UNITTEST + "exercises not passing: 4") is None
    assert output_format(UNITTEST + "exercises not passing: 4") == "label_number"
    # no `Ran N tests` before it, an unknown key, more failures than tests, no failure named
    assert failing_count("FAILED (failures=3)") is None
    assert failing_count("Ran 3 tests in 0.1s\n\nFAILED (crashes=3)") is None
    assert failing_count("Ran 3 tests in 0.1s\n\nFAILED (failures=4)") is None
    assert failing_count("Ran 3 tests in 0.1s\n\nFAILED (skipped=1)") is None
    assert failing_count("5 passed in 0.1s") is None
    assert failing_count("3 failed, 2 frobnicated in 0.1s") is None
    assert failing_count("3 tests failed") is None
    assert failing_count("") is None and failing_count(None) is None
    assert output_format("") == "unrecorded" and output_format("INCOMPLETE") == "terse"
    assert output_format("error on line 12\nstopped") == "other"


# --- against the binary and the DeLoop port, on the export -------------------

@pytest.fixture(scope="module")
def results():
    if not (ROOT / WIGGUM).exists() or not (ROOT / "data" / "runs").is_dir():
        pytest.skip("needs the wiggum binary and data/runs")
    loops = load_export(ROOT)
    shadow = [lp for lp in loops if lp.has_checks and lp.mode == "shadow"]
    sample = [lp for lp in shadow if lp.stratum != "pilot"]
    pilot = [lp for lp in shadow if lp.stratum == "pilot"]
    return candidates.run(ROOT, loops, sample, pilot, ("round1", "round2", "round3"))[0]


def test_every_configuration_agrees_with_wiggum_replay_on_every_loop(results):
    v = results["validation"]
    assert set(v) == set(candidates.CONFIGS)
    for cid, x in v.items():
        assert x["loops_compared"] > 300, cid
        assert x["loops_differ"] == [], cid


def test_first_repeat_has_the_effect_of_the_deloop_port_on_every_loop(results):
    f = results["first_repeat"]
    assert f["deloop_loops_compared"] > 250
    assert f["deloop_differ_in_effect"] == 0
    # where the iteration differs, the port fired on a passing state after the pass
    assert f["deloop_differ_after_pass"] == len(f["deloop_differ"])


def test_no_rule_that_needs_a_repeated_output_breaks_at_a_new_best_count(results):
    for b in results["counts"]["breaks"].values():
        assert b["with_count"] > 0 and b["new_best"] == 0 and b["below_previous"] == 0


def test_the_report_and_the_numbers_are_written_from_the_results(results):
    assert "design data" in candidates_report.markdown(results).splitlines()[0]
    tex = candidates_report.numbers_tex(results)
    assert "\\newcommand{\\CDLoops}{" in tex and "\\BL" not in tex


def test_the_readme_states_the_numbers_of_first_repeat(results):
    readme = ROOT / "README.md"
    if not readme.exists():
        pytest.skip("no README.md")
    assert candidates_report.missing_in_readme(results, readme.read_text()) == []
    assert candidates_report.missing_in_readme(results, "nothing") != []


def test_section_check_with_another_prefix(tmp_path):
    numbers = tmp_path / "n.tex"
    numbers.write_text("\\newcommand{\\CDLoops}{165}\n")
    sec = tmp_path / "s.tex"
    sec.write_text("On \\CDLoops{} loops.\n")
    assert report.check_section(sec, numbers, prefix="CD") == []
    sec.write_text("On \\CDLoops{} loops, \\CDNope{} and 12 more, \\BLLoops.\n")
    problems = report.check_section(sec, numbers, prefix="CD")
    assert any("undefined macro" in p and "CDNope" in p for p in problems)
    assert any("typed by hand" in p and "12" in p for p in problems)
