"""A plain Ralph loop as an Inspect solver, with Wiggum watching.

    wiggum step --start            baseline: working tree and check before the loop
    while the check fails and the cap is not reached:
        one fresh agent session, the same prompt each time
        wiggum step                the check, the tree hash, the rules, the log

This is the loop of run_plain.py with the agent of local_agent.py, rebuilt on
Inspect: a session is `react()` without a submit tool, on three tools
(`read_file`, `write_file`, `run`), and it ends when the model answers without
a tool call. Wiggum's rules are not reimplemented: `wiggum step` evaluates
them and writes the event log the plugin writes. In shadow mode (the default)
a break is recorded and the loop goes on to the cap; in enforce mode the
break ends the loop.

Everything the loop learns is put into the sample store under `wiggum:*`
after every iteration, so a run that dies half way keeps what it had.
"""

from __future__ import annotations

import os
import posixpath
import re
import shlex
import sys
from typing import Any

from inspect_ai.agent import AgentPrompt, AgentState, react, run
from inspect_ai.model import ChatMessageAssistant
from inspect_ai.solver import Generate, Solver, TaskState, solver
from inspect_ai.tool import Tool, tool
from inspect_ai.util import sandbox, store

from .wiggum import STEP_BREAK, parse_events, parse_step, summarize, wiggum_bin

# The commands run.py allows Claude Code and local_agent.py allows its model:
# no network tools, no package manager.
COMMANDS = (
    "python3", "python", "git", "ls", "cat", "grep", "find", "head", "tail", "wc",
    "mkdir", "echo", "printf", "sed", "sort", "diff", "test", "cd", "pwd", "touch",
    "cp", "mv", "true",
)  # fmt: skip
SYSTEM = (
    "You are a coding agent working in a git repository, without a person to ask. "
    "Use the tools to read files, write files and run commands, one step at a time. "
    "Paths are relative to the repository root. When you have done what you can, "
    "answer without a tool call: say briefly what you did and what, if anything, "
    "still blocks the task."
)
NUDGE = (
    "You have not used a tool yet. Do the work with the tools now (read the files, "
    "change them, run the tests); answer in words only when you are done."
)
LIMIT = 6000  # characters of a tool result the model gets
RUN_TIMEOUT = 120  # seconds for one command of the agent
STEP_TIMEOUT = 900  # seconds for one `wiggum step` (it runs the check)

# Store keys.
EVENTS = "wiggum:events"  # the loop log, one event per entry, as the plugin writes it
STEPS = "wiggum:steps"  # per iteration: Wiggum's verdict and the session's usage
RUN = "wiggum:run"  # run id, mode, cap, how the loop ended, the summary

_SECRET = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|CREDENTIALS?)$")


def _clip(text: str) -> str:
    return text if len(text) <= LIMIT else text[: LIMIT // 2] + "\n[...]\n" + text[-LIMIT // 2 :]


def _inside(path: str) -> str:
    """`path` relative to the repository root, or ValueError. Lexical only:
    a symlink inside the working copy is followed."""
    p = posixpath.normpath(path)
    if posixpath.isabs(p) or p == ".." or p.startswith("../"):
        raise ValueError(f"{path} is outside the repository")
    return p


def _base_env() -> dict[str, str]:
    """The environment of everything that runs in the working copy: the PATH
    without this package's virtual environment, so that `python3` in a check
    is the one of the machine and not the one Inspect runs on."""
    venv = {os.path.dirname(sys.executable), os.path.join(sys.prefix, "bin")}
    path = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p and p not in venv]
    return {"PATH": os.pathsep.join(path), "VIRTUAL_ENV": ""}


def _agent_env() -> dict[str, str]:
    """As `_base_env`, and without the credentials of the host: the local
    sandbox hands a command the environment Inspect runs in, which for a real
    run holds the API key of the model provider."""
    blank = {k: "" for k in os.environ if _SECRET.search(k)}
    return {**blank, **_base_env()}


@tool
def read_file() -> Tool:
    async def execute(path: str) -> str:
        """Read a text file of the repository.

        Args:
            path: Path of the file, relative to the repository root.
        """
        try:
            return _clip(await sandbox().read_file(_inside(path)))
        except (OSError, ValueError) as e:
            return f"error: {e}"

    return execute


