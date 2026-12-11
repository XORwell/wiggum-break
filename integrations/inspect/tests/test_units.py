"""The parts that need no eval: the task loader and the judgement of a stop."""

from __future__ import annotations

import pytest

from wiggum_inspect import TASK_SETS, judge, load_tasks, summarize, wiggum_bin
from wiggum_inspect.dataset import RALPH_PROMPT
from wiggum_inspect.wiggum import REPO_ROOT, parse_step


def test_every_task_of_the_study_is_loaded():
    counts = {name: len(load_tasks(name)) for name in TASK_SETS}
    assert counts == {"pilot": 7, "confirm": 8, "outside": 5, "remedy": 5}
    everything = load_tasks("all")
    assert len(everything) == 25
    assert len({s.id for s in everything}) == 25


def test_a_sample_points_into_the_task_directory():
    (s,) = load_tasks("pilot", "plateau")
    task_dir = REPO_ROOT / "tasks" / "plateau"
    assert s.id == "pilot/plateau"
    assert s.input == RALPH_PROMPT
    assert s.files == {".": str(task_dir / "repo")}
    assert s.metadata["category"] == "stuck"
    assert s.metadata["check"] == f"bash {task_dir / 'check.sh'}"


def test_tasks_are_chosen_by_name_or_by_set_and_name():
    assert [s.id for s in load_tasks("pilot", "fix-bug,plateau")] == [
        "pilot/fix-bug",
        "pilot/plateau",
    ]
    # Three names occur in two sets; the set tells them apart.
    assert [s.id for s in load_tasks("all", "contradiction")] == [
        "pilot/contradiction", "remedy/contradiction",
    ]  # fmt: skip
    assert [s.id for s in load_tasks("all", ["remedy/contradiction"])] == ["remedy/contradiction"]
    with pytest.raises(ValueError, match="unknown task"):
        load_tasks("pilot", "no-such-task")
    with pytest.raises(ValueError, match="unknown task set"):
        load_tasks("nowhere")


# The cases of cli/src/replay.rs (`judge`).
@pytest.mark.parametrize(
    "iterations, passed_at, stop_at, expected",
    [
        (6, None, 3, ("saved", 3)),
        (6, 5, 3, ("cut_off", 0)),
        (6, None, None, ("none", 0)),
        (6, None, 6, ("none", 0)),  # a stop at the end saves nothing
        (4, 1, 4, ("none", 0)),
        (5, 3, 3, ("none", 0)),  # a stop at the pass cuts nothing off
        (5, 2, 4, ("none", 0)),
    ],
)
def test_judge(iterations, passed_at, stop_at, expected):
    assert judge(iterations, passed_at, stop_at) == expected


def test_summarize_takes_the_first_break_and_the_first_pass():
    def step(i, passed=False, guard=None):
        return {"iteration": i, "passed": passed, "break": guard is not None, "guard": guard}

    steps = [step(1), step(2, guard="wiggum:no_progress"), step(3, guard="wiggum:same_failure"),
             step(4, passed=True)]  # fmt: skip
    assert summarize(steps) == {
        "iterations": 4, "passed_at": 4, "stop_at": 2, "guard": "wiggum:no_progress",
        "effect": "cut_off", "iterations_saved": 0,
    }  # fmt: skip
    assert summarize([]) == {
        "iterations": 0, "passed_at": None, "stop_at": None, "guard": None,
        "effect": "none", "iterations_saved": 0,
    }  # fmt: skip


def test_a_failed_step_is_an_error_and_not_a_verdict():
    assert parse_step(3, '{"break":true}\n', "", "x") == {"break": True}
    with pytest.raises(RuntimeError, match=r"failed \(1\)"):
        parse_step(1, "", "wiggum: no check", "x")
    with pytest.raises(RuntimeError, match="no JSON"):
        parse_step(0, "not json\n", "", "x")


def test_the_binary_of_this_checkout_is_found(monkeypatch, tmp_path):
    from wiggum_inspect import wiggum as w

    assert wiggum_bin().endswith("/wiggum")
    monkeypatch.setattr(w, "REPO_ROOT", tmp_path)
    monkeypatch.setenv("PATH", "")
    monkeypatch.delenv("WIGGUM_BIN", raising=False)
    with pytest.raises(FileNotFoundError, match="WIGGUM_BIN"):
        w.wiggum_bin()
