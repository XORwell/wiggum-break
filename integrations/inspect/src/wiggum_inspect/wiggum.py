"""The `wiggum` binary as this package uses it, and the two-sided measure.

Nothing here decides whether a loop is stuck. `wiggum step` runs the check,
hashes the tree, applies the frozen rules and writes the event log; this
module finds the binary, parses the line it prints and judges a stop the way
`wiggum replay` does (cli/src/replay.rs, `judge`).
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]

# Exit statuses of `wiggum step`: 0 go on, 3 Wiggum breaks the loop.
STEP_OK = (0, 3)
STEP_BREAK = 3


def wiggum_bin(explicit: str | None = None) -> str:
    """Path of the `wiggum` binary: the argument, WIGGUM_BIN, the builds of
    this checkout, then the PATH."""
    candidates = [
        explicit,
        os.environ.get("WIGGUM_BIN"),
        str(REPO_ROOT / "cli/target-loop/release/wiggum"),
        str(REPO_ROOT / "cli/target/release/wiggum"),
        shutil.which("wiggum"),
    ]
    for cand in candidates:
        if cand and os.access(cand, os.X_OK):
            return str(Path(cand).resolve())
    raise FileNotFoundError(
        "wiggum binary not found: build it (cd cli && cargo build --release) or set WIGGUM_BIN"
    )


def parse_step(returncode: int, stdout: str, stderr: str, what: str) -> dict[str, Any]:
    """The JSON line `wiggum step` prints. Any other exit status than 0 or 3
    is an error of the pipeline, not a verdict, and is raised."""
    lines = stdout.strip().splitlines()
    if returncode not in STEP_OK or not lines:
        raise RuntimeError(f"wiggum step {what} failed ({returncode}): {stdout}{stderr}")
    try:
        return json.loads(lines[-1])
    except ValueError as e:
        raise RuntimeError(f"wiggum step {what} printed no JSON: {stdout}{stderr}") from e


def parse_events(text: str) -> list[dict[str, Any]]:
    """A loop log (JSONL) as a list of events."""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def judge(iterations: int, passed_at: int | None, stop_at: int | None) -> tuple[str, int]:
    """What stopping a loop after iteration `stop_at` means, as `wiggum replay`
    judges it: (effect, iterations saved).

    - "saved": the check never passed, the iterations after the stop are saved;
    - "cut_off": the check passed later than the stop;
    - "none": no stop, or it comes too late to change anything.
    """
    if stop_at is None or stop_at >= iterations:
        return "none", 0
    if passed_at is not None:
        return ("cut_off", 0) if stop_at < passed_at else ("none", 0)
    return "saved", iterations - stop_at


def summarize(steps: list[dict[str, Any]]) -> dict[str, Any]:
    """The outcome of one loop from the verdicts `wiggum step` gave after each
    iteration: the fields `wiggum replay --json` reports per loop."""
    iterations = len(steps)
    passed_at = next((s["iteration"] for s in steps if s["passed"]), None)
    first = next((s for s in steps if s["break"]), None)
    stop_at = first["iteration"] if first else None
    effect, saved = judge(iterations, passed_at, stop_at)
    return {
        "iterations": iterations,
        "passed_at": passed_at,
        "stop_at": stop_at,
        "guard": first["guard"] if first else None,
        "effect": effect,
        "iterations_saved": saved,
    }
