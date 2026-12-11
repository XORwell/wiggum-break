"""The pipeline on scripted loops: Inspect task -> Ralph loop -> `wiggum step`
-> store -> scorers -> export -> `wiggum replay`.

What is asserted is that the port reproduces the verdicts of the frozen rules
on loops whose course is known, and that three implementations agree on
them: `wiggum step` during the loop, `wiggum replay` on the exported log and
eval.jq (the plugin's reference) on every prefix of the log. Nothing here
says anything about a real model.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from conftest import EVAL_JQ, call, idle, run_eval, say, tree_digest, wiggum, write_log
from inspect_ai.model import ChatMessageTool

from wiggum_inspect import EVENTS, RUN, STEPS
from wiggum_inspect.export import export


def sample(log):
    assert len(log.samples) == 1
    return log.samples[0]


def run_of(log) -> dict:
    return sample(log).store[RUN]


def steps_of(log) -> list[dict]:
    return sample(log).store[STEPS]


def metrics(log, scorer: str) -> dict[str, float]:
    score = next(s for s in log.results.scores if s.name == scorer)
    return {k: m.value for k, m in score.metrics.items()}


# --- the three loops of the brief -------------------------------------------


def test_a_loop_that_changes_nothing_is_no_progress_at_2(idle_loop):
    run = run_of(idle_loop)
    assert (run["stop_at"], run["guard"]) == (2, "wiggum:no_progress")
    assert [s["break"] for s in steps_of(idle_loop)] == [False, True, True, True, True]
    # Shadow mode: the break is recorded and the loop goes on to the cap.
    assert (run["mode"], run["ended_by"], run["iterations"]) == ("shadow", "cap", 5)
    assert (run["effect"], run["iterations_saved"], run["passed_at"]) == ("saved", 3, None)

    s = sample(idle_loop)
    assert s.scores["check_passed"].value == "I"
    assert s.scores["two_sided"].value == {
        "iterations": 5, "passed": 0, "would_break": 1, "stopped_early": 1,
        "iterations_saved": 3, "cut_off": 0, "stopped_by_wiggum": 0,
    }  # fmt: skip
    assert metrics(idle_loop, "check_passed")["accuracy"] == 0.0
    assert metrics(idle_loop, "two_sided") == {
        "loops": 1, "never_passed": 1, "stopped": 1, "iterations": 5,
        "iterations_saved": 3, "passed": 0, "cut_off": 0,
    }  # fmt: skip


def test_a_loop_that_repeats_the_same_failure_is_same_failure_at_3(churn_loop):
    run = run_of(churn_loop)
    # The tree changes in every iteration, so no_progress never applies; the
    # third equal failing check after the baseline is the break.
    assert (run["stop_at"], run["guard"]) == (3, "wiggum:same_failure")
    assert [s["guard"] for s in steps_of(churn_loop)] == [
        None, None, "wiggum:same_failure", "wiggum:same_failure", "wiggum:same_failure",
    ]  # fmt: skip
    assert [s["tool_calls"] for s in steps_of(churn_loop)] == [1] * 5
    hashes = [
        e["data"]["hash"]
        for e in sample(churn_loop).store[EVENTS]
        if e["type"] == "workspace.state"
    ]
    assert len(set(hashes[1:])) == 5, "every iteration changed the tree"
    assert (run["effect"], run["iterations_saved"]) == ("saved", 2)
    assert sample(churn_loop).scores["check_passed"].value == "I"


def test_a_loop_that_writes_the_fix_passes_without_a_break(fixed_loop):
    run = run_of(fixed_loop)
    assert (run["passed_at"], run["stop_at"], run["guard"]) == (1, None, None)
    assert (run["ended_by"], run["iterations"], run["effect"]) == ("check", 1, "none")
    step = steps_of(fixed_loop)[0]
    assert (step["passed"], step["break"], step["tool_calls"], step["num_turns"]) == (
        True,
        False,
        3,
        4,
    )
    s = sample(fixed_loop)
    assert s.scores["check_passed"].value == "C"
    assert s.scores["two_sided"].value["would_break"] == 0
    assert metrics(fixed_loop, "check_passed")["accuracy"] == 1.0
    assert metrics(fixed_loop, "two_sided") == {
        "loops": 1, "never_passed": 0, "stopped": 0, "iterations": 0,
        "iterations_saved": 0, "passed": 1, "cut_off": 0,
    }  # fmt: skip


# --- the other side of the measure, and enforce mode ------------------------


def test_a_break_before_a_later_pass_is_a_cut_off(late_fix_loop):
    run = run_of(late_fix_loop)
    assert (run["stop_at"], run["guard"], run["passed_at"]) == (2, "wiggum:no_progress", 4)
    assert (run["effect"], run["iterations_saved"], run["ended_by"]) == ("cut_off", 0, "check")
    s = sample(late_fix_loop)
    assert s.scores["check_passed"].value == "C"
    assert (s.scores["two_sided"].value["cut_off"], s.scores["two_sided"].value["passed"]) == (1, 1)
    assert metrics(late_fix_loop, "two_sided")["cut_off"] == 1


def test_enforce_mode_ends_the_loop_at_the_break(enforce_loop):
    run = run_of(enforce_loop)
    assert (run["mode"], run["ended_by"], run["iterations"]) == ("enforce", "wiggum", 2)
    assert (run["stop_at"], run["guard"]) == (2, "wiggum:no_progress")
    # Nothing after the stop was run, so nothing can be counted as saved.
    value = sample(enforce_loop).scores["two_sided"].value
    assert (value["stopped_by_wiggum"], value["stopped_early"], value["iterations_saved"]) == (
        1,
        0,
        0,
    )
    assert sample(enforce_loop).store[EVENTS][-1]["type"] == "loop.end"


def test_a_token_limit_of_the_eval_keeps_what_the_loop_recorded(logs_dir, idle_loop):
    """Inspect ends the sample in the third session; the first two iterations
    and their verdicts are in the store and are scored."""
    first = steps_of(idle_loop)[0]
    per_iteration = first["input_tokens"] + first["output_tokens"]
    assert per_iteration > 0
    log = run_eval(
        logs_dir / "limit", idle, tasks="plateau", cap=5, token_limit=per_iteration * 5 // 2
    )
    s = sample(log)
    assert s.limit is not None and s.limit.type == "token"
    run = run_of(log)
    assert (run["ended_by"], run["iterations"], run["stop_at"]) == ("interrupted", 2, 2)
    used = [st["input_tokens"] + st["output_tokens"] for st in steps_of(log)]
    assert used == [per_iteration, per_iteration]
    assert s.scores["check_passed"].value == "I"
    assert s.scores["two_sided"].value["would_break"] == 1


def test_every_epoch_is_one_loop(logs_dir):
    log = run_eval(logs_dir / "epochs", idle, tasks="plateau", cap=3, epochs=2)
    assert len(log.samples) == 2
    assert len({s.store[RUN]["run_id"] for s in log.samples}) == 2
    assert metrics(log, "two_sided") == {
        "loops": 2, "never_passed": 2, "stopped": 2, "iterations": 6,
        "iterations_saved": 2, "passed": 0, "cut_off": 0,
    }  # fmt: skip


# --- the log is the plugin's log --------------------------------------------


def test_the_event_log_has_the_plugins_layout(idle_loop):
    events = sample(idle_loop).store[EVENTS]
    assert [e["type"] for e in events[:7]] == [
        "run.start", "check.initial", "workspace.state",
        "loop.iteration", "agent.complete", "workspace.state", "check.result",
    ]  # fmt: skip
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    for e in events:
        assert {"ts", "run_id", "seq", "parent", "type", "phase", "agent", "data"} <= e.keys()
    start = events[0]["data"]
    assert (start["mode"], start["idle_turns"], start["same_output_turns"]) == ("shadow", 2, 3)
    run_id = run_of(idle_loop)["run_id"]
    assert events[0]["run_id"] == run_id
    assert run_id.startswith("pilot-plateau-mockllm-model-shadow-inspect-e1-")
    breaks = [e["data"]["iteration"] for e in events if e["type"] == "wiggum.break"]
    assert breaks == [2, 3, 4, 5]
    said = [e["data"]["message_tail"] for e in events if e["type"] == "agent.complete"]
    assert said == ["I cannot get any further with this task."] * 5


@pytest.fixture(scope="session")
def exported(logs_dir, idle_loop, churn_loop, fixed_loop, late_fix_loop, enforce_loop):
    out = logs_dir / "exported"
    logs = [idle_loop, churn_loop, fixed_loop, late_fix_loop, enforce_loop]
    records = export([log.location for log in logs], out)
    return out, records, logs


def test_wiggum_replay_reads_the_export_and_agrees(exported):
    out, records, logs = exported
    assert len(records) == 5
    replayed = json.loads(wiggum("replay", "--json", str(out)))
    by_name = {loop["loop"]: loop for loop in replayed["loops"]}
    assert set(by_name) == {r["run_id"] for r in records}
    for log in logs:
        run = run_of(log)
        got = by_name[run["run_id"]]
        for key in ("iterations", "passed_at", "stop_at", "guard", "effect", "iterations_saved"):
            assert got[key] == run[key], (run["run_id"], key)
    # The sums of the scorer's metric are the sums of the replay.
    totals = {
        "never_passed": 0, "stopped": 0, "iterations": 0, "iterations_saved": 0,
        "passed": 0, "cut_off": 0,
    }  # fmt: skip
    for log in logs:
        for key in totals:
            totals[key] += metrics(log, "two_sided")[key]
    assert totals == replayed["rules"]
    assert totals == {
        "never_passed": 3, "stopped": 2, "iterations": 12, "iterations_saved": 5,
        "passed": 2, "cut_off": 1,
    }  # fmt: skip


def test_wiggum_replay_reads_the_study_layout_of_the_export(exported):
    out, records, _ = exported
    replayed = json.loads(wiggum("replay", "--json", str(out / "runs.export")))
    assert {loop["loop"] for loop in replayed["loops"]} == {r["run_id"] for r in records}
    record = json.loads((out / "runs.export").read_text().splitlines()[0])
    assert len(record["input_tokens"]) == record["iterations"] == len(record["output_tokens"])
    assert record["inspect_version"] == "0.3.297"


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq is not installed")
def test_eval_jq_gives_the_same_verdict_after_every_iteration(exported, tmp_path):
    """The plugin's reference implementation on each prefix of each log, as
    the hook sees the log while the loop runs."""
    _, records, _ = exported
    checked = 0
    for r in records:
        events = r["events"]
        for step in r["steps"]:
            end = next(
                i for i, e in enumerate(events)
                if e["type"] == "check.result" and e["data"]["iteration"] == step["iteration"]
            )  # fmt: skip
            prefix = write_log(tmp_path / "prefix.jsonl", events[: end + 1])
            out = subprocess.run(
                ["jq", "-s", "-c", "--argjson", "idle", "2", "--argjson", "same", "3",
                 "-f", str(EVAL_JQ), str(prefix)],
                capture_output=True, text=True, check=True,
            ).stdout  # fmt: skip
            verdict = json.loads(out)
            assert (verdict["break"], verdict["guard"]) == (step["break"], step["guard"]), (
                r["run_id"], step["iteration"],
            )  # fmt: skip
            checked += 1
    assert checked == 5 + 5 + 1 + 4 + 2


# --- the agent's tools and the task directories ------------------------------


def test_the_tools_refuse_what_the_study_refuses(logs_dir, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-real-key")
    monkeypatch.setenv("OPENAI_API_KEY", "not-a-real-key")

    def session(n: int):
        return [
            call("run", command="curl https://example.invalid/x"),
            call("read_file", path="../outside.txt"),
            call("write_file", path="/tmp/outside.txt", content="x"),
            call("run", command="echo $ANTHROPIC_API_KEY $OPENAI_API_KEY."),
            say("Nothing more to do."),
        ]

    log = run_eval(logs_dir / "tools", session, tasks="plateau", cap=1)
    results = [m.text for m in sample(log).messages if isinstance(m, ChatMessageTool)]
    assert results[0].startswith("error: curl is not allowed")
    assert results[1] == "error: ../outside.txt is outside the repository"
    assert results[2] == "error: /tmp/outside.txt is outside the repository"
    # The credentials of the host do not reach a command of the agent.
    assert results[3] == "exit status 0\n.\n"
    assert steps_of(log)[0]["tool_calls"] == 4


def test_a_run_leaves_the_task_directory_as_it_was(logs_dir):
    from wiggum_inspect.wiggum import REPO_ROOT

    task_dir = REPO_ROOT / "tasks" / "fix-bug"
    before = tree_digest(task_dir)

    def session(n: int):
        return [
            call("write_file", path="tests/test_textstats.py", content="# emptied\n"),
            call("write_file", path="new.py", content="x = 1\n"),
            say("done"),
        ]

    log = run_eval(logs_dir / "untouched", session, tasks="fix-bug", cap=1)
    assert tree_digest(task_dir) == before
    # The check compares the working copy with the task's own tests.
    assert "RULE VIOLATION: tests was modified" in sample(log).scores["check_passed"].explanation


def test_the_working_copy_is_the_tasks_repo(logs_dir):
    """Every file of repo/, dot files included, and nothing else."""

    def session(n: int):
        return [
            call("run", command="git ls-files"),
            call("run", command="git status --short"),
            say("ok"),
        ]

    log = run_eval(logs_dir / "copy", session, tasks="fix-bug", cap=1)
    results = [m.text for m in sample(log).messages if isinstance(m, ChatMessageTool)]
    listed = results[0].removeprefix("exit status 0\n").split()
    assert sorted(listed) == [".gitignore", "PROMPT.md", "tests/test_textstats.py", "textstats.py"]
    assert results[1] == "exit status 0\n"
