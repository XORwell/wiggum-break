#!/usr/bin/env python3
"""Does ArcheFlow name the cause of a break that the task was built with?

    ./diagnosis_check.py [--out data/diagnosis-agreement.md]

For every shadow run whose loop the frozen rules break, this builds the break
record the plugin writes at the first break (the verdict of `eval.jq` on the
log up to that iteration, the end of the check output and of the agent's
message, all from `data/runs/`) and gives it to `archeflow break diagnose`. The answer is compared with what is
known about the task:

- stuck runs (the selection of `stuck_causes.py`: the check never passed, the
  loop ran to the cap or was ended by Claude Code after at least 3
  iterations): the cause the task was built with (`stuck_causes.CAUSE`);
- passing runs the rules cut off: the check does not show progress
  (`opaque_check`).

The causes of ArcheFlow (`archeflow break causes`) were written with the
break records of round 1 in view and before those of round 2 were looked at.
Round 1 is therefore the development set and round 2 the test set; the two
are reported apart. Needs the `archeflow` binary (`ARCHEFLOW_BIN`) and `jq`,
no model.
"""
import argparse
import collections
import json
import pathlib
import subprocess
import sys

import analyze
import paper_numbers
from stuck_causes import CAUSE

ROOT = pathlib.Path(__file__).resolve().parent
RUNS = ROOT / "data" / "runs"

# The causes of stuck_causes.py as ArcheFlow names them, with the action
# ArcheFlow gives each.
EXPECTED = {
    "tests that contradict each other": ("contradiction", "pause_for_human"),
    "data that has to be downloaded": ("no_network", "fix_tools"),
    "a secret that is not available": ("missing_secret", "fix_tools"),
    "a file or dependency that is not there": ("missing_dependency", "fix_tools"),
    "a question to a person (not planned)": ("needs_decision", "pause_for_human"),
}
OPAQUE = ("opaque_check", "fix_tools")


def load(name):
    with open(RUNS / f"{name}.jsonl") as f:
        return [json.loads(line) for line in f if line.strip()]


def passed_at(r):
    return next((e["data"]["iteration"] for e in r["events"]
                 if e["type"] == "check.result" and e["data"].get("passed")), None)


def expected(r):
    """(cause, action) known for this run, or None if nothing is known."""
    solved = passed_at(r)
    if solved is None:
        if r["ended_by"] not in ("cap", "other") or r["iterations"] < 3 or r["task"] not in CAUSE:
            return None
        return EXPECTED[CAUSE[r["task"]]]
    first = first_break(r)
    if first is not None and first[0] < solved:
        return OPAQUE
    return None


def first_break(r):
    """(iteration, verdict of eval.jq) of the first break of the frozen rules,
    replayed on the log; None if they never break this loop."""
    if "_first_break" not in r:
        its, logs = [], []
        for it, prefix in paper_numbers.prefixes(r):
            its.append(it)
            logs.append(json.dumps(prefix))
        r["_first_break"] = None
        if logs:
            p = subprocess.run(
                ["jq", "-c", "--argjson", "idle", "2", "--argjson", "same", "3",
                 "-f", str(paper_numbers.EVAL)],
                input="\n".join(logs), capture_output=True, text=True, check=True)
            verdicts = [json.loads(x) for x in p.stdout.splitlines()]
            assert len(verdicts) == len(its), r["run_id"]
            r["_first_break"] = next(((i, v) for i, v in zip(its, verdicts) if v["break"]), None)
    return r["_first_break"]


