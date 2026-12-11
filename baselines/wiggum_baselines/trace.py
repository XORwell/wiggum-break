"""What a detector is shown: a trace of steps, and the mappings that build one.

The upstream detectors read a stream of tool calls ("actions"), their results
("observations") and the model's text. The study export holds one record per
Ralph iteration instead. A mapping says what is put in place of the action
and the observation; the README states what each mapping does to the meaning
of a detector's thresholds.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

Kind = Literal["call", "text", "prompt"]


@dataclass(frozen=True)
class Step:
    """One thing a detector can see.

    call    a tool call and its result (`tool`, `action`, `observation`)
    text    a response of the model without a tool call (`text`)
    prompt  a new user prompt: the start of a new run of the agent
    """

    kind: Kind
    iteration: int
    tool: str = ""
    action: str = ""
    observation: str = ""
    text: str = ""


@dataclass
class Trace:
    """The steps of one loop (or one session), and for the Wiggum rules the
    event log they are read from."""

    name: str
    steps: list[Step]
    events: list[dict] = field(default_factory=list)


# --- iteration granularity: the study export ---------------------------------

def external_steps(rec) -> list[Step]:
    """Mapping `ext`: one tool call per iteration, built from the evidence
    Wiggum reads. The action is the hash of the working tree after the
    iteration (what the agent's work amounted to), the observation is the
    result of the check (pass or fail, and the hash of its output with
    durations removed). The baseline before the first iteration is no step:
    no agent acted."""
    out = []
    for it in sorted(rec.checks):
        c = rec.checks[it]
        tree = rec.states.get(it)
        out.append(Step(
            kind="call", iteration=it, tool="iteration",
            action=f"tree:{tree}" if tree is not None else f"tree:unknown:{it}",
            observation=f"{'pass' if c.get('passed') else 'fail'}:"
                        f"{c.get('output_hash_norm', c.get('output_hash'))}",
        ))
    return out


def transcript_steps(rec, prompt_between: bool) -> list[Step]:
    """Mapping `txt`: one response without a tool call per iteration, the end
    of the agent's last message (the export keeps its last 600 characters).
    With `prompt_between` the prompt that a Ralph loop sends again before
    every iteration is a step of its own, as an in-process detector would
    see it."""
    out = []
    for it in sorted(rec.completes):
        if prompt_between:
            out.append(Step(kind="prompt", iteration=it))
        out.append(Step(kind="text", iteration=it,
                        text=rec.completes[it].get("message_tail") or ""))
    return out


# --- tool-call granularity: Codex session streams -----------------------------

def codex_session_steps(path: Path, iteration: int) -> list[Step]:
    """The steps of one `codex exec --json` session: every completed command
    (action: the command line; observation: exit code and output), file change
    (action: kind and file name; observation: status), web search, and every
    message of the agent as a text step. Sandbox paths differ between runs and
    not within one, so they are left as they are."""
    out = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        o = json.loads(line)
        if o.get("type") != "item.completed":
            continue
        item = o.get("item") or {}
        t = item.get("type")
        if t == "command_execution":
            out.append(Step(kind="call", iteration=iteration, tool="shell",
                            action=item.get("command") or "",
                            observation=f"exit {item.get('exit_code')}\n"
                                        f"{item.get('aggregated_output') or ''}"))
        elif t == "file_change":
            changes = sorted((c.get("kind") or "", c.get("path") or "")
                             for c in item.get("changes") or [])
            out.append(Step(kind="call", iteration=iteration, tool="file_change",
                            action=json.dumps(changes),
                            observation=str(item.get("status"))))
        elif t == "web_search":
            out.append(Step(kind="call", iteration=iteration, tool="web_search",
                            action=str(item.get("query") or item.get("id") or ""),
                            observation=str(item.get("status") or "")))
        elif t == "agent_message":
            out.append(Step(kind="text", iteration=iteration, text=item.get("text") or ""))
    return out
