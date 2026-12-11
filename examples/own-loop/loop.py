#!/usr/bin/env python3
"""Your own agent loop with Wiggum Break and ArcheFlow, in Python.

    export WIGGUM_CHECK='python3 -m pytest -q'     # the loop is done when this passes
    loop.py [--max N] [--guards FILE]... [--remedies FILE] -- AGENT [ARGS...]

The same loop as loop.sh. `run_loop` takes any callable as the agent, so a
loop that lives inside a program (an agent SDK, a framework) can use it
without a subprocess for the agent:

    from loop import run_loop
    result = run_loop(lambda note: my_agent.run(prompt, extra=note),
                      guards=["team-rules.yaml"], remedies="ops.yaml")

Exit status: 0 the check passes, 1 --max iterations without a pass,
3 stopped (stuck, and nothing more to do about it here), 2 usage.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

WIGGUM = os.environ.get("WIGGUM_BIN") or "wiggum"
ARCHEFLOW = os.environ.get("ARCHEFLOW_BIN") or "archeflow"


def step(*args, cwd="."):
    """`wiggum step`: (exit status, the JSON line it prints)."""
    env = {**os.environ, "CLAUDE_PROJECT_DIR": os.path.abspath(cwd)}
    r = subprocess.run([WIGGUM, "step", *args], cwd=cwd, env=env, capture_output=True, text=True)
    lines = r.stdout.strip().splitlines()
    if r.returncode not in (0, 3) or not lines:
        raise RuntimeError(f"wiggum step {' '.join(args)} failed ({r.returncode}): {r.stderr}")
    return r.returncode, json.loads(lines[-1])


def own_rules(log, guards=(), cwd="."):
    """Your own stop rules (the project's .archeflow/guards/ and `guards`),
    evaluated by ArcheFlow on the log Wiggum writes: the deciding verdict
    (`guard`, `message`, `severity`, `action`), or None when none stops the loop."""
    if not shutil.which(ARCHEFLOW):
        return None
    if not guards and not glob.glob(os.path.join(cwd, ".archeflow/guards/*")):
        return None
    argv = [ARCHEFLOW, "guards", "check", os.path.basename(log).removesuffix(".jsonl"),
            "--events-dir", os.path.dirname(log), "--defaults", "none", "--format", "json"]
    for g in guards:
        argv += ["--guards", g]
    r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"archeflow guards check failed ({r.returncode}): {r.stderr}")
    return json.loads(r.stdout)["decision"] if r.returncode == 1 else None


def freeze_remedies(remedies=None, cwd="."):
    """The remedies in use now (the project's and `remedies`), written to a
    file outside the tree the agent works in. What the agent writes into a
    remedy file during the loop is then not run."""
    fd, frozen = tempfile.mkstemp(suffix=".yaml")
    os.close(fd)
    argv = [ARCHEFLOW, "break", "remedies", "--freeze", frozen]
    if remedies:
        argv += ["--remedies", remedies]
    r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        os.unlink(frozen)
        raise RuntimeError(f"archeflow break remedies failed ({r.returncode}): {r.stderr}")
    return frozen


def act(record, frozen, cwd="."):
    """`archeflow break act` with the frozen remedies: (applied, what it says)."""
    argv = [ARCHEFLOW, "break", "act", record, "--frozen-remedies", frozen, "--format", "json"]
    r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    if r.returncode not in (0, 1, 3):
        raise RuntimeError(f"archeflow break act failed ({r.returncode}): {r.stderr}")
    return r.returncode == 0, json.loads(r.stdout)


def run_loop(agent, max_iterations=20, guards=(), remedies=None, cwd=".", log=print):
    """Run `agent(note)` until the check passes.

    `agent` does one iteration and returns the agent's last message. `note`
    is None, or after a resume the text that says why the earlier run was
    stopped and what was done about it. Returns a dict: `status` ("passed",
    "stopped" or "limit"), `iterations`, and after a break `guard`, `cause`,
    `diagnosis` and `remedy`.

    A hard rule of yours stops the loop even when the check passes. The
    remedies are read once, before the agent runs.
    """
    frozen = freeze_remedies(remedies, cwd) if shutil.which(ARCHEFLOW) else None
    try:
        return _run(agent, max_iterations, guards, frozen, cwd, log)
    finally:
        if frozen:
            os.unlink(frozen)


def _run(agent, max_iterations, guards, frozen, cwd, log):
    result = {"status": "limit", "iterations": 0}
    _, out = step("--start", cwd=cwd)
    if out["passed"]:
        return {**result, "status": "passed"}
    note = None
    for i in range(1, max_iterations + 1):
        message = agent(note) or ""
        code, out = step("--message", message, cwd=cwd)
        result["iterations"] = i
        passes = out["passed"]
        if code != 3:
            verdict = own_rules(out["log"], guards, cwd=cwd)
            # A passing check is overridden by a hard rule only. Wiggum
            # records the break of your rule as it records its own.
            if verdict and (not passes or verdict["severity"] == "hard"):
                code, out = step("--break", verdict["guard"], "--reason", verdict["message"] or "", cwd=cwd)
                passes = False
        if passes:
            return {**result, "status": "passed"}
        if code != 3:  # 3: the loop is broken
            continue
        log(f"stopped after iteration {i} by {out['guard']}: {out['message']}")
        result.update(status="stopped", guard=out["guard"], record=out["record"])
        if not frozen:
            return result
        # Why was it stopped? If there is a remedy for that cause, run it.
        applied, said = act(out["record"], frozen, cwd=cwd)
        result.update(cause=said["diagnosed"], diagnosis=said["diagnosis"],
                      remedy=(said.get("remedy") or {}).get("description"))
        if not applied:  # no cause named, no remedy for it, or the remedy failed
            log(f"cause: {said['diagnosed'] or 'none of the known ones'}. "
                + said["diagnosis"]["instruction"])
            return result
        log(f"cause: {said['cause']}. remedy applied: {result['remedy']}")
        # Go on, once per loop: Wiggum refuses a second resume.
        code, out = step("--start", "--resume", cwd=cwd)
        if code == 3:
            log(out["message"])
            return result
        if out["passed"]:
            return {**result, "status": "passed"}
        note = said["note"]
        result["status"] = "limit"
    return result


def main(argv):
    max_iterations, guards, remedies = 20, [], None
    while argv and argv[0] != "--":
        if argv[0] == "--max" and len(argv) > 1:
            max_iterations = int(argv[1])
        elif argv[0] == "--guards" and len(argv) > 1:
            guards.append(argv[1])
        elif argv[0] == "--remedies" and len(argv) > 1:
            remedies = argv[1]
        else:
            print(__doc__, file=sys.stderr)
            return 2
        argv = argv[2:]
    command = argv[1:]
    if not command:
        print("loop.py: no agent command after --", file=sys.stderr)
        return 2
    note_file = os.path.abspath(".claude/wiggum/resume-note.md")

    def agent(note):
        env = dict(os.environ)
        if note:  # the command finds the note in a file, as with loop.sh
            with open(note_file, "w") as f:
                f.write(note + "\n")
            env["LOOP_NOTE_FILE"] = note_file
        return subprocess.run(command, env=env, capture_output=True, text=True).stdout

    result = run_loop(agent, max_iterations, guards, remedies,
                      log=lambda m: print(m, file=sys.stderr))
    if result["status"] == "passed":
        print(f"the check passes after {result['iterations']} iterations")
    elif result["status"] == "limit":
        print(f"no pass after {max_iterations} iterations", file=sys.stderr)
    return {"passed": 0, "limit": 1, "stopped": 3}[result["status"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
