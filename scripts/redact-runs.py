#!/usr/bin/env python3
"""Apply the redaction rules of corpus/redact.py to data/runs/*.jsonl in place.

The export of the study (export_runs.py) let two kinds of text through that
corpus/scan.py found later: a folder under the home directory named by an
agent, and the connectors loaded in the session of the person who ran the
loops. corpus/redact.py replaces them when the corpus is built; this script
does the same at the source, so that data/runs/ can be published as it is.

Only strings are changed, and only where a rule matches. A file is rewritten
only if every line of it survives a parse and re-dump unchanged before the
redaction, so that nothing but the redacted text differs afterwards. No number
of the paper reads the changed text (`./paper_numbers.py` checks that).

Usage: scripts/redact-runs.py [--check]    --check: report, write nothing
Exit status 1 with --check when something would be replaced.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "corpus"))
from redact import redact  # noqa: E402

DUMPS = (
    dict(ensure_ascii=False),
    dict(ensure_ascii=True),
    dict(ensure_ascii=False, separators=(",", ":")),
    dict(ensure_ascii=True, separators=(",", ":")),
)


def main():
    check = "--check" in sys.argv[1:]
    total = {}
    for path in sorted((ROOT / "data" / "runs").glob("*.jsonl")):
        lines = path.read_text(encoding="utf-8").splitlines()
        records = [json.loads(line) for line in lines]
        style = next((s for s in DUMPS
                      if all(json.dumps(r, **s) == line for r, line in zip(records, lines))), None)
        if style is None:
            sys.exit(f"{path.name}: no known JSON style reproduces the file byte for byte; not touched")
        counts = {}
        out = [json.dumps(redact(r, counts), **style) for r in records]
        changed = sum(a != b for a, b in zip(out, lines))
        print(f"{path.name}: {len(records)} records, {changed} changed, {counts or 'nothing replaced'}")
        for rule, n in counts.items():
            total[rule] = total.get(rule, 0) + n
        if counts and not check:
            path.write_text("\n".join(out) + "\n", encoding="utf-8")
    if check and total:
        sys.exit(1)


if __name__ == "__main__":
    main()
