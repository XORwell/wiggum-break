"""The Inspect task: the study's task directories, a Ralph loop, Wiggum in
shadow mode, the two-sided measure.

    inspect eval wiggum_inspect/wiggum_loops --model mockllm/model
    inspect eval wiggum_inspect/wiggum_loops -T task_set=confirm -T cap=8 --model <provider/model>
"""

from __future__ import annotations

from inspect_ai import Task, task

from .dataset import load_tasks
from .loop import ralph_loop
from .scorers import check_passed, two_sided


@task
def wiggum_loops(
    task_set: str = "pilot",
    tasks: str | list[str] | None = None,
    cap: int = 8,
    mode: str = "shadow",
    max_turns: int = 30,
    nudge: bool = True,
    wiggum: str | None = None,
) -> Task:
    """Stuck-loop evaluation on the Wiggum Break study tasks.

    Args:
        task_set: `pilot` (tasks/), `confirm` (tasks-confirm/), `outside`
            (tasks-outside/), `remedy` (tasks-remedy/, without its operator:
            stuck tasks only) or `all`.
        tasks: Only these tasks of the set (comma-separated or a list).
        cap: The most iterations of a loop (the study: 8; 12 on `outside`).
        mode: `shadow` (default): Wiggum only records what it would do.
            `enforce`: a break ends the loop.
        max_turns: The most model calls of one session.
        nudge: See `ralph_loop`.
        wiggum: Path of the `wiggum` binary.
    """
    return Task(
        dataset=load_tasks(task_set, tasks),
        solver=ralph_loop(cap=cap, mode=mode, max_turns=max_turns, nudge=nudge, wiggum=wiggum),
        scorer=[check_passed(), two_sided()],
        # The checks call check.sh by its path in this checkout, and `wiggum`
        # is a binary of the host, so the working copy is a directory of the
        # host. See README.md, "Limits".
        sandbox="local",
        metadata={"task_set": task_set, "cap": cap, "mode": mode, "max_turns": max_turns},
    )
