import json

from wiggum_baselines import report
from wiggum_baselines.data import Loop
from wiggum_baselines.trace import codex_session_steps, external_steps, transcript_steps


def loop():
    ev = [
        {"type": "check.initial", "data": {"iteration": 0, "passed": False, "output_hash": "b"}},
        {"type": "workspace.state", "data": {"iteration": 0, "hash": "T0"}},
        {"type": "agent.complete", "data": {"iteration": 1, "message_tail": "blocked"}},
        {"type": "workspace.state", "data": {"iteration": 1, "hash": "T0"}},
        {"type": "check.result", "data": {"iteration": 1, "passed": False, "output_hash": "raw",
                                          "output_hash_norm": "norm"}},
    ]
    return Loop(raw={}, set="s", run_id="r", task="t", agent="a", mode="shadow", kind="plugin",
                task_set="", iterations=1, ended_by="cap", events=ev,
                checks={1: ev[4]["data"]}, states={0: "T0", 1: "T0"},
                completes={1: ev[2]["data"]})


def test_external_mapping_uses_tree_and_normalised_check_output_and_no_baseline():
    (s,) = external_steps(loop())
    assert (s.kind, s.iteration, s.action, s.observation) == ("call", 1, "tree:T0", "fail:norm")


def test_transcript_mapping():
    assert [s.kind for s in transcript_steps(loop(), True)] == ["prompt", "text"]
    (s,) = transcript_steps(loop(), False)
    assert s.text == "blocked"


def test_codex_session(tmp_path):
    items = [
        {"type": "thread.started"},
        {"type": "item.started", "item": {"type": "command_execution", "command": "ls"}},
        {"type": "item.completed", "item": {"type": "command_execution", "command": "ls",
                                            "aggregated_output": "a\n", "exit_code": 0}},
        {"type": "item.completed", "item": {"type": "file_change", "status": "completed",
                                            "changes": [{"path": "/x/a.py", "kind": "update"}]}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "done"}},
    ]
    f = tmp_path / "session-loop1-1.out"
    f.write_text("\n".join(json.dumps(i) for i in items))
    steps = codex_session_steps(f, 1)
    assert [(s.kind, s.tool) for s in steps] == [("call", "shell"), ("call", "file_change"),
                                                 ("text", "")]
    assert steps[0].action == "ls" and steps[0].observation == "exit 0\na\n"


def test_section_check_finds_typed_numbers_and_unknown_macros(tmp_path):
    numbers = tmp_path / "n.tex"
    numbers.write_text("\\newcommand{\\BLLoops}{165}\n")
    sec = tmp_path / "s.tex"
    sec.write_text("% 12 in a comment\n\\section{X}\\label{sec:b2}\n"
                   "On \\BLLoops{} loops, see \\url{https://arxiv.org/abs/2610.19376} and "
                   "\\code{v1.68.0}.\n")
    assert report.check_section(sec, numbers) == []
    sec.write_text("On 165 loops \\BLNope{} said so.\n")
    problems = report.check_section(sec, numbers)
    assert any("undefined macro" in p for p in problems)
    assert any("typed by hand" in p and "165" in p for p in problems)
