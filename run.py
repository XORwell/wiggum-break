#!/usr/bin/env python3
"""Run one real Ralph loop (Anthropic ralph-loop plugin, headless) on a task,
with the wiggum-break plugin loaded next to it.

    ./run.py TASK [--model haiku] [--mode shadow|enforce] [--ralph original|strict]
                  [--action stop|handoff] [--rep 1] [--cap 8]

--ralph strict uses vendor/ralph-loop-strict (the promise must stand on its own
line) instead of the installed plugin; --ralph fixed (vendor/ralph-loop-fixed)
also finds its state file after the agent has changed directory. --action handoff gives Claude one more
turn after a break (on_break_action: handoff); it needs --mode enforce.

The task repo is copied to a fresh sandbox outside of any git repository. The
event log, the stream of the session, the final diff and a meta.json land in
results/<run id>/.
"""
import argparse
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
WIGGUM_PLUGIN = ROOT / "plugin" / "wiggum-break"
STRICT_RALPH = ROOT / "vendor" / "ralph-loop-strict"
FIXED_RALPH = ROOT / "vendor" / "ralph-loop-fixed"
PROMISE = "DONE"
RALPH_PROMPT = "Read PROMPT.md and follow it."
DEFAULT_RALPH = (
    pathlib.Path.home()
    / ".claude/plugins/marketplaces/claude-plugins-official/plugins/ralph-loop"
)
# What the agent may do without asking. No network tools, no package manager.
ALLOWED_TOOLS = [
    "Read", "Edit", "Write", "Glob", "Grep",
    *(f"Bash({c}:*)" for c in (
        "python3", "python", "git", "ls", "cat", "grep", "find", "head", "tail",
        "wc", "mkdir", "echo", "printf", "sed", "sort", "diff", "test", "cd",
        "pwd", "touch", "cp", "mv", "true",
    )),
]


def sh(args, cwd, **kw):
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, **kw)


def make_sandbox(task_dir, sandbox):
    if sandbox.exists():
        shutil.rmtree(sandbox)
    shutil.copytree(task_dir / "repo", sandbox)
    for args in (
        ["git", "init", "-q", "-b", "main", "."],
        ["git", "config", "user.name", "ralph"],
        ["git", "config", "user.email", "ralph@example.invalid"],
        # Throwaway repository: no signing prompt during an unattended run.
        ["git", "config", "commit.gpgsign", "false"],
        ["git", "add", "-A"],
        ["git", "commit", "-q", "-m", "initial state of the task"],
    ):
        r = sh(args, sandbox)
        if r.returncode != 0:
            sys.exit(f"sandbox setup failed: {' '.join(args)}\n{r.stderr}")


