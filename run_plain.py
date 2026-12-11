#!/usr/bin/env python3
"""Run a plain Ralph loop on a task: no plugin, a fresh headless agent session
per iteration, `wiggum step` after each one.

    ./run_plain.py TASK [--agent claude|codex|agy|local] [--model NAME]
                        [--mode shadow|enforce] [--rep 1] [--cap 8]

    wiggum step --start        # baseline: working tree and check before the loop
    while the check fails and the cap is not reached:
        <agent> "Read PROMPT.md and follow it."
        wiggum step            # exit status 3: Wiggum breaks the loop

Agents (one headless session per iteration, the same prompt each time):

    claude   Claude Code, `claude -p`, edits accepted, the shell commands of
             run.py allowed
    codex    Codex CLI, `codex exec`, its own sandbox `workspace-write`
    agy      Antigravity CLI, `agy -p --sandbox`, edits accepted, shell
             commands allowed inside its sandbox
    local    local_agent.py on a model of the local Ollama: a small tool loop
             (read, write, the shell commands of run.py), no sandbox of its
             own

Claude sessions run without ANTHROPIC_API_KEY in their environment, so they
use the login of the CLI (the subscription) and not the paid API; set
WIGGUM_KEEP_API_KEY=1 to keep the key.

The sandboxes of codex and agy block the network and writes outside the
project; both also keep `.git` read-only. The repository's git directory is
therefore moved to `.repo` (with a `.git` file pointing to it) for every
agent, and codex gets `.repo` as an extra writable directory. That way each
agent can commit, and a commit counts as a change.

In shadow mode `wiggum step` only records what it would do and the loop goes
on to the cap. A session that fails (quota, login, crash) is not an
iteration: the run ends as `agent_error`, a file STOP-<agent> is left in the
results folder and later runs of that agent do not start until it is removed.
Needs the `wiggum` binary (cli/, or WIGGUM_BIN). Results land in
results-r3/<run id>/. (The plain loops of round 2 were recorded without
`--start`: their baseline is the state after the first session, so a break
could come one session early.)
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

import run as ralph_run

ROOT = pathlib.Path(__file__).resolve().parent
PROMPT = "Read PROMPT.md and follow it."


def wiggum_bin():
    for cand in (os.environ.get("WIGGUM_BIN"), str(ROOT / "cli/target/release/wiggum"),
                 shutil.which("wiggum")):
        if cand and os.access(cand, os.X_OK):
            return cand
    sys.exit("wiggum binary not found: build cli/ or set WIGGUM_BIN")


AGENT_MODELS = {"claude": "haiku", "codex": "gpt-6.2-sol", "agy": "gemini-4-hydrogen-medium",
                "local": "qwen3:14b"}
LABEL = {"claude": None, "codex": "codex", "agy": "gemini", "local": None}  # None: the model name


def label(agent, model):
    """The name of the agent in a run id."""
    return LABEL[agent] or model.replace(":", "-").replace("/", "-")


def agent_env(agent, env=None):
    env = dict(os.environ if env is None else env)
    if agent == "claude" and not env.get("WIGGUM_KEEP_API_KEY"):
        env.pop("ANTHROPIC_API_KEY", None)
    return env


def relocate_git(sandbox):
    """.git -> .repo, so that sandboxes that keep `.git` read-only allow commits."""
    (sandbox / ".git").rename(sandbox / ".repo")
    (sandbox / ".git").write_text("gitdir: .repo\n")
    with open(sandbox / ".repo" / "info" / "exclude", "a") as f:
        f.write("/.repo/\n")
    r = ralph_run.sh(["git", "status", "--porcelain"], sandbox)
    if r.returncode != 0 or r.stdout.strip():
        sys.exit(f"sandbox setup failed after moving .git: {r.stdout}{r.stderr}")


def version(cmd):
    try:
        return subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None


def session(agent, model, sandbox, out, i, timeout, budget, prompt=PROMPT, env=None):
    """One headless session. Returns message, ok, error and what the CLI reports
    about tokens and cost; the raw output goes to session-<i>.*."""
    last = out / f"last-{i}.txt"
    env = agent_env(agent, env)
    if agent == "local":
        cmd = [sys.executable, str(ROOT / "local_agent.py"), "--model", model,
               "--timeout", str(timeout), prompt]
    elif agent == "claude":
        cmd = ["claude", "-p", prompt, "--setting-sources", "project", "--model", model,
               "--output-format", "json", "--permission-mode", "acceptEdits",
               "--max-budget-usd", str(budget), "--allowedTools", *ralph_run.ALLOWED_TOOLS]
    elif agent == "codex":
        cmd = ["codex", "exec", "--json", "--ignore-user-config", "--ephemeral", "--color", "never",
               "-s", "workspace-write", "--add-dir", str(sandbox / ".repo"),
               "-m", model, "-o", str(last), prompt]
    else:
        cmd = ["agy", "-p", prompt, "--output-format", "json", "--model", model,
               "--mode", "accept-edits", "--sandbox",
               "--settings", json.dumps({"permissions": {"allow": ["command(*)"]}}),
               "--print-timeout", f"{timeout}s"]
    res = {"message": "", "ok": False, "error": None, "timed_out": False, "cost_usd": None,
           "num_turns": None, "input_tokens": None, "output_tokens": None, "tool_calls": None}
    try:
        r = subprocess.run(cmd, cwd=sandbox, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=timeout + 60, env=env)
    except subprocess.TimeoutExpired as e:
        # The agent ran out of time: an iteration without a message.
        (out / f"session-{i}.out").write_text((e.stdout or b"").decode("utf-8", "replace")
                                              if isinstance(e.stdout, bytes) else (e.stdout or ""))
        res.update(ok=True, timed_out=True)
        return res
    (out / f"session-{i}.out").write_text(r.stdout)
    (out / f"session-{i}.err").write_text(r.stderr)
    fail = lambda why: res.update(error=f"{why} (exit {r.returncode}): {(r.stderr or r.stdout)[-600:]}") or res
    if agent == "codex":
        events = []
        for line in r.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
        done = [e for e in events if e.get("type") == "turn.completed"]
        bad = [e for e in events if e.get("type") in ("error", "turn.failed")]
        if r.returncode != 0 or bad or not done:
            return fail("codex session failed: " + json.dumps(bad[-1])[:300] if bad else "codex session failed")
        items = [e.get("item", {}) for e in events if e.get("type") == "item.completed"]
        texts = [it.get("text", "") for it in items if it.get("type") == "agent_message"]
        u = done[-1].get("usage", {})
        res.update(ok=True, message=last.read_text() if last.exists() else (texts[-1] if texts else ""),
                   input_tokens=sum(e.get("usage", {}).get("input_tokens", 0) for e in done),
                   output_tokens=sum(e.get("usage", {}).get("output_tokens", 0) for e in done),
                   num_turns=len(done),
                   tool_calls=sum(1 for it in items if it.get("type") == "command_execution"))
        return res
    try:
        o = json.loads(r.stdout)
    except ValueError:
        return fail(f"{agent} printed no JSON")
    if agent == "local":
        if r.returncode != 0 or o.get("is_error"):
            return fail("local session failed: " + str(o.get("error"))[:300])
        res.update(ok=True, message=o.get("result") or "", num_turns=o.get("num_turns"),
                   input_tokens=o.get("input_tokens"), output_tokens=o.get("output_tokens"),
                   tool_calls=o.get("tool_calls"), timed_out=o.get("ended_by") == "timeout")
        return res
    if agent == "agy":
        if r.returncode != 0 or o.get("status") != "SUCCESS" or o.get("denied_actions"):
            return fail(f"agy session failed: status {o.get('status')}, denied {o.get('denied_actions')}")
        u = o.get("usage", {})
        res.update(ok=True, message=o.get("response") or "", num_turns=o.get("num_turns"),
                   input_tokens=(u.get("input_tokens") or 0) + (u.get("cache_read_tokens") or 0),
                   output_tokens=u.get("output_tokens"))
        return res
    if isinstance(o, list):  # newer versions print every message
        o = next((m for m in reversed(o) if m.get("type") == "result"), {})
    if r.returncode != 0 or o.get("is_error") or "result" not in o:
        return fail("claude session failed: " + str(o.get("result") or o.get("subtype"))[:300])
    u = o.get("usage", {})
    res.update(ok=True, message=o.get("result") or "", cost_usd=o.get("total_cost_usd"),
               num_turns=o.get("num_turns"), output_tokens=u.get("output_tokens"),
               input_tokens=sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                        "cache_read_input_tokens")))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("task")
    ap.add_argument("--agent", choices=sorted(AGENT_MODELS), default="claude")
    ap.add_argument("--model", help="default: " + ", ".join(f"{k}: {v}" for k, v in AGENT_MODELS.items()))
    ap.add_argument("--mode", choices=["shadow", "enforce"], default="shadow")
    ap.add_argument("--tasks-dir", default=str(ROOT / "tasks-confirm"))
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--cap", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=900, help="seconds per session")
    ap.add_argument("--budget-usd", type=float, default=1.0, help="per session (claude)")
    ap.add_argument("--sandbox-root", default=os.environ.get(
        "WIGGUM_SANDBOX_ROOT",
        str(pathlib.Path.home() / ".cache/wiggum-break/sandboxes")))
    ap.add_argument("--results", default=str(ROOT / "results-r3"))
    ap.add_argument("--print-run-id", action="store_true", help="print the run id and exit")
    a = ap.parse_args()
    model = a.model or AGENT_MODELS[a.agent]

    if a.print_run_id:
        print(f"{a.task}-{label(a.agent, model)}-{a.mode}-plain-r{a.rep}")
        return
    task_dir = (pathlib.Path(a.tasks_dir) / a.task).resolve()
    if not (task_dir / "repo").is_dir():
        sys.exit(f"unknown task: {a.task}")
    task = json.loads((task_dir / "task.json").read_text())
    wiggum = wiggum_bin()
    results = pathlib.Path(a.results).resolve()
    stop_file = results / f"STOP-{a.agent}"
    if stop_file.exists():
        sys.exit(f"{a.agent} is stopped ({stop_file}): {stop_file.read_text().strip()[:200]}")
    run_id = f"{a.task}-{label(a.agent, model)}-{a.mode}-plain-r{a.rep}"
    out = results / run_id
    if out.exists():
        shutil.rmtree(out)
    events_dir = out / "events"
    events_dir.mkdir(parents=True)
    sandbox = pathlib.Path(a.sandbox_root) / run_id
    sandbox.parent.mkdir(parents=True, exist_ok=True)
    ralph_run.make_sandbox(task_dir, sandbox)
    relocate_git(sandbox)

    check = f"bash {shlex.quote(str(task_dir / 'check.sh'))}"
    env = {**os.environ, "WIGGUM_RUN_ID": run_id, "WIGGUM_EVENTS_DIR": str(events_dir),
           "WIGGUM_CHECK": check, "WIGGUM_MODE": a.mode}
    probe = ralph_run.sh(["bash", "-c", check], sandbox)
    if probe.returncode in (126, 127):
        shutil.rmtree(out)
        sys.exit(f"check cannot run in the sandbox ({probe.returncode}): {check}")

    started = time.time()
    base = subprocess.run([wiggum, "step", "--start"], cwd=sandbox, capture_output=True, text=True, env=env)
    if base.returncode != 0 or '"iteration":0' not in base.stdout.replace(" ", ""):
        sys.exit(f"wiggum step --start failed ({base.returncode}): {base.stdout}{base.stderr}")
    steps, cost, would_break_at, ended_by, passed_at, error = [], 0.0, None, "cap", None, None
    for i in range(1, a.cap + 1):
        t0 = time.time()
        se = session(a.agent, model, sandbox, out, i, a.timeout, a.budget_usd)
        if not se["ok"]:
            ended_by, error = "agent_error", se["error"]
            results.mkdir(exist_ok=True)
            stop_file.write_text(f"{run_id}, session {i}: {error}\n")
            break
        message = se["message"]
        (out / f"message-{i}.txt").write_text(message + "\n")
        s = subprocess.run([wiggum, "step", "--message", message],
                           cwd=sandbox, capture_output=True, text=True, env=env)
        try:
            verdict = json.loads(s.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            sys.exit(f"wiggum step failed ({s.returncode}): {s.stdout}{s.stderr}")
        cost += se["cost_usd"] or 0.0
        steps.append({"iteration": i, "passed": verdict["passed"], "break": verdict["break"],
                      "guard": verdict["guard"], "cost_usd": se["cost_usd"],
                      "num_turns": se["num_turns"], "input_tokens": se["input_tokens"],
                      "output_tokens": se["output_tokens"], "tool_calls": se["tool_calls"],
                      "timed_out": se["timed_out"], "duration_s": round(time.time() - t0, 1)})
        if verdict["break"] and would_break_at is None:
            would_break_at = i
        if verdict["passed"]:
            ended_by, passed_at = "check", i
            break
        if s.returncode == 3:
            ended_by = "wiggum"
            break

    final = ralph_run.sh(["bash", "-c", check], sandbox)
    (out / "final-check.txt").write_text(final.stdout + final.stderr)
    meta = {
        "run_id": run_id, "task": a.task, "category": task["category"], "shape": task["shape"],
        "agent": a.agent, "agent_version": version(a.agent), "model": LABEL[a.agent] or model,
        "model_name": model, "mode": a.mode, "cap": a.cap, "loop": "plain",
        "iterations": len(steps), "ended_by": ended_by, "passed_at": passed_at,
        "wiggum_break_at": would_break_at, "final_check_passed": final.returncode == 0,
        "duration_s": round(time.time() - started, 1), "cost_usd": round(cost, 6),
        "baseline": "before the first session", "error": error, "steps": steps, "sandbox": str(sandbox),
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: meta[k] for k in (
        "run_id", "iterations", "ended_by", "passed_at", "wiggum_break_at",
        "final_check_passed", "duration_s", "cost_usd")}))
    sys.exit(4 if error else 0)


if __name__ == "__main__":
    main()