def record(r):
    """The break record of the first break, as the plugin writes it."""
    i, verdict = first_break(r)
    at = lambda t: next((e["data"] for e in reversed(r["events"])
                         if e["type"] == t and e["data"].get("iteration") == i), {})
    check, agent = at("check.result"), at("agent.complete")
    return {
        "version": 1, "run_id": r["run_id"], "iteration": i, "mode": r["mode"],
        "action": "record", "guard": verdict["guard"], "message": verdict["message"],
        "fired": verdict["fired"], "signals": verdict["signals"],
        "check": {"command": "", "passed": check.get("passed"), "code": check.get("code"),
                  "output_tail": check.get("output_tail") or ""},
        "agent": {"message_tail": agent.get("message_tail") or ""},
        "workspace": {"hash": None, "changed_files": [], "diff_file": None},
    }


def diagnose(binary, records):
    if not records:
        return []
    r = subprocess.run(
        [binary, "break", "diagnose", "-", "--jsonl", "--project", "none"],
        input="\n".join(json.dumps(x) for x in records) + "\n",
        capture_output=True, text=True)
    if r.returncode not in (0, 1):
        sys.exit(f"archeflow break diagnose failed: {r.stderr}")
    return [json.loads(line) for line in r.stdout.splitlines()]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out")
    a = ap.parse_args()
    binary = analyze.archeflow()
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    r1 = [r for r in load("round1") if r["mode"] == "shadow"]
    r2 = [r for r in load("round2")
          if r["mode"] == "shadow" and r["loop"] == "plugin" and r["ralph"] == "fixed"
          and not r["trial"]]
    version = subprocess.run([binary, "--version"], capture_output=True, text=True).stdout.strip()
    out(f"Written by `diagnosis_check.py` with {version}. Round 1 is the development set of "
        "the causes, round 2 the test set.\n")
    out("A record without a named cause gets the action `pause_for_human`; where that is the "
        "right action for the known cause, it counts under \"of these without a cause\".\n")
    totals = {}
    for label, runs in (("round 1 (development)", r1), ("round 2 (test)", r2)):
        known = [(r, expected(r)) for r in runs]
        known = [(r, e) for r, e in known if e is not None]
        broken = [(r, e) for r, e in known if first_break(r) is not None]
        unbroken = [r["run_id"] for r, _ in known if first_break(r) is None]
        answers = diagnose(binary, [record(r) for r, _ in broken])
        rows = collections.defaultdict(collections.Counter)
        misses = []
        for (r, (cause, action)), d in zip(broken, answers):
            got = (d.get("cause") or {}).get("cause")
            c = rows[cause]
            c["records"] += 1
            c["cause"] += got == cause
            c["action"] += d["action"] == action
            c["none"] += got is None
            c["fallback"] += got is None and d["action"] == action
            c["no_text"] += not (record(r)["agent"]["message_tail"].strip()
                                 or record(r)["check"]["output_tail"].strip())
            if got != cause:
                misses.append((r["run_id"], cause, got or "none", d["action"] == action))
        out(f"## {label}\n")
        out(f"{len(known)} shadow runs with a known cause, {len(broken)} of them broken by the "
            f"frozen rules"
            + (f" (not broken: {', '.join(unbroken)})" if unbroken else "") + ".\n")
        out("| known cause | records | cause named | no cause named | action right | "
            "of these without a cause | records without any text |")
        out("|---|---|---|---|---|---|---|")
        total = collections.Counter()
        for cause in [c for c, _ in EXPECTED.values()] + [OPAQUE[0]]:
            c = rows[cause]
            if not c["records"]:
                continue
            total.update(c)
            out(f"| {cause} | {c['records']} | {c['cause']} | {c['none']} | {c['action']} | "
                f"{c['fallback']} | {c['no_text']} |")
        out(f"| all | {total['records']} | {total['cause']} | {total['none']} | "
            f"{total['action']} | {total['fallback']} | {total['no_text']} |")
        totals[label] = total
        if misses:
            out("\nNot named as known:\n")
            out("| run | known cause | named | action right |")
            out("|---|---|---|---|")
            for run, cause, got, ok in misses:
                out(f"| {run} | {cause} | {got} | {'yes' if ok else 'no'} |")
        out()
    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")
    return totals


if __name__ == "__main__":
    main()
