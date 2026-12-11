"""Does a failing check say how many tests fail? A measurement.

The rules below read the recorded tail of a check output (the export keeps
its last 2,000 characters) and give the number of failing tests, or no count.
They are written to give no count sooner than a wrong one:

- Only the last line that is not empty is read as a summary (white space
  around it removed). A summary further up may belong to one of several test
  runs of the check, and its number is then not the state of the task.
- unittest: the last line is `FAILED (key=N, ...)` with keys from unittest's
  own list, and the line before it is `Ran N tests in Ts`. The count is
  failures + errors + unexpected successes; it has to be at least 1 and at
  most the number of tests run.
- pytest: the last line, without the `=` signs around it, is a list of
  `N word` items from pytest's own list followed by `in Ts`, and names
  `failed` or `error`. The count is failed + errors.
- Anything else gives no count. A last line of the form `label: N`, which is
  what the study's own check scripts print, is not read: nothing in it says
  that the number counts what is left to do.

No rule of the tool uses this module. It exists to answer how many recorded
checks expose a count before anything is built on one.
"""

from __future__ import annotations

import re

UNITTEST_RAN = re.compile(r"Ran (\d+) tests? in \d+(?:\.\d+)?s")
UNITTEST_FAILED = re.compile(r"FAILED \(([a-z ]+=\d+(?:, [a-z ]+=\d+)*)\)")
UNITTEST_KEYS = {"failures", "errors", "skipped", "expected failures", "unexpected successes"}
PYTEST = re.compile(r"=*\s*((?:\d+ [a-z]+)(?:, \d+ [a-z]+)*) in \d+(?:\.\d+)?s(?: \([^()]*\))?\s*=*")
PYTEST_WORDS = {"failed", "passed", "error", "errors", "skipped", "xfailed", "xpassed",
                "warning", "warnings", "deselected", "rerun"}
LABEL_NUMBER = re.compile(r"[A-Za-z][^:\n]*: \d+")

#: the formats a failing check output is sorted into, in the order of the report
FORMATS = (
    ("unittest", "unittest summary as the last line", True),
    ("pytest", "pytest summary as the last line", True),
    ("label_number", "last line `label: N`, printed by the task's own check script", False),
    ("terse", "one line without a digit", False),
    ("other", "something else", False),
    ("unrecorded", "the log did not record the output", False),
)


def _lines(tail) -> list[str]:
    if not isinstance(tail, str):
        return []
    return [x.strip() for x in tail.split("\n") if x.strip()]


def failing_count(tail) -> int | None:
    """The number of failing tests a check output states, or None."""
    lines = _lines(tail)
    if not lines:
        return None
    last = lines[-1]
    m = UNITTEST_FAILED.fullmatch(last)
    if m:
        ran = UNITTEST_RAN.fullmatch(lines[-2]) if len(lines) >= 2 else None
        parts = [p.rsplit("=", 1) for p in m.group(1).split(", ")]
        items = dict(parts)
        if ran is None or len(items) != len(parts) or not set(items) <= UNITTEST_KEYS:
            return None
        bad = sum(int(items.get(k, 0)) for k in ("failures", "errors", "unexpected successes"))
        return bad if 1 <= bad <= int(ran.group(1)) else None
    m = PYTEST.fullmatch(last)
    if m:
        items: dict[str, int] = {}
        for part in m.group(1).split(", "):
            n, word = part.split(" ")
            if word not in PYTEST_WORDS or word in items:
                return None
            items[word] = int(n)
        bad = items.get("failed", 0) + items.get("error", 0) + items.get("errors", 0)
        return bad if bad >= 1 else None
    return None


def output_format(tail) -> str:
    """One of the ids of FORMATS."""
    lines = _lines(tail)
    if not lines:
        return "unrecorded"
    if failing_count(tail) is not None:
        return "unittest" if UNITTEST_FAILED.fullmatch(lines[-1]) else "pytest"
    if LABEL_NUMBER.fullmatch(lines[-1]):
        return "label_number"
    if len(lines) == 1 and not re.search(r"\d", lines[0]):
        return "terse"
    return "other"
