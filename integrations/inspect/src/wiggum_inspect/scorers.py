"""Scorers for the two sides of a stop rule.

`check_passed` is the task's own measure: the check, run once more at the
end. `two_sided` is the study's: where Wiggum would have stopped the loop,
what that would have saved on a loop whose check never passed, and whether it
would have cut off a loop that went on to pass. The sums over all loops are
the fields `wiggum replay --json` prints under `rules`.
"""

from __future__ import annotations

from typing import Any

from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Metric,
    SampleScore,
    Score,
    Scorer,
    Target,
    Value,
    accuracy,
    metric,
    scorer,
    stderr,
)
from inspect_ai.solver import TaskState
from inspect_ai.util import sandbox

from .loop import RUN, STEP_TIMEOUT, _base_env


@scorer(metrics=[accuracy(), stderr()])
def check_passed() -> Scorer:
    """The task's check, run in the working copy after the loop has ended."""

    async def score(state: TaskState, target: Target) -> Score:
        r = await sandbox().exec(
            ["bash", "-c", state.metadata["check"]], env=_base_env(), timeout=STEP_TIMEOUT
        )
        out = (r.stdout + r.stderr).strip()
        return Score(
            value=CORRECT if r.returncode == 0 else INCORRECT,
            explanation=out[-1500:],
            metadata={"code": r.returncode},
        )

    return score


def _values(scores: list[SampleScore]) -> list[dict[str, Any]]:
    return [s.score.value for s in scores if isinstance(s.score.value, dict)]


# One loop is one observation: every epoch of a sample counts, as every run
# of a task counts in the study.
@metric(scores="unreduced")
def two_sided_totals() -> Metric:
    """The sums of the two-sided measure over all loops, named as in
    `wiggum replay --json` (`rules`): loops whose check never passed, how
    many of them the rules stop early, their iterations and how many of those
    the stop saves; loops whose check passed and how many the rules cut off."""

    def compute(scores: list[SampleScore]) -> Value:
        vs = _values(scores)
        never = [v for v in vs if not v["passed"]]
        return {
            "loops": len(vs),
            "never_passed": len(never),
            "stopped": sum(v["stopped_early"] for v in never),
            "iterations": sum(v["iterations"] for v in never),
            "iterations_saved": sum(v["iterations_saved"] for v in never),
            "passed": len(vs) - len(never),
            "cut_off": sum(v["cut_off"] for v in vs),
        }

    return compute


@scorer(metrics=[two_sided_totals()])
def two_sided() -> Scorer:
    """What Wiggum's rules did, or in shadow mode would have done, to this
    loop. The value holds numbers only; the iteration of the break, the rule
    and the iteration of the first passing check are in the metadata.

    In enforce mode the loop ends at the break, so neither side can be read
    from the run: no iteration after the stop exists to be saved or to pass.
    `stopped_by_wiggum` then says that the loop was ended.
    """

    async def score(state: TaskState, target: Target) -> Score:
        run = state.store.get(RUN)
        if run is None:
            raise RuntimeError("no Wiggum record in the sample store: did ralph_loop run?")
        effect = run["effect"]
        value = {
            "iterations": run["iterations"],
            "passed": int(run["passed_at"] is not None),
            "would_break": int(run["stop_at"] is not None),
            "stopped_early": int(effect == "saved"),
            "iterations_saved": run["iterations_saved"],
            "cut_off": int(effect == "cut_off"),
            "stopped_by_wiggum": int(run["ended_by"] == "wiggum"),
        }
        at = run["stop_at"]
        explanation = (
            f"{run['guard']} after iteration {at} of {run['iterations']}: {effect}"
            if at is not None
            else f"no break in {run['iterations']} iterations"
        )
        return Score(
            value=value,
            explanation=explanation,
            metadata={
                k: run[k]
                for k in ("run_id", "mode", "cap", "ended_by", "stop_at", "guard", "passed_at",
                          "effect", "initial_check_passed")
            },
        )  # fmt: skip

    return score