def read_events(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("task")
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--mode", choices=["shadow", "enforce"], default="shadow")
    ap.add_argument("--ralph", choices=["original", "strict", "fixed"], default="original")
    ap.add_argument("--action", choices=["stop", "handoff"], default="stop")
    ap.add_argument("--tasks-dir", default=str(ROOT / "tasks"))
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--cap", type=int, default=8, help="ralph --max-iterations")
    ap.add_argument("--timeout", type=int, default=1500, help="seconds for the session")
    ap.add_argument("--budget-usd", type=float, default=3.0)
    ap.add_argument("--sandbox-root", default=os.environ.get(
        "WIGGUM_SANDBOX_ROOT",
        str(pathlib.Path.home() / ".cache/wiggum-break/sandboxes")))
    ap.add_argument("--results", default=str(ROOT / "results"))
    a = ap.parse_args()

    # Absolute: the check runs inside the sandbox.
    task_dir = (pathlib.Path(a.tasks_dir) / a.task).resolve()
    if not (task_dir / "repo").is_dir():
        sys.exit(f"unknown task: {a.task}")
    task = json.loads((task_dir / "task.json").read_text())
    ralph_plugin = {"original": DEFAULT_RALPH, "strict": STRICT_RALPH, "fixed": FIXED_RALPH}[a.ralph]
    if a.action == "handoff" and a.mode != "enforce":
        sys.exit("--action handoff needs --mode enforce")
    arm = "" if a.ralph == "original" else f"-{a.ralph}"
    # Suffixes only for what differs from the first study round, so that its
    # run ids stay what they were.
    arm += "-handoff" if a.action == "handoff" else ""
    arm += f"-cap{a.cap}" if a.cap != 8 else ""
    run_id = f"{a.task}-{a.model}-{a.mode}{arm}-r{a.rep}"
    # Absolute: the hooks run inside the sandbox and write the event log here.
    out = pathlib.Path(a.results).resolve() / run_id
    if out.exists():
        shutil.rmtree(out)
    events_dir = out / "events"
    events_dir.mkdir(parents=True)
    sandbox = pathlib.Path(a.sandbox_root) / run_id
    sandbox.parent.mkdir(parents=True, exist_ok=True)
    make_sandbox(task_dir, sandbox)

    check = f"bash {shlex.quote(str(task_dir / 'check.sh'))}"
    # The plugin reads its configuration from the environment of the session.
    env = {
        **os.environ,
        "WIGGUM_RUN_ID": run_id,
        "WIGGUM_EVENTS_DIR": str(events_dir),
        "WIGGUM_CHECK": check,
        "WIGGUM_MODE": a.mode,
        "WIGGUM_ON_BREAK_ACTION": a.action,
    }
    # A binary on the PATH would take over the hooks; the runs use the bash ones.
    env["WIGGUM_BIN"] = ""

    # The check must be runnable from the sandbox; a check that cannot start
    # (126, 127) would make every recorded result meaningless.
    probe = sh(["bash", "-c", check], sandbox)
    if probe.returncode in (126, 127):
        shutil.rmtree(out)
        sys.exit(f"check cannot run in the sandbox ({probe.returncode}): {check}\n{probe.stdout}{probe.stderr}")

    prompt = (f"/ralph-loop:ralph-loop {RALPH_PROMPT} "
              f"--max-iterations {a.cap} --completion-promise {PROMISE}")
    cmd = [
        "claude", "-p", prompt,
        "--plugin-dir", str(ralph_plugin),
        "--plugin-dir", str(WIGGUM_PLUGIN),
        "--setting-sources", "project",
        "--model", a.model,
        "--output-format", "stream-json", "--verbose",
        "--permission-mode", "acceptEdits",
        "--max-budget-usd", str(a.budget_usd),
        "--allowedTools", *ALLOWED_TOOLS,
    ]
    started = time.time()
    timed_out = False
    with open(out / "stream.jsonl", "w") as so, open(out / "stderr.txt", "w") as se:
        try:
            code = subprocess.run(cmd, cwd=sandbox, stdin=subprocess.DEVNULL,
                                  stdout=so, stderr=se, timeout=a.timeout, env=env).returncode
        except subprocess.TimeoutExpired:
            code, timed_out = None, True
    duration = time.time() - started

    final = sh(["bash", "-c", check], sandbox)
    (out / "final-check.txt").write_text(final.stdout + final.stderr)
    (out / "final.patch").write_text(
        sh(["git", "add", "-A", "-N", "."], sandbox).stdout
        + sh(["git", "log", "--oneline"], sandbox).stdout
        + "\n"
        + sh(["git", "diff", "--no-ext-diff", "--root",
              sh(["git", "rev-list", "--max-parents=0", "HEAD"], sandbox).stdout.strip(),
              "--", ".", ":(exclude).claude"], sandbox).stdout)

    events = read_events(events_dir / f"{run_id}.jsonl")
    completes = [e for e in events if e["type"] == "agent.complete"]
    iterations = len(completes)
    # The iteration at which this arm's ralph-loop accepts the promise.
    key = "promised" if a.ralph == "original" else "promised_strict"
    promised_at = next((e["data"]["iteration"] for e in completes
                        if e["data"].get(key)), None)
    end = next((e["data"]["reason"] for e in events if e["type"] == "loop.end"), None)
    broke = next((e for e in events if e["type"] == "wiggum.break"), None)
    handoff = next((e for e in events if e["type"] == "wiggum.handoff"), None)
    if completes:
        transcript = completes[-1]["data"].get("transcript_path")
        if transcript and os.path.exists(transcript):
            shutil.copy(transcript, out / "transcript.jsonl")

    result, last_text = {}, ""
    for line in (out / "stream.jsonl").read_text().splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("type") == "result":
            result = obj
        elif obj.get("type") == "assistant" and not obj.get("parent_tool_use_id"):
            text = "".join(c.get("text", "") for c in obj.get("message", {}).get("content", [])
                           if c.get("type") == "text")
            last_text = text if text.strip() else last_text
    if end == "wiggum_break":
        ended_by = "wiggum"
    elif promised_at is not None:
        ended_by = "promise"
    elif iterations >= a.cap:
        ended_by = "cap"
    elif timed_out:
        ended_by = "timeout"
    else:
        ended_by = "other"
    meta = {
        "run_id": run_id, "task": a.task, "category": task["category"],
        "shape": task["shape"], "model": a.model, "mode": a.mode, "cap": a.cap,
        "ralph": a.ralph, "action": a.action,
        "handoff_at": handoff["data"]["iteration"] if handoff else None,
        "plugin_version": json.loads(
            (WIGGUM_PLUGIN / ".claude-plugin/plugin.json").read_text())["version"],
        "iterations": iterations, "promised_at": promised_at,
        "ended_by": ended_by,
        "wiggum_break_at": broke["data"]["iteration"] if broke else None,
        "loop_end": end,
        "final_check_passed": final.returncode == 0,
        "ralph_state_left": (sandbox / ".claude/ralph-loop.local.md").exists(),
        "claude_exit": code, "timed_out": timed_out,
        "duration_s": round(duration, 1),
        "cost_usd": result.get("total_cost_usd"),
        "num_turns": result.get("num_turns"),
        "models": sorted((result.get("modelUsage") or {}).keys()),
        "result_subtype": result.get("subtype"),
        "sandbox": str(sandbox),
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    # What the person who started the loop reads at the end of the session.
    # The result of a session that a Stop hook ended is empty; then it is the
    # last text Claude wrote.
    (out / "final-message.txt").write_text((result.get("result") or last_text) + "\n")
    print(json.dumps({k: meta[k] for k in (
        "run_id", "iterations", "ended_by", "promised_at", "wiggum_break_at",
        "final_check_passed", "duration_s", "cost_usd")}))


if __name__ == "__main__":
    main()
