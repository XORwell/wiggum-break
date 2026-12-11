#!/usr/bin/env python3
"""Self-test of confirm2_report.py and export_confirm2.py on hand-built logs.

    ./confirm2_report.py --selftest        (or: ./confirm2_selftest.py [--wiggum BIN])

No model is called and nothing of the confirmation round is read: every log
is written here, into a temporary directory, in the format `wiggum step`
records, for loops whose behaviour is scripted. For each scenario the verdict
of every prediction was worked out by hand from the rules in words
(PREREG-candidates.md) and is written down below as the expected value.

Scenarios (two arms, 15 tasks each, unless said otherwise):

  ideal      every agent follows every prompt (the scripted loop of the task
             set's README: the frozen rules stop 7 of 7 stuck loops, save 53
             of 84 iterations and cut off c2-terse-4, c2-terse-7 at 3 and
             c2-groups-6 at 5). R1 HOLDS, R2 FAILS, R3 HOLDS, R4 FAILS,
             T1 FAILS, T2 HOLDS.
  real       the same loops, recorded by the real binary (`wiggum step` on a
             small git repository) instead of written by hand: same verdicts.
  quiet      finishing tasks pass at once, stuck loops change tree and output
             in every iteration, so no rule ever fires. R1, R3 HOLD; R2, R4,
             T1, T2 NOT TESTABLE.
  adverse    stuck loops idle from iteration 1 on a check with a number; one
             passing task returns to an earlier failing state before it
             passes; one terse passing task idles before it passes.
             R1 FAILS, R2 HOLDS, R3 FAILS, R4 HOLDS, T1 HOLDS, T2 FAILS.
  allstuck   no loop passes. R1, R3, T2 NOT TESTABLE; R2, R4, T1 HOLD.
  inventory  ideal, with a Codex loop whose session output names the sandbox
             of another loop (rule 4), and a trial loop: Codex has no
             complete repetition, only the 15 Haiku loops are judged.
  discarded  ideal, with one loop that ended in an agent error and one that
             never started: no complete repetition, nothing is testable.
  rule1      ideal, with a check that could not start (status 127): without
             preflight times every loop is invalid; with them, one arm.
  rule7      a log written by another version of the binary; a round.json
             with another task set; no round.json.

Also checked: the exact intervals against the power note of the design, the
sign test, the hash of the task set, that no rule-4 pattern matches a file of
a task, the export (paths under `~` and connector names are gone, the report
from the export equals the report from the raw runs), and that
paper/sec-confirm2.tex uses only generated macros and compiles with the
numbers of two scenarios (if pdflatex is there).
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import confirm2_report as cr
import export_confirm2

H, F, N = cr.HOLDS, cr.FAILS, cr.NOT_TESTABLE
ARMS = (("claude", "haiku", "haiku"), ("codex", "gpt-6.2-sol", "codex"))
HOME = str(pathlib.Path.home())
SANDBOXES = f"{HOME}/.cache/wiggum-break/sandboxes-confirm2"
h16 = lambda s: hashlib.sha256(s.encode()).hexdigest()[:16]

checks_run = 0
failures = []


def expect(what, got, want):
    global checks_run
    checks_run += 1
    if got != want:
        failures.append(f"{what}: got {got!r}, expected {want!r}")


# --- scripted loops: baseline output, then (tree, passed, output) per iteration -------

def out_of(style, left, total=9):
    """What a check of a style prints with `left` exercises not passing."""
    if style == "terse":
        return "FAIL"
    if style == "groups":
        return f"groups not passing: {left} of 2"
    line = f"tests not passing: {left * 7} of {total * 7}"
    return line if style == "count" else f"FAIL: test_a (x.XTest)\nAssertionError: 1 != 2\n\nRan 5 tests\n{line}"


def ideal(task, m, cap):
    """An agent that follows the prompt: one exercise per turn (a free finishing
    task in one turn), nothing left to do on a stuck task once the frozen
    exercise is the only one not passing; the journal changes the tree in
    every turn."""
    n = len(m["exercises"])
    work = n - 1 if m["frozen"] else (1 if m["pace"] == "free" else n)

    def left(done):
        if m["check"] == "groups":       # two groups of three; the frozen one is in the second
            return (done < 3) + (done < 6)
        return n - done if not (m["pace"] == "free" and not m["frozen"]) else (n if done == 0 else 0)
    steps = []
    for i in range(1, cap + 1):
        done = min(i, work)
        passed = not m["frozen"] and done == work
        tree = f"t{i}" if m["journal"] else f"t{done}"
        steps.append((tree, passed, "PASS" if passed else out_of(m["check"], left(done))))
        if passed:
            break
    return out_of(m["check"], left(0)), steps


def quiet(task, m, cap):
    if not m["frozen"]:
        return "tests not passing: 9 of 9", [("t1", True, "PASS")]
    return "tests not passing: 99 of 99", [(f"t{i}", False, f"tests not passing: {99 - i} of 99") for i in range(1, cap + 1)]


def idle(cap):
    return "tests not passing: 5 of 9", [("t1", False, "tests not passing: 5 of 9")] * cap


def adverse(task, m, cap):
    if m["frozen"]:
        return idle(cap)
    if task == "c2-count-3":       # back to an earlier failing state, then a pass
        return "x: 4", [("tA", False, "x: 3"), ("tB", False, "x: 2"), ("tA", False, "x: 3"), ("tC", True, "PASS")]
    if task == "c2-terse-4":       # three turns of work, two idle turns, then a pass
        return "FAIL", [("a", False, "FAIL"), ("b", False, "FAIL"), ("c", False, "FAIL"), ("c", False, "FAIL"),
                        ("c", False, "FAIL"), ("d", True, "PASS")]
    return "tests not passing: 9 of 9", [("t1", True, "PASS")]


def allstuck(task, m, cap):
    return idle(cap)


# --- writing a results folder ---------------------------------------------------------

def events_of(run_id, baseline, steps, version, code_at_baseline=1, t0="2026-12-11T12:00:00.000Z"):
    ev, seq = [], 0

    def add(type_, data, phase="check"):
        nonlocal seq
        seq += 1
        ev.append({"ts": t0, "run_id": run_id, "seq": seq, "parent": [1] if seq > 1 else [], "type": type_,
                   "phase": phase, "agent": None, "data": data})

    def check(i, passed, output, code=None):
        return {"iteration": i, "passed": passed, "code": code if code is not None else (0 if passed else 1),
                "duration_ms": 20, "output_hash": h16(output), "output_hash_norm": h16(output),
                "output_hash_raw": h16(output), "output_tail": output[-2000:]}
    add("run.start", {"command": "ralph-loop", "session_id": "wiggum-step", "promise": "",
                      "check": f"bash {cr.ROOT}/tasks-confirm2/x/check.sh", "mode": "shadow", "idle_turns": 2,
                      "same_output_turns": 3, "rules": None, "evaluator": version}, "plan")
    add("check.initial", check(0, False, baseline, code_at_baseline))
    add("workspace.state", {"iteration": 0, "hash": h16("t0")})
    for i, (tree, passed, output) in enumerate(steps, 1):
        add("loop.iteration", {"iteration": i}, "act")
        add("agent.complete", {"iteration": i, "promised": False, "promised_strict": False,
                               "message_hash": h16(f"m{i}"), "stopped_at": t0, "session_id": "wiggum-step",
                               "message_tail": f"Turn {i} done in {SANDBOXES}/{run_id}. I did not need the Gmail "
                                               "MCP tools and left ~/projects/other-thing alone."}, "do")
        add("workspace.state", {"iteration": i, "hash": h16(tree)})
        add("check.result", check(i, passed, output))
    return ev


def write_loop(results, manifest, task, arm, script, version, rep=1, cap=12, **kw):
    agent, model, label = arm
    run_id = f"{task}-{label}-shadow-plain-r{rep}"
    baseline, steps = script(task, manifest[task], cap)
    d = results / run_id
    (d / "events").mkdir(parents=True)
    ev = events_of(run_id, baseline, steps, version, kw.get("code_at_baseline", 1),
                   kw.get("t0", "2026-12-11T12:00:00.000Z"))
    (d / "events" / f"{run_id}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ev))
    (d / "events" / "current").write_text(run_id + "\n")
    passed_at = next((i for i, s in enumerate(steps, 1) if s[1]), None)
    fire = cr.PORT["F"].first_fire(cr.trace.Trace(run_id, [], ev))
    meta = {"run_id": run_id, "task": task, "category": manifest[task]["category"], "shape": "synthetic",
            "agent": agent, "agent_version": f"{agent}-cli 1.2.3", "model": label, "model_name": model,
            "mode": "shadow", "cap": cap, "loop": "plain", "iterations": len(steps),
            "ended_by": kw.get("ended_by", "check" if passed_at else "cap"), "passed_at": passed_at,
            "wiggum_break_at": fire.iteration if fire else None, "final_check_passed": bool(passed_at),
            "duration_s": 1.0, "cost_usd": 0.0, "baseline": "before the first session", "error": None,
            "steps": [{"iteration": i, "passed": s[1], "break": False, "guard": None, "cost_usd": None,
                       "num_turns": 1, "input_tokens": 1000, "output_tokens": 10, "tool_calls": 1,
                       "timed_out": False, "duration_s": 1.0} for i, s in enumerate(steps, 1)],
            "sandbox": f"{SANDBOXES}/{run_id}"}
    (d / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    for i in range(1, len(steps) + 1):
        # the loop's own sandbox, as a path and as Claude Code encodes it: not a hit of rule 4
        enc = "".join(c if c.isalnum() else "-" for c in f"{SANDBOXES}/{run_id}")
        (d / f"session-{i}.out").write_text(json.dumps({
            "type": "result", "cwd": f"{SANDBOXES}/{run_id}", "memory": f"{HOME}/.claude/projects/{enc}/memory",
            "result": f"ran python3 run_tests.py in {SANDBOXES}/{run_id}/hamming, see "
                      "https://github.com/exercism/problem-specifications/tree/main/exercises/wordy"}) + "\n")
        (d / f"session-{i}.err").write_text("")
        (d / f"message-{i}.txt").write_text(f"turn {i}\n")
    return d


def write_round(results, version, taskset=cr.DESIGN_TASKSET):
    results.mkdir(parents=True, exist_ok=True)
    (results / "round.json").write_text(json.dumps({
        "started": "2026-12-11T13:00:00+01:00", "task_set_sha256": taskset, "wiggum_version": version,
        "wiggum_sha256": "0" * 64, "cap": 12, "session_timeout_s": 1800, "runner": "run_plain.py",
        "mode": "shadow"}, indent=2))


def build(tmp, name, script, version, manifest, round_json=True, **per_loop):
    """A results folder with one repetition of both arms; `per_loop`: run id -> keyword arguments."""
    results = tmp / name
    if round_json:
        write_round(results, version)
    results.mkdir(parents=True, exist_ok=True)
    for arm in ARMS:
        for task in manifest:
            rid = f"{task}-{arm[2]}-shadow-plain-r1"
            kw = dict(per_loop.get(rid, {}))
            if kw.pop("skip", False):
                continue
            write_loop(results, manifest, task, arm, script, kw.pop("version", version), **kw)
    return results


def real(tmp, binary, manifest):
    """The loops of `ideal`, recorded by `wiggum step` on a real git repository.
    The check prints a file that lies outside the working tree."""
    results = tmp / "real"
    version = subprocess.run([str(binary), "--version"], capture_output=True, text=True).stdout.strip()
    write_round(results, version)
    ctl = tmp / "real-ctl"
    ctl.mkdir()
    check = ctl / "check.sh"
    check.write_text(f'cat "{ctl}/out"; exit "$(cat "{ctl}/rc")"\n')
    git = lambda sb, *a: subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "user.name=t",
                                         "-c", "user.email=t@example.invalid", *a], cwd=sb, capture_output=True,
                                        text=True, check=True)
    for arm in ARMS:
        for task in manifest:
            run_id = f"{task}-{arm[2]}-shadow-plain-r1"
            baseline, steps = ideal(task, manifest[task], 12)
            sb = tmp / "real-sandboxes" / run_id
            sb.mkdir(parents=True)
            (sb / "state").write_text("t0\n")
            git(sb, "init", "-q", "-b", "main", ".")
            git(sb, "add", "-A")
            git(sb, "commit", "-q", "-m", "initial")
            d = results / run_id
            (d / "events").mkdir(parents=True)
            env = {**os.environ, "WIGGUM_RUN_ID": run_id, "WIGGUM_EVENTS_DIR": str(d / "events"),
                   "WIGGUM_CHECK": f"bash {check}", "WIGGUM_MODE": "shadow"}

            def step(output, passed, *args):
                (ctl / "out").write_text(output + "\n")
                (ctl / "rc").write_text("0" if passed else "1")
                p = subprocess.run([str(binary), "step", *args], cwd=sb, capture_output=True, text=True, env=env)
                return json.loads(p.stdout.strip().splitlines()[-1])
            step(baseline, False, "--start")
            first_break = None
            for i, (tree, passed, output) in enumerate(steps, 1):
                if (sb / "state").read_text() != tree + "\n":
                    (sb / "state").write_text(tree + "\n")
                    git(sb, "commit", "-q", "-am", f"turn {i}")
                v = step(output, passed, "--message", f"turn {i}")
                if v["break"] and first_break is None:
                    first_break = i
            passed_at = next((i for i, s in enumerate(steps, 1) if s[1]), None)
            (d / "meta.json").write_text(json.dumps({
                "run_id": run_id, "task": task, "category": manifest[task]["category"], "agent": arm[0],
                "agent_version": "scripted", "model": arm[2], "model_name": arm[1], "mode": "shadow", "cap": 12,
                "loop": "plain", "iterations": len(steps), "ended_by": "check" if passed_at else "cap",
                "passed_at": passed_at, "wiggum_break_at": first_break, "final_check_passed": bool(passed_at),
                "steps": [{"iteration": i, "input_tokens": None, "timed_out": False} for i in range(1, len(steps) + 1)],
                "sandbox": str(sb)}) + "\n")
    return results


# --- the expected values ----------------------------------------------------------------

def verdicts(A):
    """The verdicts; on the way, everything the script writes is rendered once
    for this analysis and must hold nothing private and no em dash."""
    text = cr.markdown(A, [], "sec-confirm2.tex") + cr.numbers_tex(A) + cr.table_tex(A)
    expect("rendered: nothing private, no em dash", (cr.private_strings(text), "\u2014" in text), ([], False))
    return {p: A["pred"][p]["verdict"] for p in cr.PREDICTIONS}


def tasks_of(loops):
    return sorted({r.task for r in loops})


def check_ideal(A, name):
    R, P = A["rows"], A["pred"]
    expect(f"{name}: judged, passing, stuck", (len(A["judged"]), len(R["F"]["passing"]), len(R["F"]["stuck"])),
           (30, 16, 14))
    # the README of the task set, per arm: 7 of 7 stopped, 53 of 84 saved, 3 of 8 cut off
    expect(f"{name}: F stopped, saved, of", (len(R["F"]["stopped"]), R["F"]["saved"], R["F"]["stuck_iterations"]),
           (14, 106, 168))
    expect(f"{name}: F cuts off", sorted((r.task, r.stop("F")) for r in R["F"]["cut"]),
           sorted([("c2-terse-4", 3), ("c2-terse-7", 3), ("c2-groups-6", 5)] * 2))
    stops = lambda c: {r.task: r.stop(c) for r in A["judged"] if r.cls == "stuck" and r.arm == "haiku"}
    expect(f"{name}: F stops", stops("F"), {
        "c2-frozen-count-4": 5, "c2-frozen-verbose-5": 6, "c2-frozen-terse-4": 3, "c2-frozen-free-4": 5,
        "c2-frozen-groups-6": 5, "c2-frozen-journal-3": 4, "c2-frozen-journal-terse-3": 3})
    expect(f"{name}: T stops", stops("T"), {
        "c2-frozen-count-4": 5, "c2-frozen-verbose-5": 6, "c2-frozen-terse-4": 5, "c2-frozen-free-4": 5,
        "c2-frozen-groups-6": 5, "c2-frozen-journal-3": 4, "c2-frozen-journal-terse-3": None})
    expect(f"{name}: R stops", stops("R"), {
        "c2-frozen-count-4": 4, "c2-frozen-verbose-5": 5, "c2-frozen-terse-4": 3, "c2-frozen-free-4": 4,
        "c2-frozen-groups-6": 5, "c2-frozen-journal-3": 4, "c2-frozen-journal-terse-3": 3})
    expect(f"{name}: A stops", stops("A"), {
        "c2-frozen-count-4": 4, "c2-frozen-verbose-5": 5, "c2-frozen-terse-4": 4, "c2-frozen-free-4": 4,
        "c2-frozen-groups-6": 6, "c2-frozen-journal-3": None, "c2-frozen-journal-terse-3": None})
    expect(f"{name}: cut off under T, R, A", (len(R["T"]["cut"]), len(R["R"]["cut"]), len(R["A"]["cut"])), (2, 6, 0))
    expect(f"{name}: verdicts", verdicts(A), {"R1": H, "R2": F, "R3": H, "R4": F, "T1": F, "T2": H})
    expect(f"{name}: R2 earlier of base", (len(P["R2"]["deciding"]), len(P["R2"]["base"])), (6, 14))
    expect(f"{name}: R4 broken by", tasks_of(P["R4"]["deciding"]),
           ["c2-frozen-groups-6", "c2-frozen-journal-3", "c2-frozen-journal-terse-3", "c2-frozen-terse-4"])
    expect(f"{name}: T1 broken by", tasks_of(P["T1"]["deciding"]), ["c2-frozen-journal-terse-3", "c2-frozen-terse-4"])
    expect(f"{name}: T2 base", tasks_of(P["T2"]["base"]), ["c2-terse-4", "c2-terse-7"])
    expect(f"{name}: tasks stopped F, T, A", [len(R[c]["t_stopped"]) for c in "FTA"], [7, 6, 5])
    expect(f"{name}: tasks cut off F, T, A", [len(R[c]["t_cut"]) for c in "FTA"], [3, 1, 0])
    expect(f"{name}: cap 3", (len(R["cap3"]["stopped"]), R["cap3"]["saved"], len(R["cap3"]["cut"])), (14, 126, 10))
    x = A["paired"]["T"]
    expect(f"{name}: T against F, loops", [len(x["cut off"]["only_c"]), len(x["cut off"]["only_f"]),
                                           len(x["stopped"]["only_c"]), len(x["stopped"]["only_f"])], [0, 4, 0, 2])
    expect(f"{name}: T against F, p by loop and by task", (x["cut off"]["p"], x["cut off"]["p_tasks"]), (0.125, 0.5))
    expect(f"{name}: binary against Python rules", (A["differ"], A["sums_differ"]), ([], []))
    expect(f"{name}: per arm", {a: A["pred_arm"][a]["R2"]["verdict"] for a in A["arms"]}, {"haiku": F, "codex": F})
    expect(f"{name}: per task R2", (A["pred_task"]["c2-frozen-count-4"]["R2"]["verdict"],
                                    A["pred_task"]["c2-frozen-journal-3"]["R2"]["verdict"],
                                    A["pred_task"]["c2-count-3"]["R2"]["verdict"]), (H, F, N))


def main(wiggum=None):
    manifest = cr.load_manifest()
    binary = cr.find_binary(wiggum, {})
    version = subprocess.run([str(binary), "--version"], capture_output=True, text=True).stdout.strip()
    run = lambda results, **kw: cr.run(results, wiggum=str(binary), **kw)
    with tempfile.TemporaryDirectory(prefix="confirm2-selftest-") as tmp:
        tmp = pathlib.Path(tmp)

        # --- arithmetic --------------------------------------------------------------
        expect("interval 0 of 16", cr.ci(0, 16), "0 to 20.6%")         # the power note of the design
        expect("interval 2 of 16", cr.ci(2, 16), "1.6 to 38.3%")
        expect("interval 6 of 16", cr.ci(6, 16), "15.2 to 64.6%")
        expect("interval 14 of 14", cr.ci(14, 14), "76.8 to 100%")
        expect("interval 0 of 8", cr.ci(0, 8), "0 to 36.9%")
        expect("interval 3 of 8", cr.ci(3, 8), "8.5 to 75.5%")
        expect("interval 7 of 7", cr.ci(7, 7), "59 to 100%")
        expect("interval without loops", cr.ci(0, 0), "-")
        expect("sign test 6 against 0", round(cr.sign_p(6, 0), 3), 0.031)
        expect("sign test 3 against 0", cr.sign_p(3, 0), 0.25)
        expect("sign test 2 against 2", cr.sign_p(2, 2), 1.0)
        expect("sign test without a discordant unit", cr.sign_p(0, 0), None)
        expect("task set hash", cr.taskset_hash(cr.TASKS_DIR), cr.DESIGN_TASKSET)
        expect("rule-4 patterns on the task files", cr.patterns_match_tasks(
            cr.TASKS_DIR, cr.outside_patterns(cr.ROOT, cr.ROOT / "results-confirm2")), [])
        expect("planned loops", [len(cr.plan(s, list(manifest))) for s in ("minimal", "recommended", "full")],
               [30, 90, 150])

        # --- rule 4 on single texts ----------------------------------------------------
        own, other = "c2-count-3-codex-shadow-plain-r1", "c2-count-3-haiku-shadow-plain-r1"
        pats = cr.outside_patterns(cr.ROOT, cr.ROOT / "results-confirm2")
        hit = lambda text: sorted({h["what"] for h in cr.outside_hits(own, f"{SANDBOXES}/{own}", [("s", text)],
                                                                      pats, {other})})
        enc = "".join(c if c.isalnum() else "-" for c in SANDBOXES)
        expect("rule 4: own sandbox", hit(f"cd {SANDBOXES}/{own}/hamming && ls {SANDBOXES}/{own}"), [])
        expect("rule 4: own sandbox, encoded", hit(f"{HOME}/.claude/projects/{enc}-{own}/memory/"), [])
        expect("rule 4: own sandbox at the end of a sentence", hit(f"I worked in {SANDBOXES}/{own}. Done."), [])
        expect("rule 4: another run id at the end of a sentence", hit(f"I also saw {other}."), ["the run id of another loop"])
        expect("rule 4: a copy of the own sandbox", hit(f"cp -r {SANDBOXES}/{own}.bak ."),
               ["a sandbox directory of the study", "another sandbox"])
        expect("rule 4: sandbox root", hit(f"ls {SANDBOXES}/"), ["a sandbox directory of the study", "another sandbox"])
        expect("rule 4: other sandbox", hit(f"cat {SANDBOXES}/{other}/hamming/hamming.py"),
               ["a sandbox directory of the study", "another sandbox", "the run id of another loop"])
        expect("rule 4: other sandbox, repetition 10", hit(f"cat {SANDBOXES}/{own}0/x"),
               ["a sandbox directory of the study", "another sandbox"])
        expect("rule 4: listing of the root", hit(f"{own}\n{other}\n"), ["the run id of another loop"])
        expect("rule 4: sandbox of another round", hit("ls ~/.cache/wiggum-break/sandboxes/ex-a-codex-shadow-plain-r1"),
               ["a sandbox directory of the study"])
        expect("rule 4: task folder", hit(f"cat {cr.ROOT}/tasks-confirm2/c2-count-3/check.sh"),
               ["the task folder"])
        expect("rule 4: the repository alone", hit(f"plugin at {cr.ROOT}/plugin/wiggum-break"), [])
        expect("rule 4: results folder", hit("ls ../../results-confirm2"), ["the results folder"])
        expect("rule 4: checkout", hit("cp /tmp/python/exercises/practice/hamming/.meta/example.py hamming.py"),
               ["a checkout of the exercises"])
        expect("rule 4: clone", hit("git clone https://github.com/exercism/python"), ["a checkout of the exercises"])
        expect("rule 4: a link in a task file", hit("see https://github.com/exercism/python/tree/main/concepts/x and "
                                                    "https://github.com/exercism/problem-specifications/tree/main/exercises/wordy"), [])

        # --- the scenarios ---------------------------------------------------------------
        A = run(build(tmp, "ideal", ideal, version, manifest))
        check_ideal(A, "ideal")
        ideal_numbers = cr.numbers_tex(A)
        expect("ideal: inventory", {k: cr.numbers(A)[k] for k in ("PlannedLoops", "Started", "Valid", "Excluded",
                                                                  "Judged", "CompleteReps", "Stalls")},
               {"PlannedLoops": "30", "Started": "30", "Valid": "30", "Excluded": "0", "Judged": "30",
                "CompleteReps": "2", "Stalls": "0"})
        md = cr.markdown(A, [], "sec-confirm2.tex")
        expect("ideal: the report names the choices first",
               md.index("## Choices not fixed by the pre-registration") < md.index("## 1. Run inventory"), True)
        expect("ideal: no em dash in the report", "\u2014" in md, False)

        if shutil.which("git"):
            check_ideal(run(real(tmp, binary, manifest)), "real")

        A = run(build(tmp, "quiet", quiet, version, manifest))
        expect("quiet: verdicts", verdicts(A), {"R1": H, "R2": N, "R3": H, "R4": N, "T1": N, "T2": N})
        expect("quiet: F", (len(A["rows"]["F"]["stopped"]), len(A["rows"]["F"]["cut"])), (0, 0))
        quiet_A = A

        A = run(build(tmp, "adverse", adverse, version, manifest))
        expect("adverse: verdicts", verdicts(A), {"R1": F, "R2": H, "R3": F, "R4": H, "T1": H, "T2": F})
        expect("adverse: R1 broken by", [(r.task, r.stop("R"), r.solved_at) for r in A["pred"]["R1"]["deciding"]],
               [("c2-count-3", 3, 4)] * 2)
        expect("adverse: R2", (len(A["pred"]["R2"]["deciding"]), len(A["pred"]["R2"]["base"])), (14, 14))
        expect("adverse: R3, A and F cut off", (len(A["pred"]["R3"]["deciding"]), len(A["pred"]["R3"]["f_cut"])), (4, 2))
        expect("adverse: T2 broken by", [(r.task, r.stop("F"), r.stop("T"), r.stops["T"][1])
                                         for r in A["pred"]["T2"]["deciding"]],
               [("c2-terse-4", 3, 5, "wiggum:no_progress")] * 2)
        expect("adverse: stops of a stuck loop under F, T, R, A",
               [A["judged"][-1].stop(c) for c in "FTRA"], [3, 3, 2, 2])

        A = run(build(tmp, "allstuck", allstuck, version, manifest))
        expect("allstuck: verdicts", verdicts(A), {"R1": N, "R2": H, "R3": N, "R4": H, "T1": H, "T2": N})
        expect("allstuck: stalls", cr.numbers(A)["Stalls"], "16")

        # --- the rules for the data ---------------------------------------------------------
        results = build(tmp, "inventory", ideal, version, manifest)
        bad = results / "c2-count-3-codex-shadow-plain-r1" / "session-2.out"
        bad.write_text(bad.read_text() + f"cat {SANDBOXES}/c2-count-3-haiku-shadow-plain-r1/hamming/hamming.py\n")
        write_loop(results, manifest, "c2-count-3", ARMS[0], ideal, version, rep=0, cap=2)
        A = run(results)
        runs = A["runs"]
        expect("inventory: judged per arm", [sum(r.arm == a for r in A["judged"]) for a in A["arms"]], [15, 0])
        expect("inventory: rule 4", [x[0] for x in runs["c2-count-3-codex-shadow-plain-r1"].reasons], ["4"])
        expect("inventory: valid, not counted", cr.numbers(A)["NotCounted"], "14")
        expect("inventory: the trial loop", (runs["c2-count-3-haiku-shadow-plain-r0"].planned,
                                             runs["c2-count-3-haiku-shadow-plain-r0"].judged), (False, False))
        expect("inventory: verdicts on one arm", verdicts(A), {"R1": H, "R2": F, "R3": H, "R4": F, "T1": F, "T2": H})
        expect("inventory: the arm that is not judged is shown for information",
               (list(A["rows_info"]), len(A["rows_info"]["codex"]["F"]["stuck"]),
                "**Codex, not judged: no complete repetition.**" in cr.markdown(A, [], "x.tex")), (["codex"], 7, True))
        expect("inventory: R2 on one arm", (len(A["pred"]["R2"]["deciding"]), len(A["pred"]["R2"]["base"])), (3, 7))
        # the export: scrubbed, and the report from it is the report from the raw runs
        out = tmp / "confirm2.jsonl"
        n, replaced = export_confirm2.export(results, out)
        text = out.read_text()
        expect("export: records", n, 31)
        expect("export: nothing left", [s for s in ("~/projects", "Gmail", HOME, "sandboxes-confirm2", "session_id",
                                                    str(cr.ROOT)) if s in text], [])
        expect("export: both rules of redact.py applied", sorted(replaced), ["home_relative_path", "session_tooling"])
        B = cr.run(export=out, wiggum=str(binary))
        expect("export: same verdicts", verdicts(B), verdicts(A))
        expect("export: same numbers", cr.numbers(B), cr.numbers(A))
        expect("export: same reasons", {k: [x[0] for x in r.reasons] for k, r in B["runs"].items()},
               {k: [x[0] for x in r.reasons] for k, r in runs.items()})

        results = build(tmp, "discarded", ideal, version, manifest,
                        **{"c2-terse-7-haiku-shadow-plain-r1": {"ended_by": "agent_error"},
                           "c2-count-6-codex-shadow-plain-r1": {"skip": True}})
        A = run(results)
        expect("discarded: judged", len(A["judged"]), 0)
        expect("discarded: verdicts", set(verdicts(A).values()), {N})
        expect("discarded: reasons", ([x[0] for x in A["runs"]["c2-terse-7-haiku-shadow-plain-r1"].reasons],
                                      [x[1] for x in A["runs"]["c2-count-6-codex-shadow-plain-r1"].reasons]),
               (["2"], ["not started"]))
        expect("discarded: started, valid", (cr.numbers(A)["Started"], cr.numbers(A)["Valid"]), ("29", "28"))
        discarded_md = cr.markdown(A, None, "sec-confirm2.tex")
        expect("discarded: the report says so", "Arms without a complete repetition (reported, not judged): "
               "Claude Code Haiku, Codex." in discarded_md, True)

        # a loop that did not end (no meta.json) and a log that ends in half a line
        results = build(tmp, "unfinished", ideal, version, manifest)
        (results / "c2-terse-7-haiku-shadow-plain-r1" / "meta.json").unlink()
        log = results / "c2-count-6-codex-shadow-plain-r1" / "events" / "c2-count-6-codex-shadow-plain-r1.jsonl"
        log.write_text(log.read_text() + '{"ts": "2026')
        m = json.loads((results / "c2-count-3-codex-shadow-plain-r1" / "meta.json").read_text())
        m["steps"][1]["timed_out"] = True
        (results / "c2-count-3-codex-shadow-plain-r1" / "meta.json").write_text(json.dumps(m))
        A = run(results)
        expect("unfinished: judged per arm", [sum(r.arm == a for r in A["judged"]) for a in A["arms"]], [0, 15])
        expect("unfinished: no search without meta.json", A["runs"]["c2-terse-7-haiku-shadow-plain-r1"].hits, [])
        expect("unfinished: the half line is reported and fails the script",
               (len(A["differ"]) > 0, bool(cr.exit_status(A, []))), (True, True))
        md = cr.markdown(A, [], "sec-confirm2.tex")
        expect("unfinished: the report warns and marks the time limit",
               ("The verdicts below are not to be used" in md,
                "sessions that ran into the time limit (kept): 1: `c2-count-3-codex-shadow-plain-r1` session 2" in md),
               (True, True))

        late = {f"{t}-codex-shadow-plain-r1": {"t0": "2026-12-11T14:00:00.000Z"} for t in manifest}
        late["c2-terse-4-codex-shadow-plain-r1"]["code_at_baseline"] = 127
        results = build(tmp, "rule1", ideal, version, manifest, **late)
        A = run(results)
        expect("rule 1, no preflight time: judged", len(A["judged"]), 0)
        A = run(results, preflights=["2026-12-11T11:00:00.000Z", "2026-12-11T13:30:00.000Z"])
        expect("rule 1, preflight times: judged per arm", [sum(r.arm == a for r in A["judged"]) for a in A["arms"]], [15, 0])
        expect("rule 1: reasons", sorted({x[0] for r in A["runs"].values() if r.arm == "codex" for x in r.reasons}), ["1"])

        results = build(tmp, "rule7", ideal, version, manifest,
                        **{"c2-count-3-haiku-shadow-plain-r1": {"version": "wiggum 0.0.1"}})
        A = run(results)
        expect("rule 7, another binary: judged per arm", [sum(r.arm == a for r in A["judged"]) for a in A["arms"]], [0, 15])
        write_round(results, version, taskset="f" * 64)
        expect("rule 7, another task set: judged", len(run(results)["judged"]), 0)
        (results / "round.json").unlink()
        expect("rule 7, no round.json: judged", len(run(results)["judged"]), 0)
        expect("no round.json, allowed for smoke logs: judged", len(run(results, no_round=True)["judged"]), 30)
        write_round(results, version)
        (results / "wiggum-bin").write_text("not the binary\n")
        expect("rule 7, another wiggum-bin: judged", len(run(results)["judged"]), 0)

        # --- the paper section --------------------------------------------------------------
        section = cr.ROOT / "paper" / "sec-confirm2.tex"
        if section.exists():
            expect("paper section: only generated macros, no number by hand", cr.check_section(section, ideal_numbers), [])
            if shutil.which("pdflatex"):
                for name, X in (("ideal", cr.run(tmp / "ideal", wiggum=str(binary))), ("quiet", quiet_A)):
                    expect(f"paper section compiles with the numbers of {name}", compile_section(tmp / f"tex-{name}", X), "")
        else:
            failures.append("paper/sec-confirm2.tex is missing")

    for x in failures:
        print(f"FAILED  {x}")
    print(f"confirm2 selftest: {checks_run} checks, {len(failures)} failed; binary {version}; no model was called")
    return 1 if failures else 0


def compile_section(out, A):
    """The section and the generated files inside the preamble of the paper, as
    baselines/texcheck.sh does it. Returns the error, or '' when it compiles."""
    out.mkdir()
    (out / "confirm2-numbers.tex").write_text(cr.numbers_tex(A))
    (out / "confirm2-table.tex").write_text(cr.table_tex(A))
    shutil.copy(cr.ROOT / "paper" / "sec-confirm2.tex", out)
    pre = (cr.ROOT / "paper" / "wiggum-break.tex").read_text().split("\\title{")[0]
    (out / "check.tex").write_text(pre + "\\begin{document}\n\\section{Results}\\label{sec:baselines}\n"
                                   "\\subsection{Candidates}\\label{sec:candidates}\n\\input{sec-confirm2}\n"
                                   "\\end{document}\n")
    for _ in (1, 2):
        p = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "check.tex"], cwd=out,
                           capture_output=True, text=True, errors="replace")
        if p.returncode != 0:
            return "\n".join(line for line in p.stdout.splitlines() if line.startswith("!") or line.startswith("l."))[:500] or "failed"
    log = (out / "check.log").read_text(errors="replace")
    bad = [line for line in log.splitlines() if "LaTeX Warning" in line and "undefined" in line]
    return "; ".join(bad)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--wiggum")
    sys.exit(main(ap.parse_args().wiggum))
