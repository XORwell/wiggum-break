#!/usr/bin/env python3
"""What Wiggum Break costs by itself: time per turn and tokens in the context.

    ./overhead_bench.py            hook time only (no model)
    ./overhead_bench.py --tokens   also the context size with and without the
                                   plugin (a few one-word Haiku sessions)

The hooks are scripts (bash and jq, or the Rust binary); they call no model.
This measures the two places where they could still cost something:

1. time: one Stop hook call on a copy of a task repository, the working tree
   changing every turn, with a check that returns at once (so the time is the
   hook's own: hashing the tree, writing the log, evaluating the rules);
2. tokens: the input tokens of a one-word session with `ralph-loop` loaded,
   and with `ralph-loop` and `wiggum-break` loaded. The difference is what the
   plugin adds to the context of every request. A third arm loads a copy of
   the plugin whose five commands the model may call itself (as they were
   before 2026-12-03): their descriptions are then part of the context.

It also counts the bytes the hooks print in a turn without a break: what a
hook prints is the only way it can put text into the session.
Results: data/overhead.json (paper_numbers.py reads it).
"""
import argparse
import json
import os
import pathlib
import shutil
import statistics
import subprocess
import tempfile
import time

import run as ralph_run

ROOT = pathlib.Path(__file__).resolve().parent
PLUGIN = ROOT / "plugin" / "wiggum-break"
HOOK = PLUGIN / "scripts" / "wiggum.sh"
BINARY = ROOT / "cli" / "target" / "release" / "wiggum"
TURNS = 30


def hook_time(label, cmd, work):
    """Median and maximum time of a Stop hook call, and the bytes the hooks print."""
    project = pathlib.Path(work) / label
    ralph_run.make_sandbox((ROOT / "tasks-confirm" / "rename-api").resolve(), project)
    (project / ".claude").mkdir(exist_ok=True)
    (project / ".claude" / "ralph-loop.local.md").write_text(
        '---\nactive: true\niteration: 1\nsession_id: bench\nmax_iterations: 100\n'
        'completion_promise: "DONE"\nstarted_at: "2026-01-01T00:00:00Z"\n---\n\nwork\n')
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project), "WIGGUM_MODE": "shadow",
           "WIGGUM_CHECK": "echo failing; exit 1", "WIGGUM_EVENTS_DIR": str(project / ".claude" / "wiggum"),
           "WIGGUM_BIN": str(BINARY) if label == "rust" else ""}
    call = lambda what, payload: subprocess.run(
        [*cmd, what], input=json.dumps(payload), capture_output=True, text=True, cwd=project, env=env)
    p = call("prompt", {"session_id": "bench", "hook_event_name": "UserPromptSubmit",
                        "prompt": "/ralph-loop:ralph-loop work --max-iterations 100 --completion-promise DONE"})
    printed = len(p.stdout)
    times = []
    for i in range(TURNS):
        (project / f"turn-{i}.txt").write_text("work\n")  # the agent changed something
        t0 = time.perf_counter()
        s = call("stop", {"session_id": "bench", "hook_event_name": "Stop", "stop_hook_active": False,
                          "transcript_path": "/dev/null", "last_assistant_message": f"turn {i}"})
        times.append(1000 * (time.perf_counter() - t0))
        printed += len(s.stdout)
    log = next((project / ".claude" / "wiggum").glob("*.jsonl"))
    recorded = sum(1 for line in log.read_text().splitlines() if '"check.result"' in line)
    assert recorded == TURNS, f"{label}: {recorded} of {TURNS} turns recorded"
    return {"turns": TURNS, "median_ms": round(statistics.median(times)), "max_ms": round(max(times)),
            "bytes_printed_by_hooks": printed}


def context_tokens(plugins, reps):
    """Input tokens (with cached ones) of a one-word session with these plugins."""
    out = []
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["git", "init", "-q", d], check=True)
        cmd = ["claude", "-p", "Reply with the single word OK.", "--model", "haiku",
               "--setting-sources", "project", "--output-format", "json"]
        for p in plugins:
            cmd += ["--plugin-dir", str(p)]
        for _ in range(reps):
            r = subprocess.run(cmd, cwd=d, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
            res = json.loads(r.stdout)
            if isinstance(res, list):
                res = next(m for m in reversed(res) if m.get("type") == "result")
            u = res["usage"]
            out.append({"input_tokens": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                        + u.get("cache_read_input_tokens", 0), "num_turns": res.get("num_turns"),
                        "cost_usd": res.get("total_cost_usd")})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tokens", action="store_true", help="also measure the context size (model calls)")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--out", default=str(ROOT / "data" / "overhead.json"))
    a = ap.parse_args()
    out_path = pathlib.Path(a.out)
    result = json.loads(out_path.read_text()) if out_path.exists() else {}
    with tempfile.TemporaryDirectory() as work:
        result["hook"] = {"bash": hook_time("bash", ["bash", str(HOOK)], work)}
        if os.access(BINARY, os.X_OK):
            result["hook"]["rust"] = hook_time("rust", [str(BINARY), "hook"], work)
    result["hook"]["machine"] = "one laptop; times are for orientation"
    if a.tokens:
        ralph = ralph_run.ralph_plugin_dir("fixed") if hasattr(ralph_run, "ralph_plugin_dir") \
            else ROOT / "vendor" / "ralph-loop-fixed"
        base = context_tokens([ralph], a.reps)
        both = context_tokens([ralph, PLUGIN], a.reps)
        with tempfile.TemporaryDirectory() as d:
            callable_copy = pathlib.Path(d) / "wiggum-break"
            shutil.copytree(PLUGIN, callable_copy)
            for f in (callable_copy / "commands").glob("*.md"):
                f.write_text(f.read_text().replace("disable-model-invocation: true\n", "", 1))
            old = context_tokens([ralph, callable_copy], a.reps)
        med = lambda rs: statistics.median(r["input_tokens"] for r in rs)
        result["context"] = {
            "model": "haiku", "sessions_each": a.reps,
            "ralph_loop_only": base, "with_wiggum_break": both,
            "with_commands_callable_by_the_model": old,
            "median_input_tokens_ralph_loop_only": med(base),
            "median_input_tokens_with_wiggum_break": med(both),
            "added_tokens_per_request": med(both) - med(base),
            "added_tokens_per_request_with_callable_commands": med(old) - med(base),
        }
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items()}, indent=2)[:1500])


if __name__ == "__main__":
    main()
