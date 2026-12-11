"""Wiggum's two frozen rules (guards/wiggum.yaml), written a third time, and
two options of the binary: `terse_check: skip` and the optional pattern
`first_repeat`.

This port exists so that the harness can be validated: `validate.py` compares
its stop on every recorded loop with `wiggum replay --json`. The definitions
of the frozen rules follow plugin/wiggum-break/scripts/eval.jq, that of
`terse_check` follows cli/src/terse.rs, and `first_repeat` is written from
its definition in words in PREREG-candidates.md.
"""

from __future__ import annotations

from ..trace import Trace
from .base import Fire

NO_PROGRESS = "wiggum:no_progress"
SAME_FAILURE = "wiggum:same_failure"
FIRST_REPEAT = "wiggum:first_repeat"


def _norm_hash(d: dict):
    return d.get("output_hash_norm", d.get("output_hash"))


def is_terse(output) -> bool:
    """One line without a digit, white space around it ignored. An empty
    output, or one the log did not record, is not terse."""
    if not isinstance(output, str):
        return False
    t = output.strip(" \t\n\r\x0b\x0c")
    return bool(t) and "\n" not in t and not any(c in "0123456789" for c in t)


class WiggumRules:
    origin = "own"

    def __init__(self, idle: int | None = 2, same: int | None = 3,
                 first_repeat: int | None = None, baseline_is_a_state: bool = False,
                 terse_skip: bool = False):
        """`idle=None` leaves `wiggum:no_progress` out and `same=None` leaves
        `wiggum:same_failure` out; neither is a configuration the tool ships
        as a default, they are references.

        `first_repeat=N` adds the optional pattern `first_repeat` with `turns`
        N. `baseline_is_a_state` counts the state before the first iteration
        as a state that can be repeated; the rule as defined does not, and
        the variant is here to show what that choice costs.

        `terse_skip` is the setting `terse_check: skip`."""
        self.idle, self.same = idle, same
        self.first_repeat, self.baseline = first_repeat, baseline_is_a_state
        self.terse_skip = terse_skip
        if (idle, same, first_repeat, terse_skip) == (2, None, None, False):
            self.id, self.label = "wiggum-np", "Wiggum rule no_progress alone (idle 2)"
        else:
            parts = []
            if idle is not None:
                parts.append(f"idle {idle}")
            if same is not None:
                parts.append(f"same {same}")
            if first_repeat is not None:
                parts.append(f"first_repeat {first_repeat}"
                             + (", baseline counted" if baseline_is_a_state else ""))
            if terse_skip:
                parts.append("terse_check skip")
            frozen = (idle, same, first_repeat, terse_skip) == (2, 3, None, False)
            self.id = "wiggum" if frozen else "wiggum-" + "-".join(
                p.replace(" ", "").replace(",", "") for p in parts)
            self.label = ("Wiggum Break, frozen rules" if frozen else "Wiggum rules") \
                + f" ({', '.join(parts)})"

    def first_fire(self, trace: Trace) -> Fire | None:
        states: list = []            # hashes of workspace.state events, in log order
        tree_of: dict = {}           # iteration -> tree hash, the last one recorded
        checks: list = []            # data of check.result events, in log order
        initial: list = []           # data of check.initial events
        n = 0
        for e in trace.events:
            t = e.get("type")
            if t == "workspace.state":
                states.append(e["data"].get("hash"))
                if e["data"].get("iteration") is not None:
                    tree_of[e["data"]["iteration"]] = e["data"].get("hash")
            elif t == "check.initial":
                initial.append(e["data"])
            elif t == "check.result":
                checks.append(e["data"])
                n += 1
                guard = self._verdict(states, tree_of, initial, checks)
                if guard:
                    it = e["data"].get("iteration", n)
                    return Fire(step=n - 1, iteration=it, pattern=guard)
        return None

    def _fired(self, states: list, tree_of: dict, initial: list, checks: list,
               same: int | None) -> list[str]:
        ws = 0
        for i in range(len(states) - 1, 0, -1):
            if states[i - 1] is not None and states[i - 1] == states[i]:
                ws += 1
            else:
                break
        so = 0
        last = checks[-1]
        if not last.get("passed") and _norm_hash(last) is not None:
            for c in reversed(checks):
                if not c.get("passed") and _norm_hash(c) == _norm_hash(last):
                    so += 1
                else:
                    break
        fired = []
        if self.idle is not None and ws >= self.idle and so >= self.idle:
            fired.append(NO_PROGRESS)
        if same is not None and so >= same:
            fired.append(SAME_FAILURE)
        if (self.first_repeat is not None and not last.get("passed")
                and first_repeat_streak(tree_of, initial if self.baseline else [], checks)
                >= self.first_repeat):
            fired.append(FIRST_REPEAT)
        return fired

    def _verdict(self, states: list, tree_of: dict, initial: list, checks: list) -> str | None:
        fired = self._fired(states, tree_of, initial, checks, self.same)
        if (self.terse_skip and SAME_FAILURE in fired
                and is_terse(checks[-1].get("output_tail"))):
            # as cli/src/terse.rs: the log is evaluated once more without the rule
            fired = self._fired(states, tree_of, initial, checks, None)
        return fired[0] if fired else None


def iteration_state(tree_of: dict, check: dict):
    """The state of an iteration: the hash of the working tree after it and
    the hash of the output of its failing check. None when the check passed,
    or the iteration has no number, no tree hash or no output hash."""
    it = check.get("iteration")
    if check.get("passed") or it is None:
        return None
    tree, out = tree_of.get(it), _norm_hash(check)
    if tree is None or out is None:
        return None
    return tree, out


def first_repeat_streak(tree_of: dict, initial: list, checks: list) -> int:
    """Iterations in a row at the end whose state is the state of an earlier
    iteration. `initial` (the baseline checks) is empty for the rule as
    defined: the baseline is not a state."""
    seq = [iteration_state(tree_of, c) for c in [*initial, *checks]]
    n = 0
    for k in range(len(seq) - 1, len(initial) - 1, -1):
        if seq[k] is not None and seq[k] in seq[:k]:
            n += 1
        else:
            break
    return n


class Cap:
    """A fixed cap of k iterations: stops every loop that reaches it."""

    origin = "own"

    def __init__(self, k: int):
        self.k = k
        self.id = f"cap{k}"
        self.label = f"fixed cap of {k} iterations"

    def first_fire(self, trace: Trace) -> Fire | None:
        its = sorted({s.iteration for s in trace.steps if s.kind != "prompt"})
        if len(its) >= self.k:
            it = its[self.k - 1]
            last = max(i for i, s in enumerate(trace.steps) if s.iteration == it)
            return Fire(step=last, iteration=it, pattern=f"cap:{self.k}")
        return None
