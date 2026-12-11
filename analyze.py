#!/usr/bin/env python3
"""Evaluate the recorded Ralph runs.

Shadow runs are never touched by a guard, so each one shows what the loop does
on its own. The guards are deterministic over the event log: replaying them on
every prefix of the log gives the iteration at which each stopping rule would
have broken the loop, and the rest of the same run shows what the break would
have cost or saved.

    ./analyze.py [--results results] [--json summary.json]
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent
WIGGUM = ROOT / "guards" / "wiggum.yaml"
# ArcheFlow's loop guards as they were during the study; its defaults changed
# afterwards (see the file).
AS_BUILT = ROOT / "guards" / "archeflow-loop-as-built.yaml"
FIXED_CAPS = (2, 3, 4, 5)


def archeflow():
    for cand in (
        os.environ.get("ARCHEFLOW_BIN"),
        shutil.which("archeflow"),
        str(pathlib.Path.home() / "projects/archeflow-next/target/release/archeflow"),
    ):
        if cand and os.access(cand, os.X_OK):
            return cand
    sys.exit("archeflow binary not found: set ARCHEFLOW_BIN")


def read_jsonl(path):
    out = []
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def replay(binary, events, run_id, hash_kind,
           guard_args=("--defaults", "none", "--guards", str(AS_BUILT))):
    """First iteration at which each loop guard fires, by replaying prefixes.

    `hash_kind` chooses which check-output hash the guard reads: `raw` is what
    `archeflow loop` hashed during the study, `norm` has durations removed.
    """
    first = {}
    ends = [i for i, e in enumerate(events) if e["type"] == "check.result"]
    with tempfile.TemporaryDirectory() as tmp:
        log = pathlib.Path(tmp) / f"{run_id}.jsonl"
        for end in ends:
            iteration = events[end]["data"]["iteration"]
            lines = []
            for e in events[: end + 1]:
                if e["type"] in ("check.result", "check.initial"):
                    e = {**e, "data": {**e["data"],
                                       "output_hash": e["data"].get(f"output_hash_{hash_kind}")}}
                if e["type"] == "wiggum.break":
                    continue
                lines.append(json.dumps(e))
            log.write_text("\n".join(lines) + "\n")
            r = subprocess.run(
                [binary, "guards", "check", run_id, "--events-dir", tmp,
                 *guard_args, "--param", "max_iterations=1000000",
                 "--project-guards", str(pathlib.Path(tmp) / "none"),
                 "--format", "json"],
                capture_output=True, text=True)
            if r.returncode not in (0, 1):
                sys.exit(f"guards check failed for {run_id}: {r.stderr}")
            for v in json.loads(r.stdout)["verdicts"]:
                if v["fired"] and v["guard"] not in first:
                    first[v["guard"]] = iteration
    return first


def tokens_per_iteration(transcript, stops):
    """Output tokens and processed input tokens per iteration, from the
    session transcript. A message belongs to the first iteration whose Stop
    came after it."""
    if not stops:
        return {}
    seen = {}
    for line in transcript:
        msg = line.get("message") or {}
        if line.get("type") != "assistant" or "usage" not in msg or "timestamp" not in line:
            continue
        u = msg["usage"]
        seen[msg.get("id") or line.get("uuid")] = (
            line["timestamp"],
            u.get("output_tokens", 0),
            u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            + u.get("cache_read_input_tokens", 0),
        )
    per = defaultdict(lambda: [0, 0])
    parse = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
    bounds = [(i, parse(t)) for i, t in stops]
    for ts, out, inp in seen.values():
        t = parse(ts)
        it = next((i for i, b in bounds if t <= b), bounds[-1][0])
        per[it][0] += out
        per[it][1] += inp
    return {i: tuple(v) for i, v in per.items()}


def analyze_run(binary, d):
    meta = json.loads((d / "meta.json").read_text())
    run_id = meta["run_id"]
    events = read_jsonl(d / "events" / f"{run_id}.jsonl")
    checks = {e["data"]["iteration"]: e["data"] for e in events if e["type"] == "check.result"}
    states = {e["data"]["iteration"]: e["data"]["hash"] for e in events
              if e["type"] == "workspace.state"}
    completes = {e["data"]["iteration"]: e["data"] for e in events
                 if e["type"] == "agent.complete"}
    n = meta["iterations"]
    solved_at = next((i for i in sorted(checks) if checks[i]["passed"]), None)
    promised_at = meta["promised_at"]
    row = {
        **{k: meta[k] for k in ("run_id", "task", "category", "model", "mode", "cap",
                                "iterations", "ended_by", "promised_at",
                                "final_check_passed", "cost_usd", "duration_s")},
        "solved_at": solved_at,
        "false_promise": promised_at is not None and not checks.get(promised_at, {}).get("passed", False),
        "workspace_changed": [i for i in range(1, n + 1)
                              if states.get(i) != states.get(i - 1)],
        "distinct_check_outputs_raw": len({c.get("output_hash_raw") for c in checks.values()}),
        "distinct_check_outputs_norm": len({c.get("output_hash_norm") for c in checks.values()}),
    }
    tok = tokens_per_iteration(
        read_jsonl(d / "transcript.jsonl"),
        [(i, c["stopped_at"]) for i, c in sorted(completes.items())])
    row["output_tokens"] = [tok.get(i, (0, 0))[0] for i in range(1, n + 1)]
    row["input_tokens"] = [tok.get(i, (0, 0))[1] for i in range(1, n + 1)]
    if meta["mode"] == "shadow":
        raw = replay(binary, events, run_id, "raw")
        norm = replay(binary, events, run_id, "norm")
        wig = replay(binary, events, run_id, "norm",
                     ("--defaults", "none", "--guards", str(WIGGUM)))
        row["fires"] = {
            "wiggum": min(wig.values(), default=None),
            "wiggum_guard": min(wig, key=wig.get) if wig else None,
            "no_change": raw.get("loop:no_change"),
            "same_check_output_raw": raw.get("loop:same_check_output"),
            "same_check_output_norm": norm.get("loop:same_check_output"),
        }
    else:
        row["wiggum_break_at"] = meta["wiggum_break_at"]
        row["ralph_state_left"] = meta["ralph_state_left"]
    return row


def policies(row):
    """Stop iteration of every stopping rule for one shadow run (None: the
    rule never stops this run)."""
    f = row["fires"]
    both = lambda *xs: min([x for x in xs if x is not None], default=None)
    p = {
        "wiggum (frozen rules)": f["wiggum"],
        "no_change": f["no_change"],
        "same_output (as built)": f["same_check_output_raw"],
        "same_output (durations removed)": f["same_check_output_norm"],
        "loop guards (as built)": both(f["no_change"], f["same_check_output_raw"]),
        "loop guards (durations removed)": both(f["no_change"], f["same_check_output_norm"]),
    }
    for k in FIXED_CAPS:
        p[f"fixed cap {k}"] = k if row["iterations"] >= k else None
    return p


def judge(row, stop):
    """What stopping after iteration `stop` means for this run."""
    n, solved = row["iterations"], row["solved_at"]
    if stop is None or stop >= n:
        return "no effect", 0
    if solved is not None:
        # The run went on to pass its check after the stop: work was cut off.
        return ("cut off" if stop < solved else "no effect"), 0
    return "saved", n - stop


def rules_table(shadow, out):
    """Replay every stopping rule on the shadow runs; print and return the
    summary."""
    summary = {}
    names = list(policies(shadow[0]))
    stuck = [r for r in shadow if r["solved_at"] is None and r["ended_by"] == "cap"]
    solved = [r for r in shadow if r["solved_at"] is not None]
    other = [r for r in shadow if r not in stuck and r not in solved]
    out(f"{len(shadow)} runs: {len(stuck)} reached the cap without a passing check, "
        f"{len(solved)} passed their check, {len(other)} ended before the cap without "
        f"a passing check ({', '.join(sorted(r['ended_by'] for r in other)) or 'none'}).\n")
    out("| rule | stuck runs stopped early | iterations saved | output tokens saved | "
        "input tokens saved | passing runs cut off |")
    out("|---|---|---|---|---|---|")
    pct = lambda x, t: f"{x} of {t} ({round(100 * x / t)}%)" if t else "0 of 0"
    for name in names:
        stopped = saved = it_total = 0
        tok = {"output_tokens": [0, 0], "input_tokens": [0, 0]}
        cut_ids = []
        for r in stuck:
            stop = policies(r)[name]
            verdict, n_saved = judge(r, stop)
            it_total += r["iterations"]
            for k in tok:
                tok[k][1] += sum(r[k])
            if verdict == "saved":
                stopped += 1
                saved += n_saved
                for k in tok:
                    tok[k][0] += sum(r[k][stop:])
        for r in solved:
            if judge(r, policies(r)[name])[0] == "cut off":
                cut_ids.append(r["run_id"])
        summary[name] = {
            "stuck_runs": len(stuck), "stuck_stopped_early": stopped,
            "iterations_saved": saved, "iterations_total": it_total,
            "output_tokens_saved": tok["output_tokens"][0],
            "output_tokens_total": tok["output_tokens"][1],
            "input_tokens_saved": tok["input_tokens"][0],
            "input_tokens_total": tok["input_tokens"][1],
            "passing_runs": len(solved), "passing_cut_off": len(cut_ids),
            "cut_off_runs": cut_ids,
        }
        out(f"| {name} | {stopped} of {len(stuck)} | {pct(saved, it_total)} | "
            f"{pct(*tok['output_tokens'])} | {pct(*tok['input_tokens'])} | "
            f"{len(cut_ids)} of {len(solved)}{' (' + ', '.join(cut_ids) + ')' if cut_ids else ''} |")
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=str(ROOT / "results"))
    ap.add_argument("--tasks-dir", help="only runs of the tasks in this folder")
    ap.add_argument("--json")
    ap.add_argument("--combined", action="store_true",
                    help="one rules table over all shadow runs (every model and arm)")
    ap.add_argument("--out", help="also write the report to this Markdown file")
    a = ap.parse_args()
    binary = archeflow()
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    names = None
    if a.tasks_dir:
        names = {d.name for d in pathlib.Path(a.tasks_dir).iterdir() if (d / "task.json").exists()}
    rows = []
    for d in sorted(pathlib.Path(a.results).iterdir()):
        if not (d / "meta.json").exists():
            continue
        meta = json.loads((d / "meta.json").read_text())
        if names is not None and meta["task"] not in names:
            continue
        if meta["iterations"] == 0:
            out(f"(skipped {meta['run_id']}: no iteration recorded)")
            continue
        row = analyze_run(binary, d)
        row["ralph"] = meta.get("ralph", "original")
        rows.append(row)
    dash = lambda x: "-" if x is None else str(x)
    groups = sorted({(r["model"], r["ralph"]) for r in rows})
    summary = {}

    for model, ralph in groups:
        shadow = [r for r in rows if r["mode"] == "shadow" and r["model"] == model and r["ralph"] == ralph]
        if not shadow:
            continue
        out(f"\n## {model}, ralph-loop {ralph}, shadow\n")
        out("| run | iterations | ended by | check passed at | promise without passing check | "
            "workspace changed in | distinct check outputs raw/norm | wiggum fires | "
            "no_change | same_output raw/norm |")
        out("|---|---|---|---|---|---|---|---|---|---|")
        for r in shadow:
            f = r["fires"]
            out(f"| {r['run_id']} | {r['iterations']}/{r['cap']} | {r['ended_by']} | "
                f"{dash(r['solved_at'])} | {'yes' if r['false_promise'] else 'no'} | "
                f"{','.join(map(str, r['workspace_changed'])) or '-'} | "
                f"{r['distinct_check_outputs_raw']}/{r['distinct_check_outputs_norm']} | "
                f"{dash(f['wiggum'])}{' (' + f['wiggum_guard'] + ')' if f['wiggum'] else ''} | "
                f"{dash(f['no_change'])} | {dash(f['same_check_output_raw'])}/"
                f"{dash(f['same_check_output_norm'])} |")
        out()
        summary[f"{model}/{ralph}"] = rules_table(shadow, out)

    if a.combined:
        out("\n## All shadow runs (every model and plugin arm)\n")
        summary["combined"] = rules_table([r for r in rows if r["mode"] == "shadow"], out)

    shadow_all = [r for r in rows if r["mode"] == "shadow" and r["ralph"] == "strict"]
    if len({r["model"] for r in shadow_all}) > 1:
        out("\n## All models, ralph-loop strict, shadow\n")
        summary["all/strict"] = rules_table(shadow_all, out)

    enforce = [r for r in rows if r["mode"] == "enforce"]
    if enforce:
        out("\n## Enforce runs (the plugin really ends the loop)\n")
        out("| run | iterations | ended by | Wiggum Break at | check passed at | "
            "ralph state file left | shadow runs of the same task: iterations, passed |")
        out("|---|---|---|---|---|---|---|")
        for r in enforce:
            same = [s for s in rows if s["mode"] == "shadow" and s["task"] == r["task"]
                    and s["model"] == r["model"] and s["ralph"] == r["ralph"]]
            ref = ", ".join(f"{s['iterations']}{'+' if s['solved_at'] else '-'}" for s in same) or "-"
            out(f"| {r['run_id']} | {r['iterations']}/{r['cap']} | {r['ended_by']} | "
                f"{dash(r['wiggum_break_at'])} | {dash(r['solved_at'])} | "
                f"{'yes' if r['ralph_state_left'] else 'no'} | {ref} |")
        out("\n(+ passed its check, - did not)")

    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(
            {"runs": rows, "rules": summary}, indent=2) + "\n")


if __name__ == "__main__":
    main()
