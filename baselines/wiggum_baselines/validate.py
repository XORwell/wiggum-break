"""The harness against the existing implementation.

`wiggum replay --json` is run on every file of the export and its stop is
compared, loop by loop, with the Python port of the two rules that the
harness uses (detectors/wiggum.py): the iteration of the stop, the rule, the
iteration of the first pass, the number of iterations, and what the stop
means. Then the sums of `wiggum replay` on the evaluation sample are
compared with the sums the harness computes with the replay's own classes
(never passed / passed).
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from .data import EXPORT_SETS, Loop
from .detectors import Cap, WiggumRules
from .measure import judge
from .trace import Trace, external_steps

WIGGUM = Path("cli/target-loop/release/wiggum")


def _replay(binary: Path, file: Path) -> dict:
    p = subprocess.run([str(binary), "replay", "--json", str(file)],
                       capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise SystemExit(f"{binary} replay {file}: exit {p.returncode}\n{p.stderr}")
    return json.loads(p.stdout)


def _replay_style_totals(loops: list[Loop], stop_of) -> dict:
    """Sums with the classes of `wiggum replay`: never passed / passed."""
    t = {"never_passed": 0, "stopped": 0, "iterations": 0, "iterations_saved": 0,
         "passed": 0, "cut_off": 0}
    for lp in loops:
        if lp.solved_at is not None:
            t["passed"] += 1
        else:
            t["never_passed"] += 1
            t["iterations"] += lp.iterations
        effect, n = judge(lp.iterations, lp.solved_at, stop_of(lp))
        if effect == "saved":
            t["stopped"] += 1
            t["iterations_saved"] += n
        elif effect == "cut_off":
            t["cut_off"] += 1
    return t


def against_replay(root: Path, loops: list[Loop], sample: list[Loop]) -> dict:
    """`loops`: every loop of the export; `sample`: the evaluation sample."""
    binary = root / WIGGUM
    if not binary.exists():
        raise SystemExit(f"missing {binary}: cd cli && CARGO_TARGET_DIR=target-loop "
                         "cargo build --release")
    version = subprocess.run([str(binary), "--version"], capture_output=True,
                             text=True, check=True).stdout.strip()
    rules = WiggumRules()
    by_set: dict[str, list[Loop]] = {}
    for lp in loops:
        by_set.setdefault(lp.set, []).append(lp)
    compared, differ = 0, []
    for name in EXPORT_SETS:
        out = _replay(binary, root / "data" / "runs" / f"{name}.jsonl")
        ours = by_set.get(name, [])
        if len(out["loops"]) != len(ours):
            raise SystemExit(f"{name}: replay has {len(out['loops'])} loops, the harness "
                             f"{len(ours)}")
        for theirs, lp in zip(out["loops"], ours):
            fire = rules.first_fire(Trace(lp.run_id, [], lp.events))
            stop = fire.iteration if fire else None
            effect, saved = judge(lp.iterations, lp.solved_at, stop)
            mine = {"loop": lp.run_id, "iterations": lp.iterations, "passed_at": lp.solved_at,
                    "stop_at": stop, "guard": fire.pattern if fire else None,
                    "effect": effect, "iterations_saved": saved}
            compared += 1
            if mine != theirs:
                differ.append({"set": name, "replay": theirs, "harness": mine})

    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "sample.jsonl"
        f.write_text("".join(json.dumps(lp.raw) + "\n" for lp in sample))
        out = _replay(binary, f)
    def stop_of(detector, build):
        def stop(lp: Loop) -> int | None:
            fire = detector.first_fire(build(lp))
            return fire.iteration if fire else None
        return stop

    sums = {"rules": (out["rules"], _replay_style_totals(
        sample, stop_of(rules, lambda lp: Trace(lp.run_id, [], lp.events))))}
    for cap in out["caps"]:
        k = cap.pop("cap")
        sums[f"cap{k}"] = (cap, _replay_style_totals(
            sample, stop_of(Cap(k), lambda lp: Trace(lp.run_id, external_steps(lp)))))
    sums_differ = {k: {"replay": a, "harness": b} for k, (a, b) in sums.items() if a != b}
    return {"binary": version, "loops_compared": compared, "loops_differ": differ,
            "sample_loops": len(sample), "sums_compared": len(sums),
            "sums_differ": sums_differ, "sample_sums_replay": out["rules"]}
