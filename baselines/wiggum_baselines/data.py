"""The recorded loops: the study export (`data/runs/*.jsonl`) and the raw
Codex sessions of the remedy experiment (`results-remedy/`, not in git)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .trace import Step, codex_session_steps

EXPORT_SETS = ("round1", "round1-invalid", "round2", "round3")


@dataclass
class Loop:
    """One record of the export, with what the measures need read out."""

    raw: dict
    set: str
    run_id: str
    task: str
    agent: str
    mode: str
    kind: str            # plugin | plain
    task_set: str
    iterations: int
    ended_by: str
    events: list[dict]
    checks: dict[int, dict] = field(default_factory=dict)
    states: dict[int, str] = field(default_factory=dict)
    completes: dict[int, dict] = field(default_factory=dict)
    tool_calls: list[int | None] | None = None

    @property
    def key(self) -> str:
        """Run ids repeat between rounds; with the set they are unique."""
        return f"{self.set}/{self.run_id}"

    @property
    def solved_at(self) -> int | None:
        return next((i for i in sorted(self.checks) if self.checks[i].get("passed")), None)

    @property
    def has_checks(self) -> bool:
        return bool(self.checks)

    @property
    def cls(self) -> str:
        """As paper_numbers.py: `passing` when the check passed in some
        iteration, `stuck` when it never passed and the loop ran to its cap,
        `other` when it never passed and ended for another reason."""
        if self.solved_at is not None:
            return "passing"
        return "stuck" if self.ended_by == "cap" else "other"

    @property
    def stratum(self) -> str:
        if self.set == "round1":
            return "pilot" if self.task_set == "pilot" else "round1"
        return self.set


def load_export(root: Path) -> list[Loop]:
    out = []
    for name in EXPORT_SETS:
        f = root / "data" / "runs" / f"{name}.jsonl"
        if not f.exists():
            raise SystemExit(f"missing {f}")
        for line in f.read_text().splitlines():
            r = json.loads(line)
            ev = r["events"]
            if name == "round3":
                calls = [s.get("tool_calls") for s in r.get("steps") or []]
                agent = f"{r.get('agent')}/{r.get('model')}"
            else:
                calls = r.get("tool_calls")
                agent = f"claude-code/{r.get('model')}"
            out.append(Loop(
                raw=r, set=name, run_id=r["run_id"], task=r["task"], agent=agent,
                mode=r["mode"], kind=r["loop"], task_set=r.get("task_set") or "",
                iterations=r["iterations"], ended_by=r["ended_by"], events=ev,
                checks={e["data"]["iteration"]: e["data"] for e in ev
                        if e["type"] == "check.result"},
                states={e["data"]["iteration"]: e["data"]["hash"] for e in ev
                        if e["type"] == "workspace.state"},
                completes={e["data"]["iteration"]: e["data"] for e in ev
                           if e["type"] == "agent.complete"},
                tool_calls=calls,
            ))
    return out


# --- Codex sessions of the remedy experiment ---------------------------------

@dataclass
class CodexSession:
    run_id: str
    phase: str           # loop1 | loop2 | handover
    index: int           # session number within the phase
    steps: list[Step]


@dataclass
class CodexRun:
    run_id: str
    task: str
    arm: str
    broke_at: int | None          # iteration of Wiggum's (enforced) break in loop 1
    solved_before_break: bool
    sessions: list[CodexSession]

    def phase(self, phase: str) -> list[CodexSession]:
        return sorted((s for s in self.sessions if s.phase == phase), key=lambda s: s.index)


_SESSION = re.compile(r"session-(loop1|loop2|handover)-(\d+)\.out$")


def load_codex_runs(root: Path) -> list[CodexRun]:
    """The Codex runs of `results-remedy/` (empty when the directory is not
    there). The Claude and the local-model sessions of that directory were
    stored as one result object per session, without the tool calls, and
    cannot be used."""
    base = root / "results-remedy"
    out = []
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir()):
        meta = d / "meta.json"
        if not meta.is_file():
            continue
        m = json.loads(meta.read_text())
        if m.get("agent") != "codex":
            continue
        sessions = []
        for f in sorted(d.glob("session-*.out")):
            g = _SESSION.search(f.name)
            if not g:
                continue
            n = int(g.group(2))
            sessions.append(CodexSession(m["run_id"], g.group(1), n, codex_session_steps(f, n)))
        out.append(CodexRun(m["run_id"], m["task"], m["arm"], m.get("broke_at"),
                            bool(m.get("solved_before_break")), sessions))
    return out
