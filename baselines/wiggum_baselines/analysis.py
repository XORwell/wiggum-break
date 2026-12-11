"""Everything the report states, computed from the recorded loops."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

from . import candidates
from .configs import MAPPING_TEXT, iteration_configs, stream_detectors
from .data import CodexRun, Loop, load_codex_runs, load_export
from .detectors import openhands, pydantic_harness
from .measure import Totals, clopper_pearson
from .trace import Step, Trace
from .validate import against_replay

STRATA = ("round1", "round2", "round3")           # the evaluation sample
STRATUM_TEXT = {
    "pilot": "pilot (the design data of Wiggum's rules)",
    "round1": "round 1, confirmation tasks",
    "round2": "round 2",
    "round3": "round 3 (plain loops, other agents)",
}
#: smallest number of tool calls in one history from which a call pattern of
#: the detector can fire (read from the defaults: see report)
MAIN = ("wiggum", "openhands-ext", "pydantic-ext", "deloop-ext")


def _prop(k: int, n: int) -> dict:
    lo, hi = clopper_pearson(k, n)
    return {"k": k, "n": n, "lo": lo, "hi": hi}


def _totals(cfg_id: str, loops: list[Loop], fires: dict) -> dict:
    t = Totals()
    for lp in loops:
        t.add(lp, fires[cfg_id][lp.key])
    return {
        "stuck_stopped": _prop(t.stopped, t.stuck),
        "saved": t.saved, "stuck_iterations": t.stuck_iterations,
        "cut_off": _prop(t.cut_off, t.passing),
        "other": t.other, "other_stopped": t.other_stopped,
        "median_stop": statistics.median(t.stops) if t.stops else None,
        "patterns": dict(sorted(t.patterns.items())),
        "stopped_ids": sorted(t.stopped_ids), "cut_ids": sorted(t.cut_ids),
    }


def _paired(a: dict, b: dict, stuck: list[Loop], passing: list[Loop]) -> dict:
    """Wiggum (a) against a baseline (b) on the same loops."""
    sa, sb = set(a["stopped_ids"]), set(b["stopped_ids"])
    ca, cb = set(a["cut_ids"]), set(b["cut_ids"])
    return {
        "stuck": {"both": len(sa & sb), "only_wiggum": len(sa - sb),
                  "only_baseline": len(sb - sa), "neither": len(stuck) - len(sa | sb)},
        "passing": {"both": len(ca & cb), "only_wiggum": len(ca - cb),
                    "only_baseline": len(cb - ca), "neither": len(passing) - len(ca | cb)},
    }


def _native_bound(stuck: list[Loop]) -> dict:
    """What a detector whose history starts anew with every iteration could
    do at most, from the number of tool calls per iteration alone: it cannot
    fire in an iteration with fewer calls than its smallest call threshold."""
    known = [lp for lp in stuck if lp.tool_calls and len(lp.tool_calls) == lp.iterations
             and all(c is not None for c in lp.tool_calls)]
    calls = [c for lp in known for c in lp.tool_calls]
    out = {"loops": len(known), "loops_without_counts": len(stuck) - len(known),
           "iterations": len(calls), "median_calls": statistics.median(calls) if calls else None,
           "zero_calls": sum(c == 0 for c in calls), "thresholds": {}}
    for m in (2, 3, 4):
        # an iteration before the last with at least m calls: only there could
        # a stop still save an iteration
        could = sum(any(c >= m for c in lp.tool_calls[:-1]) for lp in known)
        out["thresholds"][str(m)] = {
            "iterations_below": _prop(sum(c < m for c in calls), len(calls)),
            "loops_possible": _prop(could, len(known)),
        }
    return out


def _enforced(loops: list[Loop], fires: dict) -> dict:
    """Enforced loops that Wiggum broke while they ran. They ended at the
    break, so nothing is known about what came after: only whether a baseline
    had fired by then."""
    broken = [lp for lp in loops if lp.mode == "enforce" and lp.has_checks
              and lp.ended_by == "wiggum" and lp.raw.get("wiggum_break_at")]
    out = {"loops": len(broken), "rows": {}}
    for cfg in iteration_configs():
        if cfg.group == "own" and not cfg.id.startswith("wiggum"):
            continue
        by = earlier = 0
        for lp in broken:
            f = fires[cfg.id][lp.key]
            if f and f.iteration <= lp.raw["wiggum_break_at"]:
                by += 1
                earlier += f.iteration < lp.raw["wiggum_break_at"]
        out["rows"][cfg.id] = {"by_break": _prop(by, len(broken)), "earlier": earlier}
    return out


CODEX_STORED = Path("data") / "baselines-codex.json"


def _codex_or_stored(root: Path) -> dict:
    """The Codex part from `results-remedy/`; where that folder is not there
    (it is not in git), the counts stored at the last run that had it. The
    stored file holds counts only, no text of a session, and is rewritten
    whenever the raw sessions are there."""
    stored = root / CODEX_STORED
    codex = _codex(load_codex_runs(root))
    if codex["available"]:
        # No sort_keys: the order of "rows" is the order of the report's table.
        stored.write_text(json.dumps(codex, indent=1) + "\n")
        return {**codex, "stored": False}
    if stored.is_file():
        return {**json.loads(stored.read_text()), "stored": True}
    return codex


def _codex(runs: list[CodexRun]) -> dict:
    """The Codex sessions of the remedy experiment, at tool-call granularity."""
    if not runs:
        return {"available": False}
    sessions = [s for r in runs for s in r.sessions]
    calls = [sum(st.kind == "call" for st in s.steps) for s in sessions]
    first = [r for r in runs if r.phase("loop1")]
    broken = [r for r in first if r.broke_at and not r.solved_before_break]
    out = {
        "available": True, "runs": len(runs), "sessions": len(sessions),
        "calls": sum(calls), "median_calls": statistics.median(calls), "max_calls": max(calls),
        "loop1_runs": len(first), "loop1_broken": len(broken),
        "loop1_sessions": sum(len(r.phase("loop1")) for r in broken),
        "break_iterations": dict(sorted(
            {str(k): sum(r.broke_at == k for r in broken)
             for k in {r.broke_at for r in broken}}.items())),
        "rows": {},
    }
    for det in stream_detectors():
        # native: the detector's history starts with the session
        native, native_patterns = 0, {}
        for s in sessions:
            f = det.first_fire(Trace(f"{s.run_id}/{s.phase}-{s.index}", s.steps))
            if f:
                native += 1
                native_patterns[f.pattern] = native_patterns.get(f.pattern, 0) + 1
        # carried: one history over the sessions of the first loop, up to the
        # session after which Wiggum broke it
        by = earlier = 0
        carried_patterns, at = {}, []
        for r in broken:
            steps: list[Step] = []
            for s in r.phase("loop1"):
                if s.index <= r.broke_at:
                    steps += s.steps
            f = det.first_fire(Trace(r.run_id, steps))
            if f:
                by += 1
                earlier += f.iteration < r.broke_at
                at.append(f.iteration)
                carried_patterns[f.pattern] = carried_patterns.get(f.pattern, 0) + 1
        out["rows"][det.id] = {
            "label": det.label, "origin": det.origin,
            "native": _prop(native, len(sessions)),
            "native_patterns": dict(sorted(native_patterns.items())),
            "carried_by_break": _prop(by, len(broken)), "carried_earlier": earlier,
            "carried_sessions": dict(sorted(
                {str(k): at.count(k) for k in set(at)}.items())),
            "carried_patterns": dict(sorted(carried_patterns.items())),
        }
    return out


def run(root: Path) -> tuple[dict, list[dict], dict, list[dict]]:
    """The results and one row per loop and configuration, for the published
    detectors and for the candidate rules (candidates.py)."""
    loops = load_export(root)
    with_checks = [lp for lp in loops if lp.has_checks]
    configs = iteration_configs()
    fires = {c.id: {lp.key: c.detector.first_fire(c.build(lp)) for lp in with_checks}
             for c in configs}

    shadow = [lp for lp in with_checks if lp.mode == "shadow"]
    sample = [lp for lp in shadow if lp.stratum in STRATA]
    pilot = [lp for lp in shadow if lp.stratum == "pilot"]
    stuck = [lp for lp in sample if lp.cls == "stuck"]
    passing = [lp for lp in sample if lp.cls == "passing"]

    def block(ls: list[Loop]) -> dict:
        return {
            "loops": len(ls), "tasks": len({lp.task for lp in ls}),
            "agents": sorted({lp.agent for lp in ls}),
            "stuck": sum(lp.cls == "stuck" for lp in ls),
            "passing": sum(lp.cls == "passing" for lp in ls),
            "other": sum(lp.cls == "other" for lp in ls),
            "stuck_tasks": sorted({lp.task for lp in ls if lp.cls == "stuck"}),
            "passing_tasks": sorted({lp.task for lp in ls if lp.cls == "passing"}),
            "rows": {c.id: _totals(c.id, ls, fires) for c in configs},
        }

    pooled = block(sample)
    strata = {s: block([lp for lp in sample if lp.stratum == s]) for s in STRATA}
    strata["pilot"] = block(pilot)

    # by task, for the rows that stop anything
    tasks = {}
    for task in sorted({lp.task for lp in sample}):
        ls = [lp for lp in sample if lp.task == task]
        tasks[task] = {
            "stuck": sum(lp.cls == "stuck" for lp in ls),
            "passing": sum(lp.cls == "passing" for lp in ls),
            "rows": {cid: {k: v for k, v in _totals(cid, ls, fires).items()
                           if k in ("stuck_stopped", "cut_off", "saved")} for cid in MAIN},
        }

    # the 78 shadow runs of the paper's two evaluation rounds, as a check that
    # the sample and the classes are the paper's
    paper78 = [lp for lp in shadow if lp.kind == "plugin" and (
        (lp.set == "round1" and lp.task_set == "confirmation")
        or (lp.set == "round2" and lp.raw.get("ralph") == "fixed"
            and not lp.raw.get("trial") and lp.raw.get("cap") != 20))]
    t78 = _totals("wiggum", paper78, fires)
    shadow12 = [lp for lp in shadow if lp.set in ("round1", "round2")]
    t129 = _totals("wiggum", shadow12, fires)

    calls = [c for lp in sample for c in (lp.tool_calls or []) if c is not None]
    results = {
        "export": {
            "loops": len(loops), "with_checks": len(with_checks),
            "without_checks": len(loops) - len(with_checks),
            "shadow": len(shadow), "enforce": len(with_checks) - len(shadow),
        },
        "sample": {k: v for k, v in pooled.items() if k != "rows"},
        "sample_calls_per_iteration_median": statistics.median(calls),
        "configs": [{"id": c.id, "label": c.label, "origin": c.detector.origin,
                     "mapping": c.mapping, "group": c.group} for c in configs],
        "mappings": MAPPING_TEXT,
        "pooled": pooled["rows"],
        "strata": strata,
        "paired": {cid: _paired(pooled["rows"]["wiggum"], pooled["rows"][cid], stuck, passing)
                   for cid in pooled["rows"] if cid != "wiggum"},
        "tasks": tasks,
        "native_bound": _native_bound(stuck),
        "enforced": _enforced(with_checks, fires),
        "codex": _codex_or_stored(root),
        "thresholds": {"openhands": openhands.default_thresholds(),
                       "pydantic": pydantic_harness.default_thresholds()},
        "pins": json.loads((root / "baselines" / "upstream" / "PINS.json").read_text()),
        "validation": {
            **against_replay(root, loops, sample),
            "paper78": {"loops": len(paper78), "stuck_stopped": t78["stuck_stopped"],
                        "cut_off": t78["cut_off"]},
            "shadow_rounds_1_2": {"loops": len(shadow12),
                                  "stuck_stopped": t129["stuck_stopped"]},
        },
    }
    per_loop = []
    for lp in with_checks:
        for c in configs:
            f = fires[c.id][lp.key]
            per_loop.append({
                "set": lp.set, "run_id": lp.run_id, "task": lp.task, "agent": lp.agent,
                "mode": lp.mode, "stratum": lp.stratum, "class": lp.cls,
                "iterations": lp.iterations, "passed_at": lp.solved_at, "config": c.id,
                "stop_at": f.iteration if f else None, "pattern": f.pattern if f else None,
            })
    cand, cand_per_loop = candidates.run(root, loops, sample, pilot, STRATA)
    return results, per_loop, cand, cand_per_loop
