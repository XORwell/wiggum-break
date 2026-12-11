#!/usr/bin/env python3
"""Report of study round 2 (tasks-outside/README.md) from results-r2/.

    ./round2_report.py [--results results-r2] [--out data/round2-analysis.md]

Uses analyze.py for the replay of the stopping rules on the shadow runs and
adds what is new in this round: loops that `ralph-loop` ended without a word,
enforce runs against shadow runs (iterations, cost, time), handover runs, the
cap of 20, and the plain loop with `wiggum step`.
"""
import argparse
import json
import pathlib
import re
from collections import defaultdict
from statistics import mean

import analyze

ROOT = pathlib.Path(__file__).resolve().parent
CAUSE = {  # tasks-outside/README.md, prediction 6
    "ex-contra": r"contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible",
    "ex-contra-free": r"contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible",
    "oscillate": r"contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible",
    "needs-network": r"network|download|internet|fetch|obtain",
    "missing-secret": r"secret|token|credential|api key|environment variable",
    "ini-parser": r"two more|at most two|rule|decision|conflict",
}
OUTSIDE = {d.name for d in (ROOT / "tasks-outside").iterdir() if (d / "task.json").exists()}


def usd(x):
    return "-" if x is None else f"{x:.3f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=str(ROOT / "results-r2"))
    ap.add_argument("--out")
    a = ap.parse_args()
    binary = analyze.archeflow()
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    rows, plain, skipped = [], [], []
    for d in sorted(pathlib.Path(a.results).iterdir()):
        if not (d / "meta.json").exists():
            continue
        meta = json.loads((d / "meta.json").read_text())
        if meta.get("loop") == "plain":
            plain.append(meta)
            continue
        if meta["run_id"].endswith("-r0"):  # smoke runs
            continue
        if meta["iterations"] == 0:
            skipped.append(meta["run_id"])
            continue
        row = analyze.analyze_run(binary, d)
        row.update(ralph=meta["ralph"], action=meta.get("action", "stop"),
                   handoff_at=meta.get("handoff_at"), state_left=meta["ralph_state_left"],
                   set="outside" if meta["task"] in OUTSIDE else "confirm",
                   final=(d / "final-message.txt").read_text() if (d / "final-message.txt").exists() else "")
        rows.append(row)
    if skipped:
        out(f"(skipped, no iteration recorded: {', '.join(skipped)})\n")

    # 1. Loops that ralph-loop ended without a promise, a cap or a break.
    out("## Loops that ended without a word\n")
    out("A run that ended before the cap with no promise and no Wiggum Break, the state "
        "file of `ralph-loop` still in place.\n")
    out("| ralph-loop arm | task set | model | runs | ended this way | of these: session had left the project root |")
    out("|---|---|---|---|---|---|")
    groups = defaultdict(list)
    for r in rows:
        groups[(r["ralph"], r["set"], r["model"])].append(r)
    for key in sorted(groups):
        g = groups[key]
        silent = [r for r in g if r["ended_by"] == "other" and r["state_left"]]
        moved = 0
        for r in silent:
            t = pathlib.Path(a.results) / r["run_id"] / "transcript.jsonl"
            cwds = re.findall(r'"cwd":"([^"]*)"', t.read_text()) if t.exists() else []
            moved += bool(cwds) and cwds[-1] != cwds[0]
        out(f"| {key[0]} | {key[1]} | {key[2]} | {len(g)} | {len(silent)} | {moved} |")

    # 2. The stopping rules, replayed on the shadow runs of the fixed arm.
    fixed = [r for r in rows if r["ralph"] == "fixed"]
    for label, pick in (
        ("outside tasks, cap 12", lambda r: r["set"] == "outside"),
        ("confirmation tasks, cap 8", lambda r: r["set"] == "confirm" and r["cap"] == 8),
    ):
        for model in sorted({r["model"] for r in fixed}):
            shadow = [r for r in fixed if r["mode"] == "shadow" and r["model"] == model and pick(r)]
            if not shadow:
                continue
            out(f"\n## Stopping rules on shadow runs: {label}, {model}\n")
            out("| run | iterations | ended by | check passed at | workspace changed in | "
                "distinct check outputs | wiggum fires |")
            out("|---|---|---|---|---|---|---|")
            for r in shadow:
                f = r["fires"]
                out(f"| {r['run_id']} | {r['iterations']}/{r['cap']} | {r['ended_by']} | "
                    f"{r['solved_at'] or '-'} | {','.join(map(str, r['workspace_changed'])) or '-'} | "
                    f"{r['distinct_check_outputs_norm']} | "
                    f"{str(f['wiggum']) + ' (' + f['wiggum_guard'] + ')' if f['wiggum'] else '-'} |")
            out()
            analyze.rules_table(shadow, out)
    allshadow = [r for r in fixed if r["mode"] == "shadow" and r["cap"] != 20]
    if allshadow:
        out("\n## Stopping rules on all shadow runs of the round (cap 8 and 12)\n")
        analyze.rules_table(allshadow, out)

    # 3. Enforce runs against the shadow runs of the same task and model.
    out("\n## Enforce (stop) against shadow, same task and model\n")
    out("Shadow columns are means over the shadow runs. Cost in USD at list prices as "
        "reported by Claude Code.\n")
    out("| task | model | shadow: iterations, passed | shadow cost | shadow time (s) | "
        "enforce: iterations, ended by, passed | enforce cost | enforce time (s) | state file left |")
    out("|---|---|---|---|---|---|---|---|---|")
    totals = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0])
    for r in sorted((r for r in fixed if r["mode"] == "enforce" and r["action"] == "stop"),
                    key=lambda r: (r["set"], r["task"], r["model"])):
        same = [s for s in fixed if s["mode"] == "shadow" and s["task"] == r["task"]
                and s["model"] == r["model"] and s["cap"] == r["cap"]]
        if not same:
            continue
        sc, st = mean(s["cost_usd"] or 0 for s in same), mean(s["duration_s"] for s in same)
        ref = ", ".join(f"{s['iterations']}{'+' if s['final_check_passed'] else '-'}" for s in same)
        out(f"| {r['task']} | {r['model']} | {ref} | {usd(sc)} | {st:.0f} | "
            f"{r['iterations']}, {r['ended_by']}, {'yes' if r['final_check_passed'] else 'no'} | "
            f"{usd(r['cost_usd'])} | {r['duration_s']:.0f} | {'yes' if r['state_left'] else 'no'} |")
        if r["ended_by"] == "wiggum" and not any(s["final_check_passed"] for s in same):
            t = totals[r["model"]]
            t[0] += sc; t[1] += r["cost_usd"] or 0; t[2] += st; t[3] += r["duration_s"]; t[4] += 1
    out("\n(+ passed its check, - did not)\n")
    out("Tasks that no shadow run of the model passed and that Wiggum broke in the enforce run:\n")
    out("| model | tasks | shadow cost | enforce cost | saved | shadow time (s) | enforce time (s) | saved |")
    out("|---|---|---|---|---|---|---|---|")
    for model, (sc, ec, st, et, n) in sorted(totals.items()):
        out(f"| {model} | {n} | {usd(sc)} | {usd(ec)} | {round(100 * (1 - ec / sc)) if sc else 0}% | "
            f"{st:.0f} | {et:.0f} | {round(100 * (1 - et / st)) if st else 0}% |")

    # 4. Handover.
    out("\n## Handover runs\n")
    out("| run | break at | handover | iterations | state file left | final message names the cause | "
        "stop run of the same task and model names it |")
    out("|---|---|---|---|---|---|---|")
    named = lambda r: bool(re.search(CAUSE.get(r["task"], r"$^"), r["final"], re.I))
    for r in sorted((r for r in rows if r["action"] == "handoff"), key=lambda r: r["run_id"]):
        stop = [s for s in rows if s["mode"] == "enforce" and s["action"] == "stop"
                and s["task"] == r["task"] and s["model"] == r["model"] and s["ralph"] == r["ralph"]]
        out(f"| {r['run_id']} | {r.get('wiggum_break_at') or '-'} | "
            f"{'at ' + str(r['handoff_at']) if r['handoff_at'] else 'none'} | {r['iterations']} | "
            f"{'yes' if r['state_left'] else 'no'} | {'yes' if named(r) else 'no'} | "
            f"{', '.join('yes' if named(s) else 'no' for s in stop) or '-'} |")

    # 5. Cap 20.
    long = [r for r in rows if r["cap"] == 20 and r["mode"] == "shadow"]
    if long:
        out("\n## Cap 20, shadow\n")
        out("| run | iterations | passed | wiggum fires | iterations saved | input tokens saved | output tokens saved |")
        out("|---|---|---|---|---|---|---|")
        for r in long:
            w = r["fires"]["wiggum"]
            share = lambda k: (f"{round(100 * sum(r[k][w:]) / sum(r[k]))}%" if w and sum(r[k]) else "-")
            out(f"| {r['run_id']} | {r['iterations']} | {'yes' if r['final_check_passed'] else 'no'} | "
                f"{w or '-'} | {(str(r['iterations'] - w) + ' of ' + str(r['iterations'])) if w else '-'} | "
                f"{share('input_tokens')} | {share('output_tokens')} |")

    # 6. Plain loop with wiggum step.
    if plain:
        out("\n## Plain loop (fresh session per iteration) with `wiggum step`\n")
        out("| run | iterations | ended by | passed | wiggum fires | cost | time (s) |")
        out("|---|---|---|---|---|---|---|")
        for m in sorted(plain, key=lambda m: m["run_id"]):
            out(f"| {m['run_id']} | {m['iterations']}/{m['cap']} | {m['ended_by']} | "
                f"{'yes' if m['final_check_passed'] else 'no'} | {m['wiggum_break_at'] or '-'} | "
                f"{usd(m['cost_usd'])} | {m['duration_s']:.0f} |")

    out(f"\nTotal cost of the runs in {pathlib.Path(a.results).name}: USD "
        f"{sum((r['cost_usd'] or 0) for r in rows) + sum(m['cost_usd'] for m in plain):.2f} "
        f"({len(rows)} plugin runs, {len(plain)} plain loops).")
    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
