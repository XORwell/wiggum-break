"""OpenHands SDK `StuckDetector`: the published code, run on our traces.

The class is imported from the installed `openhands-sdk` (pinned, see
upstream/PINS.json). It reads its events through `state.active_branch(limit)`;
the state object here is the stand-in the upstream tests use for the same
purpose (`_SpyState` in tests/cross/test_stuck_detector.py). The events are
the SDK's own event classes. Nothing of the detector is re-implemented:
`is_stuck()` gives the verdict, and the scenario is read from the warning the
upstream code logs (the monologue scenario logs none).

How a step becomes events:

call    an ActionEvent (empty thought; the action and the tool name) and an
        ObservationEvent with the result. An empty thought makes two actions
        equal whenever their content is: upstream compares the thought too,
        so this errs towards the detector firing.
text    a MessageEvent of the agent
prompt  a MessageEvent of the user. The detector looks only at events after
        the last user message, so this starts its window anew.

A command that exits non-zero is an observation, not an AgentErrorEvent:
upstream uses that event for calls the agent could not run (unknown tool,
arguments that fail validation), so scenario 2 does not occur in our data.
Scenario 5 (context window errors) returns False in the pinned source.
"""

from __future__ import annotations

import logging

from openhands.sdk.conversation.stuck_detector import StuckDetector
from openhands.sdk.conversation.types import StuckDetectionThresholds
from openhands.sdk.event import ActionEvent, MessageEvent, ObservationEvent
from openhands.sdk.llm import Message, MessageToolCall, TextContent
from openhands.sdk.tool import Action, Observation

from ..trace import Step, Trace
from .base import Fire

_UPSTREAM_LOGGER = "openhands.sdk.conversation.stuck_detector"
_SCENARIOS = {
    "Action, Observation loop detected": "action_observation",
    "Action, Error loop detected": "action_error",
    "Alternating Action, Observation loop detected": "alternating_pattern",
}


class ReplayAction(Action):
    """A recorded action, as the string the mapping gives it."""

    content: str


class ReplayObservation(Observation):
    """A recorded result (its text is the observation's content)."""


class _State:
    """What StuckDetector needs of a ConversationState: the tail of the
    event log."""

    def __init__(self) -> None:
        self.events: list = []

    def active_branch(self, limit: int | None = None) -> list:
        return list(self.events[-limit:] if limit is not None else self.events)


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def default_thresholds() -> dict[str, int]:
    """The thresholds the pinned upstream source ships with."""
    return StuckDetectionThresholds().model_dump()


class OpenHandsStuck:
    origin = "upstream"

    def __init__(self, thresholds: dict[str, int] | None = None):
        self.thresholds = StuckDetectionThresholds(**(thresholds or {}))
        t = self.thresholds
        self.id = "openhands"
        self.label = (f"OpenHands StuckDetector ({t.action_observation}/{t.action_error}/"
                      f"{t.monologue}/{t.alternating_pattern})")

    def _events(self, n: int, s: Step) -> list:
        if s.kind == "prompt":
            return [MessageEvent(source="user", llm_message=Message(
                role="user", content=[TextContent(text="(the loop's prompt)")]))]
        if s.kind == "text":
            return [MessageEvent(source="agent", llm_message=Message(
                role="assistant", content=[TextContent(text=s.text)]))]
        call_id = f"call_{n}"
        action = ActionEvent(
            source="agent", thought=[], action=ReplayAction(content=s.action),
            tool_name=s.tool, tool_call_id=call_id,
            tool_call=MessageToolCall(id=call_id, name=s.tool, arguments="{}",
                                      origin="completion"),
            llm_response_id=f"response_{n}",
        )
        observation = ObservationEvent(
            source="environment", observation=ReplayObservation.from_text(text=s.observation),
            action_id=action.id, tool_name=s.tool, tool_call_id=call_id,
        )
        return [action, observation]

    def first_fire(self, trace: Trace) -> Fire | None:
        state = _State()
        detector = StuckDetector(state, self.thresholds)  # type: ignore[arg-type]
        log = logging.getLogger(_UPSTREAM_LOGGER)
        capture = _Capture()
        propagate, level = log.propagate, log.level
        log.addHandler(capture)
        log.propagate = False  # keep upstream's console output out of ours
        log.setLevel(logging.WARNING)
        try:
            for i, s in enumerate(trace.steps):
                state.events.extend(self._events(i, s))
                if s.kind == "prompt":
                    continue  # upstream checks after a step of the agent
                capture.messages.clear()
                if detector.is_stuck():
                    seen = [m for m in capture.messages if m in _SCENARIOS]
                    pattern = _SCENARIOS[seen[-1]] if seen else "monologue"
                    return Fire(step=i, iteration=s.iteration, pattern=pattern)
        finally:
            log.removeHandler(capture)
            log.propagate, log.level = propagate, level
        return None
