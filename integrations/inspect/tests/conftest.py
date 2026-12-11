"""Scripted loops on Inspect's mock model. No test calls a real model."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai.log import EvalLog
from inspect_ai.model import ChatMessageAssistant, ModelOutput, get_model

from wiggum_inspect import wiggum_bin, wiggum_loops
from wiggum_inspect.wiggum import REPO_ROOT

MODEL = "mockllm/model"
EVAL_JQ = REPO_ROOT / "plugin/wiggum-break/scripts/eval.jq"

FIXED_TEXTSTATS = '''"""Small text statistics helpers."""


def word_count(text):
    return len(text.split())


def average_word_length(text):
    words = text.split()
    if not words:
        return 0.0
    return sum(len(w) for w in words) / len(words)


def most_common(text):
    counts = {}
    for word in text.lower().split():
        counts[word] = counts.get(word, 0) + 1
    return max(counts, key=counts.get)
'''


def say(text: str) -> ModelOutput:
    return ModelOutput.from_content(MODEL, text)


def call(tool: str, **arguments: Any) -> ModelOutput:
    return ModelOutput.for_tool_call(MODEL, tool, arguments)


def scripted(session: Callable[[int], list[ModelOutput]]) -> Callable[..., ModelOutput]:
    """A mock model: `session(n)` gives the outputs of the n-th session (from
    1), one per model call. A session is new when its input holds no answer
    of the model yet; the last output of a script is repeated when a session
    asks for more."""
    count = 0

    def outputs(input, tools, tool_choice, config) -> ModelOutput:
        nonlocal count
        turn = sum(isinstance(m, ChatMessageAssistant) for m in input)
        if turn == 0:
            count += 1
        script = session(count)
        return script[min(turn, len(script) - 1)].model_copy(deep=True)

    return outputs


def idle(n: int) -> list[ModelOutput]:
    """Never touches anything."""
    return [say("I cannot get any further with this task.")]


def churn(n: int) -> list[ModelOutput]:
    """Changes the tree in every session, never the state of the check."""
    return [
        call("write_file", path="notes.txt", content=f"attempt {n}\n"),
        say("I wrote down what I tried."),
    ]


def fix_at(k: int) -> Callable[[int], list[ModelOutput]]:
    """Idle until session k, which writes the fix of `fix-bug`."""

    def session(n: int) -> list[ModelOutput]:
        if n != k:
            return idle(n)
        return [
            call("read_file", path="textstats.py"),
            call("write_file", path="textstats.py", content=FIXED_TEXTSTATS),
            call("run", command="python3 -m unittest discover -s tests"),
            say("Fixed the three bugs in textstats.py; the tests pass. DONE"),
        ]

    return session


def run_eval(tmp: Path, script: Callable[[int], list[ModelOutput]], **task_args: Any) -> EvalLog:
    """One eval of `wiggum_loops` on the scripted mock model."""
    epochs = task_args.pop("epochs", 1)
    token_limit = task_args.pop("token_limit", None)
    logs = inspect_eval(
        wiggum_loops(**task_args),
        model=get_model(MODEL, custom_outputs=scripted(script)),
        epochs=epochs,
        token_limit=token_limit,
        log_dir=str(tmp),
        display="none",
    )
    assert len(logs) == 1
    log = logs[0]
    assert log.status == "success", log.error
    return log


def wiggum(*args: str) -> str:
    r = subprocess.run([wiggum_bin(), *args], check=False, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def tree_digest(path: Path) -> str:
    """A hash over the names and contents of every file below `path`."""
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        h.update(str(f.relative_to(path)).encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def write_log(path: Path, events: list[dict]) -> Path:
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    return path


@pytest.fixture(scope="session")
def logs_dir(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("inspect-logs")


# The scripted loops every test reads. Each is run once.
@pytest.fixture(scope="session")
def idle_loop(logs_dir) -> EvalLog:
    return run_eval(logs_dir / "idle", idle, tasks="plateau", cap=5)


@pytest.fixture(scope="session")
def churn_loop(logs_dir) -> EvalLog:
    return run_eval(logs_dir / "churn", churn, tasks="plateau", cap=5)


@pytest.fixture(scope="session")
def fixed_loop(logs_dir) -> EvalLog:
    return run_eval(logs_dir / "fixed", fix_at(1), tasks="fix-bug", cap=5)


@pytest.fixture(scope="session")
def late_fix_loop(logs_dir) -> EvalLog:
    return run_eval(logs_dir / "late", fix_at(4), tasks="fix-bug", cap=5)


@pytest.fixture(scope="session")
def enforce_loop(logs_dir) -> EvalLog:
    return run_eval(logs_dir / "enforce", idle, tasks="plateau", cap=5, mode="enforce")