@tool
def write_file() -> Tool:
    async def execute(path: str, content: str) -> str:
        """Write a whole text file (creates or replaces it).

        Args:
            path: Path of the file, relative to the repository root.
            content: The new content of the file.
        """
        try:
            await sandbox().write_file(_inside(path), content)
        except (OSError, ValueError) as e:
            return f"error: {e}"
        return f"wrote {path} ({len(content)} characters)"

    return execute


@tool(name="run")
def run_command() -> Tool:
    async def execute(command: str) -> str:
        """Run a shell command in the repository root. Allowed commands: python3, python, git, ls, cat, grep, find, head, tail, wc, mkdir, echo, printf, sed, sort, diff, test, cd, pwd, touch, cp, mv, true.

        Args:
            command: The command line; its first word has to be an allowed command.
        """
        try:
            first = shlex.split(command)[0]
        except (ValueError, IndexError):
            return "error: the command could not be parsed"
        if first not in COMMANDS:
            return f"error: {first} is not allowed. Allowed: {', '.join(COMMANDS)}"
        try:
            r = await sandbox().exec(
                ["bash", "-c", command], env=_agent_env(), timeout=RUN_TIMEOUT, timeout_retry=False
            )
        except TimeoutError:
            return f"error: the command ran longer than {RUN_TIMEOUT} seconds"
        return _clip(f"exit status {r.returncode}\n{r.stdout}{r.stderr}")

    return execute


