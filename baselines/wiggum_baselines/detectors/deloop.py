"""DeLoop's definition of a looping action, as a stopping rule. A PORT.

Source: T. Chen et al., "DeLoop: Repeated Actions as Self-Supervision for
Long-Horizon Agents", arXiv 2610.19376, Section 3.1 and Appendix "Loop
detector": with kappa a canonicalisation of the tool call (whitespace and
argument order), the signature of step t is x_t = (kappa(a_t), o_t); step t
is a looping action when x_t = x_i for some i < t, with a byte-identical
observation. A repeated call with a new observation is not a looping action.

No code was found with the paper (no repository is linked in the arXiv
abstract or in the HTML full text), so this is written from the definition.
What is ours, not the paper's: the paper uses the definition to label runs
and to mine training pairs, not to stop an agent. Stopping at the first
looping action (`repeats=1`) is the direct reading as a stop rule; `repeats`
asks for more looping actions before the stop.
"""

from __future__ import annotations

import re

from ..trace import Trace
from .base import Fire


def canonical(action: str) -> str:
    """Whitespace does not count. Our actions are strings (a command line, a
    tree hash), so there is no argument order to normalise."""
    return re.sub(r"\s+", " ", action).strip()


class DeLoopRepeat:
    origin = "port"

    def __init__(self, repeats: int = 1):
        if repeats < 1:
            raise ValueError("repeats must be at least 1")
        self.repeats = repeats
        self.id = "deloop" if repeats == 1 else f"deloop{repeats}"
        self.label = ("DeLoop looping action (first repeat)" if repeats == 1
                      else f"DeLoop looping action ({repeats} repeats)")

    def first_fire(self, trace: Trace) -> Fire | None:
        seen: set[tuple[str, str, str]] = set()
        looping = 0
        for i, s in enumerate(trace.steps):
            if s.kind == "prompt":
                # a new run of the agent is a new episode
                seen.clear()
                looping = 0
                continue
            if s.kind != "call":
                continue
            sig = (s.tool, canonical(s.action), s.observation)
            if sig in seen:
                looping += 1
                if looping >= self.repeats:
                    return Fire(step=i, iteration=s.iteration, pattern="looping_action")
            seen.add(sig)
        return None
