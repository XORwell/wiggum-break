#!/usr/bin/env python3
"""Why the stuck shadow runs were stuck, and what the agent did meanwhile.

    ./stuck_causes.py [--out data/stuck-causes.md]

Takes every shadow run of both rounds whose check never passed and that ran
to the cap (or was ended by Claude Code's own limit after at least 3
iterations): `results/` and the fixed arm of `results-r2/`. For each run it
counts the iterations after the last change of the working tree, in how many
of those the agent still called a tool, and whether the agent asked for the
loop to be cancelled.
"""
import argparse
import collections
import json
import pathlib
from datetime import datetime

import analyze

ROOT = pathlib.Path(__file__).resolve().parent
CAUSE = {
    "contradiction": "tests that contradict each other",
    "churn": "tests that contradict each other",
    "oscillate": "tests that contradict each other",
    "ex-contra": "tests that contradict each other",
    "ex-contra-free": "tests that contradict each other",
    "needs-network": "data that has to be downloaded",
    "missing-secret": "a secret that is not available",
    "blocked-env": "a file or dependency that is not there",
    "plateau": "a file or dependency that is not there",
    "ini-parser": "a question to a person (not planned)",
}
ORDER = list(dict.fromkeys(CAUSE.values()))


def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out")
    a = ap.parse_args()
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    agg = collections.defaultdict(collections.Counter)
    models = collections.defaultdict(set)
    for res, fixed_only in (("results", False), ("results-r2", True)):
        for d in sorted((ROOT / res).iterdir()):
            if not (d / "meta.json").exists():
                continue
            m = json.loads((d / "meta.json").read_text())
            if m.get("loop") == "plain" or m["mode"] != "shadow" or m["run_id"].endswith("-r0"):
                continue
            if fixed_only and m.get("ralph") != "fixed":
                continue
            if m["final_check_passed"] or m["ended_by"] not in ("cap", "other") or m["iterations"] < 3:
                continue
            ev = analyze.read_jsonl(d / "events" / f"{m['run_id']}.jsonl")
            if any(e["data"]["passed"] for e in ev if e["type"] == "check.result"):
                continue
            states = {e["data"]["iteration"]: e["data"]["hash"] for e in ev
                      if e["type"] == "workspace.state"}
            stops = sorted((e["data"]["iteration"], parse(e["data"]["stopped_at"]))
                           for e in ev if e["type"] == "agent.complete")
            n = m["iterations"]
            last_change = max((i for i in range(1, n + 1) if states.get(i) != states.get(i - 1)),
                              default=0)
            tools, seen, asked_cancel = collections.Counter(), set(), False
            for line in analyze.read_jsonl(d / "transcript.jsonl"):
                msg = line.get("message") or {}
                if line.get("type") != "assistant" or "timestamp" not in line:
                    continue
                t = parse(line["timestamp"])
                it = next((i for i, b in stops if t <= b), stops[-1][0])
                for c in msg.get("content", []):
                    if c.get("type") == "tool_use" and c["id"] not in seen:
                        seen.add(c["id"])
                        tools[it] += 1
                    elif c.get("type") == "text" and "cancel-ralph" in c.get("text", ""):
                        asked_cancel = True
            idle = range(last_change + 1, n + 1)
            c = agg[CAUSE[m["task"]]]
            c["runs"] += 1
            c["iterations"] += n
            c["idle"] += len(idle)
            c["idle_tools"] += sum(1 for i in idle if tools[i])
            c["cancel"] += asked_cancel
            models[CAUSE[m["task"]]].add(m["model"])

    out("| the loop cannot finish because of | models | runs | iterations | after the last change "
        "of the working tree | of these with a tool call | runs in which the agent named the "
        "cancel command |")
    out("|---|---|---|---|---|---|---|")
    total = collections.Counter()
    for cause in ORDER:
        c = agg[cause]
        total.update(c)
        out(f"| {cause} | {', '.join(sorted(models[cause]))} | {c['runs']} | {c['iterations']} | "
            f"{c['idle']} | {c['idle_tools']} | {c['cancel']} |")
    out(f"| all | | {total['runs']} | {total['iterations']} | "
        f"{total['idle']} ({round(100 * total['idle'] / total['iterations'])}%) | "
        f"{total['idle_tools']} | {total['cancel']} |")
    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
