"""Detector adapters. See base.py for the interface."""

from .base import Detector, Fire
from .deloop import DeLoopRepeat
from .openhands import OpenHandsStuck
from .pydantic_harness import PydanticDetectLoops
from .wiggum import Cap, WiggumRules, is_terse

__all__ = ["Cap", "DeLoopRepeat", "Detector", "Fire", "OpenHandsStuck",
           "PydanticDetectLoops", "WiggumRules", "is_terse"]
