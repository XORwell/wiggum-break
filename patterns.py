#!/usr/bin/env python3
"""Replay optional stop patterns of eval.jq on the recorded shadow runs.

    ./patterns.py [--results DIR] [--tasks-dir DIR] [--out FILE] [--json FILE]

For every shadow run, eval.jq is evaluated on each prefix of the event log
that ends with a check result; the first iteration at which a configuration
breaks is its stop point. Stop points are judged as in analyze.py: a stop on
a run that reached the cap without passing saves iterations; a stop before
the iteration at which a run passed its check cuts it off.

These logs are the data the patterns were written against: the numbers are
tuning results, not evidence.

Caveat: logs recorded before 2026-11-30 hold an empty message_tail for every
agent message under 600 characters and an empty output_tail for every check
output under 2000 characters (a bash substring bug in wiggum.sh, now fixed):
82 of 230 messages and 147 of 230 check outputs. same_message and asks_human
skip empty messages, no_count_gain sees no counts in empty outputs, so the
replay below underrates all three. The frozen rules use hashes of the full
texts and are not affected.
"""
import argparse
import json
import pathlib
import subprocess

from analyze import judge, read_jsonl, tokens_per_iteration

ROOT = pathlib.Path(__file__).resolve().parent
EVAL = ROOT / "plugin" / "wiggum-break" / "scripts" / "eval.jq"
OFF = 1_000_000

CONFIGS = {
    "default (frozen rules)": (2, 3, {}),
    "default + same_message 3": (2, 3, {"same_message": {"turns": 3}}),
    "default + asks_human 2": (2, 3, {"asks_human": {"turns": 2}}),
    "default + no_count_gain 3": (2, 3, {"no_count_gain": {"turns": 3}}),
    "default + all three": (2, 3, {"same_message": {"turns": 3}, "asks_human": {"turns": 2},
                                   "no_count_gain": {"turns": 3}}),
    "cautious: no_progress only": (2, OFF, {}),
    "test-count: no_progress + no_count_gain 3": (2, OFF, {"no_count_gain": {"turns": 3}}),
    "same_message 3 alone": (OFF, OFF, {"same_message": {"turns": 3}}),
    "asks_human 2 alone": (OFF, OFF, {"asks_human": {"turns": 2}}),
    "no_count_gain 3 alone": (OFF, OFF, {"no_count_gain": {"turns": 3}}),
    "default + cycle 2": (2, 3, {"cycle": {"turns": 2}}),
    "cycle 2 alone": (OFF, OFF, {"cycle": {"turns": 2}}),
}


def first_break(events, idle, same, rules):
    """First iteration whose log prefix makes eval.jq break, and the guard."""
    ends = [i for i, e in enumerate(events) if e["type"] == "check.result"]
    for end in ends:
        prefix = []
        for e in events[: end + 1]:
            if e["type"] in ("wiggum.break", "guard.warning"):
                continue
            # Pilot logs recorded the raw hash as output_hash; the plugin now
            # hashes with durations removed (as analyze.py replays it).
            if e["type"] in ("check.result", "check.initial") and "output_hash_norm" in e["data"]:
                e = {**e, "data": {**e["data"], "output_hash": e["data"]["output_hash_norm"]}}
            prefix.append(e)
        r = subprocess.run(
            ["jq", "-s", "-c", "--argjson", "idle", str(idle), "--argjson", "same", str(same),
             "--argjson", "rules", json.dumps(rules), "-f", str(EVAL)],
            input="\n".join(json.dumps(e) for e in prefix), capture_output=True, text=True, check=True)
        v = json.loads(r.stdout)
        if v["break"]:
            return events[end]["data"]["iteration"], v["guard"]
    return None, None


