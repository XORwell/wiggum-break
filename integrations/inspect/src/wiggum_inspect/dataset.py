"""The study's task directories as Inspect samples.

A task is a directory with `repo/` (what the agent sees, with `PROMPT.md`),
`check.sh` (the loop's check, run from inside the working copy) and
`task.json` (`category`, `shape`). The directories are read in place: a
sample points at `repo/` and Inspect copies it into the sample's sandbox;
`check.sh` is called by its path in this checkout. Nothing is copied into
this package and nothing in the task directories is written.
"""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from inspect_ai.dataset import MemoryDataset, Sample

from .wiggum import REPO_ROOT

# Name of a task set -> its directory in the repository.
TASK_SETS = {
    "pilot": "tasks",
    "confirm": "tasks-confirm",
    "outside": "tasks-outside",
    "remedy": "tasks-remedy",
}

# What every iteration is asked, as run.py and run_plain.py ask it.
RALPH_PROMPT = "Read PROMPT.md and follow it."


def task_dirs(task_set: str, root: Path = REPO_ROOT) -> list[Path]:
    """The task directories of one set, sorted by name."""
    if task_set not in TASK_SETS:
        raise ValueError(f"unknown task set {task_set!r}: one of {', '.join(TASK_SETS)}, all")
    base = root / TASK_SETS[task_set]
    return sorted(
        d
        for d in base.iterdir()
        if (d / "repo").is_dir() and (d / "check.sh").is_file() and (d / "task.json").is_file()
    )


def sample_for(task_dir: Path, task_set: str) -> Sample:
    task_dir = task_dir.resolve()
    info = json.loads((task_dir / "task.json").read_text())
    return Sample(
        id=f"{task_set}/{task_dir.name}",
        input=RALPH_PROMPT,
        # A directory: Inspect copies its files into the sandbox, recursively.
        files={".": str(task_dir / "repo")},
        metadata={
            "task": task_dir.name,
            "task_set": task_set,
            "category": info.get("category"),
            "shape": info.get("shape"),
            "task_dir": str(task_dir),
            # Absolute: the check runs inside the working copy.
            "check": f"bash {shlex.quote(str(task_dir / 'check.sh'))}",
        },
    )


def load_tasks(
    task_set: str = "pilot",
    tasks: str | list[str] | None = None,
    root: Path = REPO_ROOT,
) -> MemoryDataset:
    """The samples of a task set (`pilot`, `confirm`, `outside`, `remedy` or
    `all`), optionally only the named tasks (a list or a comma-separated
    string; a name may be `set/task` to tell equal names apart)."""
    sets = list(TASK_SETS) if task_set == "all" else [task_set]
    samples = [sample_for(d, s) for s in sets for d in task_dirs(s, root)]
    if tasks:
        wanted = [t.strip() for t in tasks.split(",")] if isinstance(tasks, str) else list(tasks)
        chosen = [s for s in samples if s.id in wanted or s.metadata["task"] in wanted]
        found = {s.id for s in chosen} | {s.metadata["task"] for s in chosen}
        missing = [t for t in wanted if t not in found]
        if missing:
            raise ValueError(f"unknown task(s) in set {task_set!r}: {', '.join(missing)}")
        samples = chosen
    if not samples:
        raise ValueError(f"no tasks found for set {task_set!r} below {root}")
    return MemoryDataset(samples, name=f"wiggum-break-{task_set}")
