"""The rows of the comparison: a detector, and the mapping it is fed through."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .detectors import Cap, DeLoopRepeat, Detector, OpenHandsStuck, PydanticDetectLoops, WiggumRules
from .trace import Trace, external_steps, transcript_steps


@dataclass
class Config:
    id: str
    detector: Detector
    mapping: str                      # events | ext | txt | txt+prompt
    build: Callable                   # Loop -> Trace
    group: str                        # own | ext | txt

    @property
    def label(self) -> str:
        return self.detector.label


def _events(loop) -> Trace:
    return Trace(loop.run_id, external_steps(loop), loop.events)


def _ext(loop) -> Trace:
    return Trace(loop.run_id, external_steps(loop))


def _txt(prompt_between: bool):
    return lambda loop: Trace(loop.run_id, transcript_steps(loop, prompt_between))


MAPPING_TEXT = {
    "events": "the loop's own event log",
    "ext": "one call per iteration: action = tree hash, observation = check result",
    "txt": "one text response per iteration: the agent's last message",
    "txt+prompt": "as txt, with the re-sent prompt as a user message before each iteration",
}


def iteration_configs() -> list[Config]:
    return [
        Config("wiggum", WiggumRules(), "events", _events, "own"),
        Config("wiggum-np", WiggumRules(same=None), "events", _events, "own"),
        Config("cap3", Cap(3), "events", _events, "own"),
        Config("cap5", Cap(5), "events", _events, "own"),
        Config("cap8", Cap(8), "events", _events, "own"),
        Config("openhands-ext", OpenHandsStuck(), "ext", _ext, "ext"),
        Config("pydantic-ext", PydanticDetectLoops(), "ext", _ext, "ext"),
        Config("deloop-ext", DeLoopRepeat(), "ext", _ext, "ext"),
        Config("openhands-txt-prompt", OpenHandsStuck(), "txt+prompt", _txt(True), "txt"),
        Config("pydantic-txt-prompt", PydanticDetectLoops(), "txt+prompt", _txt(True), "txt"),
        Config("openhands-txt", OpenHandsStuck(), "txt", _txt(False), "txt"),
        Config("pydantic-txt", PydanticDetectLoops(), "txt", _txt(False), "txt"),
    ]


def stream_detectors() -> list[Detector]:
    return [OpenHandsStuck(), PydanticDetectLoops(), DeLoopRepeat()]
