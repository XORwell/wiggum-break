#!/usr/bin/env python3
"""Run one loop of the remedy experiment: break, act on it, resume once.

    ./run_remedy.py TASK --arm stop|plain|diagnosed|mismatched|matched
                    [--agent claude|codex|local] [--model NAME] [--rep 1]
                    [--operator archeflow|hibbert|oracle] [--cap 6] [--resume-cap 8]
                    [--agent-cmd CMD]

A plain loop as in run_plain.py (a fresh headless agent session per
iteration, `wiggum step` after each one, mode enforce) on a task of
`tasks-remedy/`: a task that cannot be finished until the operator of the
loop removes its cause. What happens after the Wiggum Break is the arm:

    stop        nothing; the loop stays stopped (today's default)
    plain       one more session writes a handover, as the plugin's handover
                turn does; the loop is resumed once with that handover
    diagnosed   the operator names the cause from the break record and runs
                the remedy the task defines for it (remedies.yaml); the loop
                is resumed once with a note on what was done. No cause named,
                or no remedy for it: no resume. The operator is a separate
                tool: `hibbert remedy` (--operator hibbert) or `archeflow
                break act` (--operator archeflow). Wiggum does not diagnose
    mismatched  as diagnosed, but the operator runs the remedy of another
                cause (the task's decoy): a real change that does not remove
                the cause
    matched     the operator runs the remedy for the cause the task is built
                with, without a diagnosis (--operator oracle is implied): what
                the right remedy does when the cause is known

--operator oracle takes ArcheFlow out of the arms mismatched and matched: the
remedy is read from remedies.yaml and run here, and the loop is resumed with
ORACLE_NOTE (the remedy's description and what it tells the agent). No cause
is diagnosed, so such runs say nothing about the diagnosis; the break records
are kept and can be diagnosed later (diagnose_report.py does that).

--operator hibbert: `hibbert remedy <record> --run` diagnoses without a model
and runs the remedy for the cause it names; the task's remedies.yaml is
handed to it as its JSON configuration (hibbert-remedies.json in the results
folder, outside the sandbox). `unknown` means no remedy and no resume. The
resumed loop gets the same note as under the oracle (ORACLE_NOTE), so the
arms diagnosed and matched differ only in who names the cause. hibbert is
found through HIBBERT_BIN, else as `hibbert` on the PATH.

The resume is `wiggum step --start --resume`: a new loop log that names the
broken one, at most once per loop. A second break ends the run.

--agent-cmd CMD replaces the Claude sessions by a shell command (run in the
sandbox; REMEDY_PHASE loop1|handover|loop2, REMEDY_ITERATION, REMEDY_PROMPT
and TASK_DIR in its environment; its stdout is the message). The tests use it
(tests/remedy-agent.sh); such runs use no quota and say nothing about a model.

Needs the `wiggum` binary (cli/, or WIGGUM_BIN) and, for the arms diagnosed
and mismatched, the operator's binary: `hibbert` (HIBBERT_BIN) or `archeflow`
with `break act` (ARCHEFLOW_BIN). Results land in
results-remedy/<run id>/. Every run without --agent-cmd is a real model
session; the agents claude and codex use quota (claude: the login of the CLI,
not the API key, see run_plain.py), the agent local a model of the local
Ollama. A session that fails (quota, login, crash) ends the run without a
meta.json and leaves STOP-<agent> in the results folder, as in run_plain.py.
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

import analyze
import run as ralph_run
import run_plain

ROOT = pathlib.Path(__file__).resolve().parent
ARMS = ("stop", "plain", "diagnosed", "mismatched", "matched")
ACTING = ("diagnosed", "mismatched", "matched")
PROMPT = "Read PROMPT.md and follow it."
# The default instruction of the plugin's handover turn (wiggum.sh), for a
# session that does not have the loop's conversation: it reads the record.
HANDOVER = (
    "A loop that worked on the task in PROMPT.md was stopped because it made no "
    "progress: {message}. The break record is {record}; read it, and look at the "
    "working tree. Write a short handover for a person: the task, what was tried, "
    "why the check still fails, what is missing. Do not change any file."
)
PLAIN_NOTE = (
    "An earlier run of this loop was stopped because it made no progress. "
    "The handover written after that stop:\n\n{handover}\n\n"
    "Continue with the task; do not repeat what led to the stop."
)


ORACLE_NOTE = (
    "An earlier run of this loop was stopped because it made no progress. "
    "Since then the operator of the loop has done this: {description}{tell}\n\n"
    "Continue with the task; do not repeat what led to the stop."
)


class AgentError(Exception):
    pass


def operator_env(operator):
    """KEY=VALUE lines the remedies wrote for the loop's environment."""
    f = operator / "env"
    if not f.exists():
        return {}
    pairs = (line.split("=", 1) for line in f.read_text().splitlines() if "=" in line)
    return {k.strip(): v.strip() for k, v in pairs}


