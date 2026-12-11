"""The upstream code that runs is the code that is pinned and kept for reading."""

import hashlib
import importlib
import importlib.metadata as md
import json
from pathlib import Path

import pytest

UP = Path(__file__).resolve().parents[1] / "upstream"
PINS = json.loads((UP / "PINS.json").read_text())


def _files():
    for package, pin in PINS.items():
        for name, f in pin["files"].items():
            yield package, name, f


@pytest.mark.parametrize("package", sorted(PINS))
def test_installed_version_is_the_pinned_one(package):
    name, version = PINS[package]["pypi"].split("==")
    assert md.version(name) == version


@pytest.mark.parametrize("package,name,f", list(_files()))
def test_installed_file_equals_reference_copy_and_pin(package, name, f):
    installed = Path(importlib.import_module(f["installed_module"]).__file__).read_bytes()
    reference = (UP / package / name).read_bytes()
    assert hashlib.sha256(reference).hexdigest() == f["sha256"]
    assert installed == reference, "the installed package is not the pinned upstream source"


@pytest.mark.parametrize("package", sorted(PINS))
def test_licence_is_kept(package):
    text = (UP / package / "LICENSE").read_text()
    assert "MIT" in text.splitlines()[0]
    assert "Permission is hereby granted" in text


def test_default_thresholds_are_the_ones_the_report_names():
    from wiggum_baselines.detectors import openhands, pydantic_harness
    assert openhands.default_thresholds() == {
        "action_observation": 4, "action_error": 3, "monologue": 3, "alternating_pattern": 6}
    assert pydantic_harness.default_thresholds() == {
        "window": 10, "repeated_call_threshold": 5, "repeated_result_threshold": 3,
        "alternating_calls_threshold": 3, "repeated_text_threshold": 3,
        "repeated_parallel_call_threshold": 5}
