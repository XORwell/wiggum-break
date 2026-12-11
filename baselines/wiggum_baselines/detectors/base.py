"""The adapter interface: a detector is shown a trace step by step and says
after which step it would have acted for the first time."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..trace import Trace


@dataclass(frozen=True)
class Fire:
    """The first time a detector acts on a trace."""

    step: int          # index into trace.steps of the step after which it fires
    iteration: int     # the iteration that step belongs to
    pattern: str       # the detector's own name for what it saw


class Detector(Protocol):
    id: str
    label: str
    #: "upstream" (the published code runs), "port" (re-implemented from a
    #: published definition) or "own" (Wiggum's rules, fixed caps)
    origin: str

    def first_fire(self, trace: Trace) -> Fire | None:
        """The first step after which the detector fires, or None. Adapters
        feed the steps in order and look at nothing after the step they are
        at, as a detector does while a loop runs."""
        ...
