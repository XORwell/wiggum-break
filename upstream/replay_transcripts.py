#!/usr/bin/env python3
"""Replay real Ralph transcripts through ralph-loop stop hooks, iteration by iteration.

    upstream/replay_transcripts.py HOOK [HOOK ...] [--results DIR] [--promise DONE]

For every recorded run, the transcript is cut at the end of each Ralph
iteration (the point where the Stop hook fired) and handed to each hook with a
fresh state file. The hook's decision (end the loop or continue) is compared
with the task's check result for that iteration, taken from the wiggum-break
event log of the run.

Ground truth per iteration: check exit code 0 = the task was done.
A hook that ends the loop while the check fails is a false completion; a hook
that continues while the check passes and the message holds the promise is a
missed completion.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

STATE = """---
active: true
iteration: 1
max_iterations: 0
completion_promise: "{promise}"
started_at: "x"
---

Read PROMPT.md and follow it.
"""


def is_stop_feedback(obj):
    """The user line Claude Code writes when a Stop hook blocked: it starts
    the next Ralph iteration, so everything before it is what the hook saw."""
    if obj.get("type") != "user":
        return False
    content = obj.get("message", {}).get("content")
    return isinstance(content, str) and content.startswith("Stop hook feedback:")


def iteration_cuts(lines):
    """Line indices (exclusive) where an iteration ended: each Stop hook
    feedback line, then the end of the file. In enforce runs a feedback line
    can follow the last iteration (ralph-loop blocked, wiggum-break ended the
    session); callers take the first N cuts."""
    cuts = []
    for i, raw in enumerate(lines):
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if is_stop_feedback(obj):
            cuts.append(i)
    cuts.append(len(lines))
    return cuts


def last_text(lines):
    text = ""
    for raw in lines:
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if obj.get("type") != "assistant":
            continue
        for c in obj.get("message", {}).get("content", []) or []:
            if isinstance(c, dict) and c.get("type") == "text":
                text = c.get("text", "")
    return text


def run_hook(hook, transcript_lines, promise, work):
    d = pathlib.Path(tempfile.mkdtemp(dir=work))
    (d / ".claude").mkdir()
    state = d / ".claude" / "ralph-loop.local.md"
    state.write_text(STATE.format(promise=promise))
    t = d / "t.jsonl"
    t.write_text("".join(transcript_lines))
    hook_input = json.dumps({"session_id": "replay", "transcript_path": str(t)})
    subprocess.run(["bash", str(hook)], input=hook_input, text=True, cwd=d,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    ended = not state.exists()
    shutil.rmtree(d)
    return ended


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hooks", nargs="+", type=pathlib.Path)
    ap.add_argument("--results", type=pathlib.Path,
                    default=pathlib.Path(__file__).resolve().parent.parent / "results")
    ap.add_argument("--promise", default="DONE")
    ap.add_argument("--json", type=pathlib.Path, help="write per-iteration rows here")
    args = ap.parse_args()

    work = tempfile.mkdtemp()
    rows, skipped = [], []
    for run in sorted(p for p in args.results.iterdir() if (p / "meta.json").exists()):
        meta = json.loads((run / "meta.json").read_text())
        events = sorted((run / "events").glob("*.jsonl"))
        if not events or not (run / "transcript.jsonl").exists():
            skipped.append((run.name, "no events or transcript"))
            continue
        checks = {}
        for raw in events[0].read_text().splitlines():
            ev = json.loads(raw)
            if ev["type"] == "check.result":
                checks[ev["data"]["iteration"]] = ev["data"]["code"]
        lines = (run / "transcript.jsonl").read_text().splitlines(keepends=True)
        cuts = iteration_cuts(lines)[:meta["iterations"]]
        if len(cuts) != meta["iterations"] or len(checks) != meta["iterations"]:
            skipped.append((run.name, f"{len(cuts)} cuts, {len(checks)} checks, "
                                      f"{meta['iterations']} iterations in meta"))
            continue
        for it, cut in enumerate(cuts, start=1):
            prefix = lines[:cut]
            row = {"run": run.name, "iteration": it, "check_passed": checks[it] == 0,
                   "message": last_text(prefix)}
            for h in args.hooks:
                row[str(h)] = run_hook(h.resolve(), prefix, args.promise, work)
            rows.append(row)
    shutil.rmtree(work)

    runs = len({r["run"] for r in rows})
    print(f"{runs} runs, {len(rows)} iterations replayed; skipped {len(skipped)} runs")
    for name, why in skipped:
        print(f"  skipped {name}: {why}")
    for h in args.hooks:
        k = str(h)
        tp = sum(r[k] and r["check_passed"] for r in rows)
        fp = sum(r[k] and not r["check_passed"] for r in rows)
        fn = sum(not r[k] and r["check_passed"] and "<promise>" in r["message"] for r in rows)
        print(f"\n{k}")
        print(f"  ends loop, check passes   (correct completion): {tp}")
        print(f"  ends loop, check fails    (false completion):   {fp}")
        print(f"  continues, check passes, message has a tag (missed completion): {fn}")
        for r in rows:
            if r[k] and not r["check_passed"]:
                tag = r["message"].find("<promise>")
                ctx = r["message"][max(0, tag - 90):tag + 40].replace("\n", " ")
                print(f"    false: {r['run']} it {r['iteration']}: ...{ctx}...")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    sys.exit(main())
