"""Write the loop logs of an Inspect eval log as files `wiggum replay` reads.

    wiggum-inspect-export LOG.eval [LOG.eval ...] --out DIR
    wiggum replay DIR

One file `<run id>.jsonl` per sample and epoch, holding the events the loop
wrote (the plugin's format), and `runs.export` with one line per loop in the
layout of the study export (data/runs/*.jsonl): the run's facts, the
per-iteration token counts and the events. `wiggum replay DIR/runs.export`
reads that file too.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from inspect_ai.log import EvalLog, read_eval_log

from .loop import EVENTS, RUN, STEPS


def loops_of(log: EvalLog) -> list[dict[str, Any]]:
    """One record per sample and epoch that holds a loop."""
    out = []
    for sample in log.samples or []:
        run = sample.store.get(RUN)
        if run is None:
            continue
        steps = sample.store.get(STEPS) or []
        check = (sample.scores or {}).get("check_passed")
        out.append(
            {
                "set": "inspect",
                **run,
                "wiggum_break_at": run["stop_at"],
                "final_check_passed": None if check is None else check.value == "C",
                "input_tokens": [s["input_tokens"] for s in steps],
                "output_tokens": [s["output_tokens"] for s in steps],
                "tool_calls": [s["tool_calls"] for s in steps],
                "inspect_log": log.location,
                "inspect_version": log.eval.packages.get("inspect_ai"),
                "steps": steps,
                "events": sample.store.get(EVENTS) or [],
            }
        )
    return out


def export(logs: list[str], out: Path) -> list[dict[str, Any]]:
    """Write the loops of `logs` into `out`; returns the records."""
    out.mkdir(parents=True, exist_ok=True)
    records = [r for path in logs for r in loops_of(read_eval_log(path))]
    seen: set[str] = set()
    for r in records:
        if r["run_id"] in seen:
            raise ValueError(f"run id {r['run_id']} occurs twice: export the logs separately")
        seen.add(r["run_id"])
        with open(out / f"{r['run_id']}.jsonl", "w") as f:
            f.writelines(json.dumps(e, separators=(",", ":")) + "\n" for e in r["events"])
    # Not *.jsonl: `wiggum replay DIR` reads every .jsonl of a directory as a loop.
    with open(out / "runs.export", "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    return records


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("logs", nargs="+", help="Inspect eval logs (.eval or .json)")
    ap.add_argument("--out", required=True, help="directory for the loop logs")
    a = ap.parse_args()
    records = export(a.logs, Path(a.out))
    print(f"{len(records)} loops written to {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