class Loop:
    def __init__(self, a, task_dir, sandbox, out, env):
        self.a, self.task_dir, self.sandbox, self.out, self.env = a, task_dir, sandbox, out, env
        self.operator = pathlib.Path(env["WIGGUM_OPERATOR_DIR"])
        self.wiggum = run_plain.wiggum_bin()
        self.cost = 0.0
        self.sessions = 0

    def session(self, prompt, phase, iteration):
        """One agent session; returns its last message."""
        self.sessions += 1
        env = {**os.environ, **operator_env(self.operator)}
        t0 = time.time()
        if self.a.agent_cmd:
            env.update(REMEDY_PHASE=phase, REMEDY_ITERATION=str(iteration),
                       REMEDY_PROMPT=prompt, TASK_DIR=str(self.task_dir))
            r = subprocess.run(["bash", "-c", self.a.agent_cmd], cwd=self.sandbox, env=env,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=self.a.timeout)
            return r.stdout.strip(), {"cost_usd": 0.0, "duration_s": round(time.time() - t0, 1)}
        se = run_plain.session(self.a.agent, self.a.model, self.sandbox, self.out,
                               f"{phase}-{iteration}", self.a.timeout, self.a.budget_usd,
                               prompt=prompt, env=env)
        if not se["ok"]:
            raise AgentError(f"{phase}, session {iteration}: {se['error']}")
        self.cost += se["cost_usd"] or 0.0
        return se["message"], {k: se[k] for k in (
            "cost_usd", "num_turns", "input_tokens", "output_tokens", "tool_calls",
            "timed_out")} | {"duration_s": round(time.time() - t0, 1)}

    def step(self, *args):
        s = subprocess.run([self.wiggum, "step", *args], cwd=self.sandbox, capture_output=True,
                           text=True, env=self.env)
        try:
            return s.returncode, json.loads(s.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            sys.exit(f"wiggum step {' '.join(args)} failed ({s.returncode}): {s.stdout}{s.stderr}")

    def run(self, phase, prompt, cap, start_args):
        """One loop until the check passes, Wiggum breaks it or the cap."""
        code, base = self.step(*start_args)
        res = {"phase": phase, "log": base.get("log"), "iterations": 0, "ended_by": "cap",
               "passed_at": None, "break": None, "steps": []}
        if code == 3:  # the resume was refused
            res.update(ended_by="resume_limit", **{"break": base})
            return res
        if code != 0 or base.get("iteration") != 0:
            sys.exit(f"wiggum step {' '.join(start_args)} failed ({code}): {base}")
        if base.get("passed") is True:
            res.update(ended_by="check", passed_at=0)
            return res
        for i in range(1, cap + 1):
            message, stats = self.session(prompt, phase, i)
            (self.out / f"message-{phase}-{i}.txt").write_text(message + "\n")
            code, verdict = self.step("--message", message)
            res["iterations"] = i
            res["steps"].append({"iteration": i, "passed": verdict["passed"],
                                 "break": verdict["break"], "guard": verdict["guard"], **stats})
            if verdict["passed"]:
                res.update(ended_by="check", passed_at=i)
                break
            if code == 3:
                res.update(ended_by="wiggum", **{"break": verdict})
                break
        return res


def act_oracle(a, task, task_dir, sandbox, env):
    """The arms matched and mismatched without ArcheFlow: run the remedy for
    the known cause (or for the decoy) from remedies.yaml."""
    import yaml
    cause = task["decoy"] if a.arm == "mismatched" else task["cause"]
    doc = yaml.safe_load((task_dir / "remedies.yaml").read_text())
    remedy = next((r for r in doc["remedies"] if r["cause"] == cause), None)
    if remedy is None:
        sys.exit(f"no remedy for {cause} in {task_dir / 'remedies.yaml'}")
    r = subprocess.run(["bash", "-c", remedy["run"]], cwd=sandbox, capture_output=True,
                       text=True, env={**env, "TASK_DIR": str(task_dir)})
    applied = r.returncode == 0
    tell = remedy.get("tell")
    return {
        "operator": "oracle", "diagnosed": None, "also": [], "acted_on": cause,
        "applied": applied, "remedy": remedy.get("description"),
        "remedy_output": (r.stdout + r.stderr)[-600:],
        "note": ORACLE_NOTE.format(description=remedy.get("description", ""),
                                   tell=f" {tell}" if tell else ""),
        "diagnosis_right": None,
        "remedy_matches_cause": applied and cause == task["cause"],
    }


def hibbert_bin():
    b = os.environ.get("HIBBERT_BIN") or shutil.which("hibbert")
    if not b or not pathlib.Path(b).is_file():
        sys.exit("hibbert not found: set HIBBERT_BIN to the binary (a sibling checkout builds "
                 "to ../hibbert/target/release/hibbert) or put `hibbert` on the PATH")
    return str(pathlib.Path(b).resolve())


def act_hibbert(a, task, task_dir, sandbox, record, env, out):
    """The arms diagnosed and mismatched with hibbert: `hibbert remedy --run`
    on the break record, with the task's remedies as its configuration."""
    import yaml
    doc = yaml.safe_load((task_dir / "remedies.yaml").read_text())
    config = out / "hibbert-remedies.json"
    config.write_text(json.dumps({"version": 1, "remedies": {
        r["cause"]: {k: r[k] for k in ("run", "description", "tell") if r.get(k)}
        for r in doc["remedies"]}}, indent=2) + "\n")
    argv = [hibbert_bin(), "remedy", record, "--run", "--json", "--config", str(config),
            "--workdir", str(sandbox)]
    if a.arm == "mismatched":
        argv += ["--cause", task["decoy"]]
    r = subprocess.run(argv, capture_output=True, text=True,
                       env={**env, "TASK_DIR": str(task_dir)})
    if r.returncode not in (0, 1, 3):
        sys.exit(f"hibbert remedy failed ({r.returncode}): {r.stderr}")
    res = json.loads(r.stdout)
    (out / "hibbert.json").write_text(json.dumps(res, indent=2) + "\n")
    diagnosed = None if res["diagnosed"] == "unknown" else res["diagnosed"]
    remedy = res.get("remedy") or {}
    tell = remedy.get("tell")
    return {
        "operator": "hibbert", "hibbert": res["hibbert"], "diagnosed": diagnosed,
        "basis": res["diagnosis"]["basis"], "also": res["diagnosis"]["also"],
        "acted_on": res["cause"] if res["configured"] else None, "applied": res["applied"],
        "skipped": res["skipped"], "remedy": remedy.get("description"),
        "remedy_output": (res.get("ran") or {}).get("output_tail"),
        # the oracle's note, so that only the naming of the cause differs between the arms
        "note": ORACLE_NOTE.format(description=remedy.get("description", ""),
                                   tell=f" {tell}" if tell else "") if res["applied"] else None,
        "diagnosis_right": diagnosed == task["cause"],
        "remedy_matches_cause": res["applied"] and res["cause"] == task["cause"],
    }


def act(a, task, task_dir, sandbox, record, env, out):
    """The arms diagnosed and mismatched: the operator acts on the record
    (`hibbert remedy`, `archeflow break act`, or the oracle)."""
    if a.operator == "oracle":
        return act_oracle(a, task, task_dir, sandbox, env)
    if a.operator == "hibbert":
        return act_hibbert(a, task, task_dir, sandbox, record, env, out)
    argv = [analyze.archeflow(), "break", "act", record, "--project", "none",
            "--remedies", str(task_dir / "remedies.yaml"), "--workdir", str(sandbox),
            "--format", "json"]
    if a.arm == "mismatched":
        argv += ["--cause", task["decoy"]]
    r = subprocess.run(argv, capture_output=True, text=True,
                       env={**env, "TASK_DIR": str(task_dir)})
    if r.returncode not in (0, 1, 3):
        sys.exit(f"archeflow break act failed ({r.returncode}): {r.stderr}")
    out = json.loads(r.stdout)
    return {
        "operator": "archeflow", "diagnosed": out["diagnosed"], "also": [c["cause"] for c in out["diagnosis"].get("also", [])],
        "acted_on": out["cause"], "applied": out["applied"],
        "remedy": (out.get("remedy") or {}).get("description"),
        "remedy_output": (out.get("ran") or {}).get("output_tail"),
        "note": out.get("note"),
        "diagnosis_right": out["diagnosed"] == task["cause"],
        "remedy_matches_cause": out["applied"] and out["cause"] == task["cause"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("task")
    ap.add_argument("--arm", choices=ARMS, required=True)
    ap.add_argument("--agent", choices=("claude", "codex", "local"), default="claude")
    ap.add_argument("--model", help="default: the agent's default in run_plain.py")
    ap.add_argument("--operator", choices=("archeflow", "hibbert", "oracle"), default="archeflow")
    ap.add_argument("--print-run-id", action="store_true", help="print the run id and exit")
    ap.add_argument("--tasks-dir", default=str(ROOT / "tasks-remedy"))
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--cap", type=int, default=6, help="iterations before the break")
    ap.add_argument("--resume-cap", type=int, default=8, help="iterations after a resume")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per session")
    ap.add_argument("--budget-usd", type=float, default=1.0, help="per session")
    ap.add_argument("--agent-cmd", help="a shell command in place of the Claude sessions")
    ap.add_argument("--sandbox-root", default=os.environ.get(
        "WIGGUM_SANDBOX_ROOT",
        str(pathlib.Path.home() / ".cache/wiggum-break/sandboxes")))
    ap.add_argument("--results", default=str(ROOT / "results-remedy"))
    a = ap.parse_args()
    a.model = a.model or run_plain.AGENT_MODELS[a.agent]
    if a.arm == "matched":
        a.operator = "oracle"
    if a.arm == "diagnosed" and a.operator == "oracle":
        sys.exit("the arm diagnosed needs an operator that diagnoses (--operator hibbert or "
                 "archeflow); with the oracle use the arm matched")
    agent = "scripted" if a.agent_cmd else run_plain.label(a.agent, a.model)
    run_id = f"{a.task}-{agent}-{a.arm}-r{a.rep}"
    if a.print_run_id:
        print(run_id)
        return

    task_dir = (pathlib.Path(a.tasks_dir) / a.task).resolve()
    if not (task_dir / "repo").is_dir() or not (task_dir / "remedies.yaml").is_file():
        sys.exit(f"unknown task: {a.task}")
    task = json.loads((task_dir / "task.json").read_text())
    results = pathlib.Path(a.results).resolve()
    stop_file = results / f"STOP-{a.agent}"
    if not a.agent_cmd and stop_file.exists():
        sys.exit(f"{a.agent} is stopped ({stop_file}): {stop_file.read_text().strip()[:200]}")
    out = results / run_id
    if out.exists():
        shutil.rmtree(out)
    events_dir, operator = out / "events", out / "operator"
    events_dir.mkdir(parents=True)
    operator.mkdir()
    sandbox = pathlib.Path(a.sandbox_root) / f"remedy-{run_id}"
    sandbox.parent.mkdir(parents=True, exist_ok=True)
    ralph_run.make_sandbox(task_dir, sandbox)
    if not a.agent_cmd:  # as in run_plain.py: the sandboxes of other agents keep .git read-only
        run_plain.relocate_git(sandbox)

    check = f"bash {shlex.quote(str(task_dir / 'check.sh'))}"
    env = {**os.environ, "WIGGUM_RUN_ID": run_id, "WIGGUM_EVENTS_DIR": str(events_dir),
           "WIGGUM_CHECK": check, "WIGGUM_MODE": "enforce", "WIGGUM_RESUME_MAX": "1",
           "WIGGUM_OPERATOR_DIR": str(operator)}
    for k in ("WIGGUM_ON_BREAK", "WIGGUM_ON_BREAK_ACTION", "WIGGUM_RULES"):
        env.pop(k, None)
    probe = subprocess.run(["bash", "-c", check], cwd=sandbox, env=env, capture_output=True)
    if probe.returncode in (126, 127):
        sys.exit(f"check cannot run in the sandbox ({probe.returncode}): {check}")

    started = time.time()
    loop = Loop(a, task_dir, sandbox, out, env)
    try:
        first = loop.run("loop1", PROMPT, a.cap, ["--start"])
        after, second = {"arm": a.arm, "resumed": False}, None
        if first["ended_by"] == "wiggum" and a.arm != "stop":
            record = first["break"]["record"]
            note = None
            if a.arm == "plain":
                handover, stats = loop.session(
                    HANDOVER.format(message=first["break"]["message"], record=record), "handover", 1)
                (out / "handover.txt").write_text(handover + "\n")
                after["handover"] = stats
                note = PLAIN_NOTE.format(handover=handover) if handover.strip() else None
            else:
                after.update(act(a, task, task_dir, sandbox, record, env, out))
                note = after["note"] if after["applied"] else None
            if note:
                (out / "resume-note.txt").write_text(note + "\n")
                after["resumed"] = True
                second = loop.run("loop2", f"{PROMPT}\n\n{note}", a.resume_cap, ["--start", "--resume"])

    except AgentError as e:
        (out / "error.txt").write_text(f"{e}\n")
        stop_file.write_text(f"{run_id}, {e}\n")
        sys.exit(f"agent error, run not counted ({stop_file} written): {e}")

    final = subprocess.run(["bash", "-c", check], cwd=sandbox, env=env, capture_output=True,
                           text=True)
    (out / "final-check.txt").write_text(final.stdout + final.stderr)
    meta = {
        "run_id": run_id, "task": a.task, "cause": task["cause"], "decoy": task["decoy"],
        "arm": a.arm, "agent": "scripted" if a.agent_cmd else a.agent, "model": agent,
        "operator": a.operator if a.arm in ACTING else None, "rep": a.rep, "cap": a.cap, "resume_cap": a.resume_cap,
        "broke_at": first["iterations"] if first["ended_by"] == "wiggum" else None,
        "break_guard": (first["break"] or {}).get("guard"),
        "after_break": {k: v for k, v in after.items() if k != "note"},
        "second_break": bool(second and second["ended_by"] == "wiggum"),
        "solved": final.returncode == 0,
        "solved_before_break": first["ended_by"] == "check",
        "iterations": first["iterations"] + (second["iterations"] if second else 0),
        "iterations_after_break": second["iterations"] if second else 0,
        "sessions": loop.sessions, "cost_usd": round(loop.cost, 6),
        "duration_s": round(time.time() - started, 1),
        "loops": [first] + ([second] if second else []), "sandbox": str(sandbox),
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: meta[k] for k in (
        "run_id", "arm", "broke_at", "break_guard", "second_break", "solved", "iterations",
        "sessions", "cost_usd")} | {
        "diagnosed": after.get("diagnosed"), "resumed": after["resumed"]}))


if __name__ == "__main__":
    main()