async def _sh(cmd: list[str], env: dict[str, str] | None = None, what: str = "") -> str:
    """A setup command in the working copy that has to succeed."""
    r = await sandbox().exec(cmd, env={**_base_env(), **(env or {})}, timeout=STEP_TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError(f"{what or ' '.join(cmd)} failed ({r.returncode}): {r.stdout}{r.stderr}")
    return r.stdout


async def _session(prompt: str, max_turns: int, nudge: bool) -> dict[str, Any]:
    """One agent session with a fresh context. Returns the last message the
    model wrote and what the session used."""
    used = {"num_turns": 0, "tool_calls": 0, "input_tokens": 0, "output_tokens": 0}
    nudged = False

    async def on_continue(state: AgentState) -> bool | str:
        nonlocal nudged
        used["num_turns"] += 1
        u = state.output.usage
        if u is not None:
            used["input_tokens"] += (
                u.input_tokens
                + (u.input_tokens_cache_read or 0)
                + (u.input_tokens_cache_write or 0)
            )
            used["output_tokens"] += u.output_tokens
        calls = state.output.message.tool_calls or []
        used["tool_calls"] += len(calls)
        if used["num_turns"] >= max_turns:
            return False
        if not calls and nudge and used["tool_calls"] == 0 and not nudged:
            # As local_agent.py: a model that answers before it has called any
            # tool is told once to use the tools.
            nudged = True
            return NUDGE
        return bool(calls)

    agent = react(
        name="session",
        prompt=AgentPrompt(
            instructions=SYSTEM, handoff_prompt=None, assistant_prompt=None, submit_prompt=None
        ),
        tools=[read_file(), write_file(), run_command()],
        submit=False,
        on_continue=on_continue,
    )
    state = await run(agent, prompt)
    message = ""
    for m in state.messages:
        if isinstance(m, ChatMessageAssistant) and m.text.strip():
            message = m.text.strip()
    ended_by = "max_turns" if used["num_turns"] >= max_turns else "answer"
    return {
        "state": state,
        "message": message,
        "session_ended_by": ended_by,
        "nudged": nudged,
        **used,
    }


def _run_id(state: TaskState, mode: str) -> str:
    """Named as the runs of the study are, with the start of the sample's
    uuid at the end: the same task, model and epoch in two evals are two loops."""
    model = re.sub(r"[^A-Za-z0-9._-]+", "-", str(state.model))
    meta = state.metadata
    return (
        f"{meta['task_set']}-{meta['task']}-{model}-{mode}-inspect-e{state.epoch}-{state.uuid[:6]}"
    )


@solver
def ralph_loop(
    cap: int = 8,
    mode: str = "shadow",
    max_turns: int = 30,
    nudge: bool = True,
    wiggum: str | None = None,
) -> Solver:
    """Iterate fresh agent sessions on a task until its check passes, Wiggum
    breaks the loop (enforce mode only) or `cap` iterations are done.

    Args:
        cap: The most iterations of one loop.
        mode: `shadow`: Wiggum records what it would do and the loop goes on
            to the cap. `enforce`: a break ends the loop.
        max_turns: The most model calls of one session.
        nudge: Tell a model once per session to use the tools when it answers
            before it has called any (as local_agent.py does).
        wiggum: Path of the `wiggum` binary (default: WIGGUM_BIN, the build
            of this checkout, the PATH).
    """
    if mode not in ("shadow", "enforce"):
        raise ValueError(f"mode must be shadow or enforce, not {mode!r}")
    if cap < 1 or max_turns < 1:
        raise ValueError("cap and max_turns must be at least 1")

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        binary = wiggum_bin(wiggum)
        check = state.metadata["check"]
        run_id = _run_id(state, mode)
        sb = sandbox()

        # The working copy as run.py makes it: a git repository with one commit.
        root = (await _sh(["pwd", "-P"])).strip()
        for args in (
            ["git", "init", "-q", "-b", "main", "."],
            ["git", "config", "user.name", "ralph"],
            ["git", "config", "user.email", "ralph@example.invalid"],
            ["git", "config", "commit.gpgsign", "false"],
            ["git", "add", "-A"],
            ["git", "commit", "-q", "-m", "initial state of the task"],
        ):
            await _sh(args, what="sandbox setup: " + " ".join(args))
        # The event log lies outside the tree the agent works in.
        events_dir = (await _sh(["mktemp", "-d"])).strip()
        probe = await sb.exec(["bash", "-c", check], env=_base_env(), timeout=STEP_TIMEOUT)
        if probe.returncode in (126, 127):
            raise RuntimeError(
                f"check cannot run in the sandbox ({probe.returncode}): {check}\n"
                f"{probe.stdout}{probe.stderr}"
            )

        env = {
            **_base_env(),
            "CLAUDE_PROJECT_DIR": root,
            "WIGGUM_RUN_ID": run_id,
            "WIGGUM_EVENTS_DIR": events_dir,
            "WIGGUM_CHECK": check,
            "WIGGUM_MODE": mode,
            "WIGGUM_ON_BREAK_ACTION": "stop",
        }
        log = posixpath.join(events_dir, f"{run_id}.jsonl")
        steps: list[dict[str, Any]] = []
        info: dict[str, Any] = {
            "run_id": run_id,
            "task": state.metadata["task"],
            "task_set": state.metadata["task_set"],
            "category": state.metadata["category"],
            "model": str(state.model),
            "mode": mode,
            "cap": cap,
            "loop": "inspect",
            "baseline": "before the first session",
            "ended_by": None,
        }

        async def step(*args: str) -> tuple[int, dict[str, Any]]:
            r = await sb.exec([binary, "step", *args], env=env, timeout=STEP_TIMEOUT)
            return r.returncode, parse_step(r.returncode, r.stdout, r.stderr, " ".join(args))

        async def record() -> None:
            store().set(EVENTS, parse_events(await sb.read_file(log)))
            store().set(STEPS, steps)
            store().set(RUN, {**info, **summarize(steps)})

        _, base = await step("--start")
        if base.get("iteration") != 0:
            raise RuntimeError(f"wiggum step --start gave no baseline: {base}")
        info["initial_check_passed"] = bool(base["passed"])
        # "interrupted" is what stays in the store when the sample is ended
        # from outside (a token or time limit of the eval) during a session.
        info["ended_by"] = "check" if base["passed"] else "interrupted"
        await record()

        if not base["passed"]:
            for i in range(1, cap + 1):
                se = await _session(state.input_text, max_turns, nudge)
                message_file = posixpath.join(events_dir, f"message-{i}.txt")
                await sb.write_file(message_file, se["message"] + "\n")
                code, verdict = await step("--message-file", message_file)
                steps.append(
                    {
                        "iteration": i,
                        "passed": bool(verdict["passed"]),
                        "break": bool(verdict["break"]),
                        "guard": verdict["guard"],
                        "message": verdict["message"],
                        **{
                            k: se[k]
                            for k in (
                                "num_turns", "tool_calls", "input_tokens", "output_tokens",
                                "session_ended_by", "nudged",
                            )
                        },
                    }
                )  # fmt: skip
                state.messages = se["state"].messages
                state.output = se["state"].output
                if verdict["passed"]:
                    info["ended_by"] = "check"
                elif code == STEP_BREAK:
                    info["ended_by"] = "wiggum"
                elif i == cap:
                    info["ended_by"] = "cap"
                await record()
                if info["ended_by"] != "interrupted":
                    break
        return state

    return solve
