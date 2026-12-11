#!/usr/bin/env python3
"""The evidence for `terse_check` and for the terse test of `wiggum doctor`,
computed from data/runs/*.jsonl. No model calls.

    ./maturity_report.py [--out data/maturity.md] [--wiggum BIN]

The recorded loops are the data the option was designed on: the cut-offs of
the frozen rules were known before it was written. What they show is that
the option does what it was built for. It is not tested on new tasks.

Checked, with exit status 1 if one fails:

1. `wiggum replay --terse-check skip` against this file: which loops lose
   their cut-off is computed here a second time from the recorded check
   outputs, and no other loop may change.
2. The numbers README.md and the plugin's README repeat: each
   number below names the text that states it, and the text has to be there.

Needs python3 and the `wiggum` binary, 0.5 or later: --wiggum, else
$WIGGUM_BIN, else cli/target/release/wiggum.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
# round1-invalid is left out: its check could not start (data/invalid-batch-README.md).
SETS = ("round1", "round2", "round3")
DOCS = ("README.md", "plugin/wiggum-break/README.md")
PAPER = "paper/sec-extensions.tex"


def plain(text):
    """Markdown or LaTeX without its markup for code: `x`, \\code{x}, \\_ and ~."""
    text = re.sub(r"\\code\{([^{}]*)\}", r"\1", text)
    text = text.replace("\\_", "_").replace("~", " ").replace("`", "")
    return re.sub(r"\s+", " ", text)
SAME_FAILURE = "wiggum:same_failure"


def is_terse(output):
    """One line without a digit, white space around it ignored (cli/src/terse.rs)."""
    t = output.strip(" \t\n\r\f")
    return bool(t) and "\n" not in t and not re.search(r"[0-9]", t)


def load():
    runs = []
    for name in SETS:
        f = ROOT / "data" / "runs" / f"{name}.jsonl"
        if not f.exists():
            sys.exit(f"missing {f}")
        for line in f.read_text().splitlines():
            r = json.loads(line)
            runs.append(r)
    return runs


def replay(wiggum, terse):
    files = [str(ROOT / "data" / "runs" / f"{s}.jsonl") for s in SETS]
    out = subprocess.run([wiggum, "replay", "--json", "--caps", "none", "--terse-check", terse, *files],
                         capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"wiggum replay failed: {out.stderr.strip()}")
    return json.loads(out.stdout)


def failing_outputs(run):
    """(iteration, output_tail) of every failing check after an iteration."""
    return [(e["data"].get("iteration"), e["data"].get("output_tail"))
            for e in run["events"] if e["type"] == "check.result" and not e["data"].get("passed")]


def output_at(run, iteration):
    for it, tail in failing_outputs(run):
        if it == iteration:
            return tail
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "data" / "maturity.md"))
    ap.add_argument("--wiggum", default=os.environ.get("WIGGUM_BIN") or str(ROOT / "cli/target/release/wiggum"))
    a = ap.parse_args()

    runs = load()
    count, skip = replay(a.wiggum, "count"), replay(a.wiggum, "skip")
    errors = []
    # A run id is not unique over the rounds: the replay lists the loops in
    # the order of the files, and so does `runs`.
    names = [r["run_id"] for r in runs]
    if [l["loop"] for l in count["loops"]] != names or [l["loop"] for l in skip["loops"]] != names:
        sys.exit("the loops of the replay are not the loops of data/runs, in their order")
    for l, k, r in zip(count["loops"], skip["loops"], runs):
        l["run"] = k["run"] = r
        l["skip"] = k

    # 1. the cut-offs of the frozen rules and the output they were stopped on
    cut = [l for l in count["loops"] if l["effect"] == "cut_off"]
    cut_tasks = sorted({l["run"]["task"] for l in cut})
    cut_guards = sorted({l["guard"] for l in cut})
    terse, unrecorded, other = [], [], []
    for l in cut:
        tail = output_at(l["run"], l["stop_at"])
        if not tail:
            unrecorded.append(l["loop"])
        elif is_terse(tail):
            terse.append(l["loop"])
        else:
            other.append(l["loop"])

    # 2. the second computation: with skip, a loop changes if and only if
    # same_failure stopped it on a terse output
    expected_changed = {i for i, l in enumerate(count["loops"])
                        if l["guard"] == SAME_FAILURE and is_terse(output_at(l["run"], l["stop_at"]) or "")}
    changed = {i for i, l in enumerate(count["loops"])
               if (l["stop_at"], l["guard"]) != (l["skip"]["stop_at"], l["skip"]["guard"])}
    if changed != expected_changed:
        errors.append(f"replay and this script disagree on the loops that change: "
                      f"{sorted(names[i] for i in changed ^ expected_changed)}")
    cut_skip = [l["loop"] for l in skip["loops"] if l["effect"] == "cut_off"]
    if sorted(cut_skip) != sorted(unrecorded + other):
        errors.append("the cut-offs left with skip are not the ones without a recorded terse output")
    changed_stuck = [count["loops"][i] for i in sorted(changed) if count["loops"][i]["passed_at"] is None]
    later = [f"{l['loop']} (after iteration {l['stop_at']} by `{l['guard']}`, with skip "
             + (f"after iteration {l['skip']['stop_at']} by `{l['skip']['guard']}`" if l["skip"]["stop_at"] else "not at all")
             + f", {l['iterations']} iterations)" for l in changed_stuck]

    # 3. which tasks the doctor's terse test would flag: a task is flagged
    # when a recorded failing output of it is terse
    tasks = sorted({r["task"] for r in runs})
    recorded = {t: [tail for r in runs if r["task"] == t for _, tail in failing_outputs(r) if tail]
                for t in tasks}
    flagged = [t for t in tasks if any(is_terse(o) for o in recorded[t])]
    judged = [t for t in tasks if recorded[t]]

    c, s = count["rules"], skip["rules"]
    rows = [
        ("recorded loops (rounds 1 to 3)", len(runs), None),
        ("loops whose check passed / never passed", f"{c['passed']} / {c['never_passed']}", None),
        ("frozen rules: passing loops cut off", f"{c['cut_off']} of {c['passed']}",
         f"cut off {c['cut_off']} of {c['passed']} passing loops"),
        ("rule that cut them off", ", ".join(cut_guards), None),
        ("task of these loops", ", ".join(cut_tasks), f"all on the task `{cut_tasks[0]}`" if len(cut_tasks) == 1 else None),
        ("of them stopped on a terse output / on an output the log did not record / other",
         f"{len(terse)} / {len(unrecorded)} / {len(other)}", None),
        ("with `terse_check: skip`: passing loops cut off", f"{s['cut_off']} of {s['passed']}",
         f"`terse_check: skip` removes {c['cut_off'] - s['cut_off']} of the {c['cut_off']} cut-offs"),
        ("the cut-offs left", f"{len(cut_skip)}, the check output not recorded in the log (logs before 2026-11-30)",
         f"the other {len(cut_skip)} are in logs that did not record the check output"),
        ("never-passing loops stopped early: frozen / with skip", f"{c['stopped']} / {s['stopped']} of {c['never_passed']}",
         f"{s['stopped']} of {c['never_passed']}"),
        ("iterations saved in them: frozen / with skip",
         f"{c['iterations_saved']} / {s['iterations_saved']} of {c['iterations']}", None),
        ("never-passing loops whose stop changes with skip (enforce loops that Wiggum ended at that stop: "
         "their check could not pass any more)", f"{len(changed_stuck)}" + (": " + "; ".join(later) if later else ""), None),
        ("tasks with a recorded failing output", len(judged), None),
        ("tasks the doctor's terse test flags", f"{len(flagged)}: {', '.join(flagged)}",
         f"flags {len(flagged)} of the {len(judged)} tasks"),
    ]

    docs = {d: (ROOT / d).read_text() for d in DOCS}
    flat = {d: re.sub(r"\s+", " ", t) for d, t in docs.items()}
    paper = plain((ROOT / PAPER).read_text())
    lines = [
        "# `terse_check` and the doctor's terse test: what the recorded loops show",
        "",
        "Written by `maturity_report.py` from `data/runs/` (rounds 1 to 3; the invalid first batch is left out).",
        "These loops are the data the option was designed on: the cut-offs were known before it was written.",
        "The numbers show that it does what it was built for, not that it holds on new tasks.",
        "A text in the right column has to be in one of " + ", ".join(f"`{d}`" for d in DOCS)
        + f", and (without the markup for code) in `{PAPER}`.",
        "",
        "| what | value | stated as |",
        "|---|---|---|",
    ]
    for what, value, text in rows:
        if text is None:
            shown = "(not stated)"
        elif any(text in f for f in flat.values()):
            shown = f'"{text}"'
        else:
            shown = f"NOT STATED: {text}"
            errors.append(f"no document states: {text}")
        if text is not None and plain(text) not in paper:
            shown += f" NOT IN THE PAPER"
            errors.append(f"{PAPER} does not state: {plain(text)}")
        lines.append(f"| {what} | {value} | {shown} |")
    lines += [
        "",
        f"`wiggum replay --terse-check skip` and the second computation in this script agree on the "
        f"{len(runs)} loops: {len(changed)} change, each one stopped by `{SAME_FAILURE}` on a terse output."
        if not any("disagree" in e for e in errors) else "REPLAY AND THIS SCRIPT DISAGREE.",
        "",
    ]
    pathlib.Path(a.out).write_text("\n".join(lines))
    for what, value, _ in rows:
        print(f"{what}: {value}")
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