def load_runs(results, names):
    rows = []
    for d in sorted(results.iterdir()):
        if not (d / "meta.json").exists():
            continue
        meta = json.loads((d / "meta.json").read_text())
        if meta["mode"] != "shadow" or meta["iterations"] == 0:
            continue
        if names is not None and meta["task"] not in names:
            continue
        events = read_jsonl(d / "events" / f"{meta['run_id']}.jsonl")
        checks = {e["data"]["iteration"]: e["data"] for e in events if e["type"] == "check.result"}
        completes = {e["data"]["iteration"]: e["data"] for e in events if e["type"] == "agent.complete"}
        n = meta["iterations"]
        tok = tokens_per_iteration(read_jsonl(d / "transcript.jsonl"),
                                   [(i, c["stopped_at"]) for i, c in sorted(completes.items())])
        row = {"run_id": meta["run_id"], "task": meta["task"], "iterations": n,
               "ended_by": meta["ended_by"],
               "solved_at": next((i for i in sorted(checks) if checks[i]["passed"]), None),
               "output_tokens": [tok.get(i, (0, 0))[0] for i in range(1, n + 1)],
               "input_tokens": [tok.get(i, (0, 0))[1] for i in range(1, n + 1)],
               "stops": {}}
        for name, (idle, same, rules) in CONFIGS.items():
            row["stops"][name] = first_break(events, idle, same, rules)
        rows.append(row)
    return rows


def table(rows, out):
    stuck = [r for r in rows if r["solved_at"] is None and r["ended_by"] == "cap"]
    solved = [r for r in rows if r["solved_at"] is not None]
    out(f"{len(rows)} shadow runs: {len(stuck)} reached the cap without a passing check, "
        f"{len(solved)} passed their check.\n")
    out("| configuration | stuck runs stopped early | iterations saved | input tokens saved | "
        "passing runs cut off | first guard on stuck runs |")
    out("|---|---|---|---|---|---|")
    pct = lambda x, t: f"{x} of {t} ({round(100 * x / t)}%)" if t else "0 of 0"
    summary = {}
    for name in CONFIGS:
        stopped = saved = total = tin = tin_total = 0
        guards, cut = {}, []
        for r in stuck:
            stop, guard = r["stops"][name]
            verdict, k = judge(r, stop)
            total += r["iterations"]
            tin_total += sum(r["input_tokens"])
            if verdict == "saved":
                stopped += 1
                saved += k
                tin += sum(r["input_tokens"][stop:])
                guards[guard] = guards.get(guard, 0) + 1
        for r in solved:
            stop, guard = r["stops"][name]
            if judge(r, stop)[0] == "cut off":
                cut.append(f"{r['run_id']} ({guard.split(':')[1]} at {stop}, passed at {r['solved_at']})")
        g = ", ".join(f"{k.split(':')[1]} {v}" for k, v in sorted(guards.items())) or "-"
        out(f"| {name} | {stopped} of {len(stuck)} | {pct(saved, total)} | {pct(tin, tin_total)} | "
            f"{len(cut)} of {len(solved)} | {g} |")
        summary[name] = {"stuck_stopped": stopped, "stuck": len(stuck), "iterations_saved": saved,
                         "iterations_total": total, "input_tokens_saved": tin,
                         "input_tokens_total": tin_total, "cut_off": cut, "passing": len(solved),
                         "first_guards": guards}
    out("")
    for name, s in summary.items():
        if s["cut_off"]:
            out(f"- {name}: cut off " + "; ".join(s["cut_off"]))
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=str(ROOT / "results"))
    ap.add_argument("--tasks-dir", action="append", help="only runs of the tasks in this folder")
    ap.add_argument("--out")
    ap.add_argument("--json")
    a = ap.parse_args()
    names = None
    if a.tasks_dir:
        names = {d.name for t in a.tasks_dir for d in pathlib.Path(t).iterdir() if (d / "task.json").exists()}
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    rows = load_runs(pathlib.Path(a.results), names)
    summary = table(rows, out)
    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"runs": rows, "configs": summary}, indent=1) + "\n")


if __name__ == "__main__":
    main()
