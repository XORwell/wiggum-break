"""Three candidate improvements on the recorded loops. DESIGN DATA.

1. `terse_check: skip`, an option the tool has since 0.5.0, on the evaluation
   sample of the baselines comparison.
2. The optional pattern `first_repeat`: break at the first iteration whose
   state (working tree, check result) is the state of an earlier iteration.
3. Graded check progress: how many recorded checks state a count of failing
   tests, and what a rule on that count would do. A measurement; no rule of
   the tool reads a count from this module.

Every rule here was built or shaped with these loops in view. The numbers say
what the rules do on the data they were built on and nothing about loops not
seen. PREREG-candidates.md holds the predictions for the confirmation round.

The Python rules (detectors/wiggum.py) are compared with `wiggum replay` of
the binary on every loop of the export, configuration by configuration.
"""

from __future__ import annotations

import json
import statistics
import subprocess
from pathlib import Path

from .counts import FORMATS, failing_count, output_format
from .data import EXPORT_SETS, Loop
from .detectors import DeLoopRepeat, WiggumRules, is_terse
from .detectors.wiggum import FIRST_REPEAT, NO_PROGRESS, SAME_FAILURE
from .measure import Totals, clopper_pearson, judge
from .trace import Trace, external_steps
from .validate import WIGGUM

NEVER = 1_000_000_000      # a threshold no streak reaches: the rule is off
FR = json.dumps({"first_repeat": {"turns": 1}}, separators=(",", ":"))
OFF = ["--idle", str(NEVER), "--same", str(NEVER)]

#: id -> (the rules in Python, the options of `wiggum replay` that mean the same)
CONFIGS: dict[str, tuple[WiggumRules, list[str]]] = {
    "frozen": (WiggumRules(), []),
    "np": (WiggumRules(same=None), ["--same", str(NEVER)]),
    "terse": (WiggumRules(terse_skip=True), ["--terse-check", "skip"]),
    "fr": (WiggumRules(first_repeat=1), ["--rules", FR]),
    "fr-terse": (WiggumRules(first_repeat=1, terse_skip=True),
                 ["--rules", FR, "--terse-check", "skip"]),
    "fr-alone": (WiggumRules(idle=None, same=None, first_repeat=1), [*OFF, "--rules", FR]),
    # not a candidate: the same rule with the baseline counted as a state,
    # which is the existing optional pattern `cycle` with `turns` 1
    "fr-baseline": (WiggumRules(idle=None, same=None, first_repeat=1, baseline_is_a_state=True),
                    [*OFF, "--rules", '{"cycle":{"turns":1}}']),
}
TEXT = {
    "frozen": "frozen rules (`no_progress`, `same_failure`)",
    "np": "`no_progress` alone",
    "terse": "frozen rules, `terse_check: skip`",
    "fr": "frozen rules and `first_repeat`",
    "fr-terse": "frozen rules and `first_repeat`, `terse_check: skip`",
    "fr-alone": "`first_repeat` alone",
    "fr-baseline": "`first_repeat` alone, baseline counted as a state (`cycle` with `turns` 1)",
    "deloop": "DeLoop port of the baselines comparison (mapping `ext`)",
}
STALL_TURNS = (2, 3, 4, 5)


def _prop(k: int, n: int) -> dict:
    lo, hi = clopper_pearson(k, n)
    return {"k": k, "n": n, "lo": lo, "hi": hi}


def _stop(fire) -> int | None:
    return fire.iteration if fire else None


def _row(loops: list[Loop], stops: dict[str, tuple[int | None, str | None]]) -> dict:
    """The two-sided measure of one stopping rule over `loops`."""
    t = Totals()

    class _F:
        def __init__(self, it, pattern):
            self.iteration, self.pattern = it, pattern

    for lp in loops:
        it, pattern = stops[lp.key]
        t.add(lp, _F(it, pattern) if it is not None else None)
    return {
        "stuck_stopped": _prop(t.stopped, t.stuck), "saved": t.saved,
        "stuck_iterations": t.stuck_iterations, "cut_off": _prop(t.cut_off, t.passing),
        "other": t.other, "other_stopped": t.other_stopped,
        "median_stop": statistics.median(t.stops) if t.stops else None,
        "stop_at": {str(k): t.stops.count(k) for k in sorted(set(t.stops))},
        "patterns": dict(sorted(t.patterns.items())),
        "stopped_ids": sorted(t.stopped_ids), "cut_ids": sorted(t.cut_ids),
    }


# --- the binary ----------------------------------------------------------------

def _replay(binary: Path, file: Path, options: list[str]) -> list[dict]:
    p = subprocess.run([str(binary), "replay", "--json", "--caps", "none", *options, str(file)],
                       capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise SystemExit(f"{binary} replay {' '.join(options)} {file}: exit {p.returncode}\n"
                         f"{p.stderr}")
    return json.loads(p.stdout)["loops"]


def against_binary(root: Path, loops: list[Loop], stops: dict) -> dict:
    """Every configuration, the Python rules against `wiggum replay`, on every
    loop of the export: iteration of the stop, rule, effect, iterations saved."""
    binary = root / WIGGUM
    by_set: dict[str, list[Loop]] = {}
    for lp in loops:
        by_set.setdefault(lp.set, []).append(lp)
    out = {}
    for cid, (_, options) in CONFIGS.items():
        compared, differ = 0, []
        for name in EXPORT_SETS:
            theirs = _replay(binary, root / "data" / "runs" / f"{name}.jsonl", options)
            ours = by_set.get(name, [])
            if len(theirs) != len(ours):
                raise SystemExit(f"{name}: replay has {len(theirs)} loops, the harness {len(ours)}")
            for t, lp in zip(theirs, ours):
                it, guard = stops[cid].get(lp.key, (None, None))
                effect, saved = judge(lp.iterations, lp.solved_at, it)
                if cid == "fr-baseline" and guard == FIRST_REPEAT:
                    guard = "wiggum:cycle"       # the binary's name for this variant
                mine = {"loop": lp.run_id, "iterations": lp.iterations,
                        "passed_at": lp.solved_at, "stop_at": it, "guard": guard,
                        "effect": effect, "iterations_saved": saved}
                compared += 1
                if mine != t:
                    differ.append({"set": name, "replay": t, "harness": mine})
        out[cid] = {"options": options, "loops_compared": compared, "loops_differ": differ}
    return out


# --- 3. counts -------------------------------------------------------------------

def _checks(lp: Loop) -> list[dict]:
    """The checks of a loop in log order, the baseline first."""
    return [e["data"] for e in lp.events if e["type"] in ("check.initial", "check.result")]


def _counts(lp: Loop) -> list[tuple[int, bool, int | None]]:
    """(iteration, passed, count of failing tests or None) per check."""
    return [(d.get("iteration"), bool(d.get("passed")),
             None if d.get("passed") else failing_count(d.get("output_tail")))
            for d in _checks(lp)]


def stall_stop(lp: Loop, turns: int) -> int | None:
    """A rule that is NOT in the tool, replayed to see what it would do: stop
    after the first iteration at which the last `turns` checks all failed,
    all state a count, and none of them states a count below the lowest
    count stated before it in the loop (the baseline check included)."""
    seq = _counts(lp)
    for k in range(1, len(seq)):
        first = k - turns + 1
        if first < 1:
            continue
        stalled = True
        for j in range(first, k + 1):
            _, passed, c = seq[j]
            before = [x[2] for x in seq[:j] if x[2] is not None]
            if passed or c is None or not before or c < min(before):
                stalled = False
                break
        if stalled:
            return seq[k][0]
    return None


def _count_measurement(sample: list[Loop]) -> dict:
    by_format = {f: 0 for f, _, _ in FORMATS}
    by_task: dict[str, dict[str, int]] = {}
    failing = 0
    for lp in sample:
        for d in _checks(lp):
            if d.get("passed"):
                continue
            failing += 1
            f = output_format(d.get("output_tail"))
            by_format[f] += 1
            by_task.setdefault(lp.task, {k: 0 for k, _, _ in FORMATS})[f] += 1
    counted = sum(by_format[f] for f, _, has in FORMATS if has)
    recorded = failing - by_format["unrecorded"]

    def loop_kind(lp: Loop) -> str:
        cs = [c for _, passed, c in _counts(lp) if not passed]
        if cs and all(c is not None for c in cs):
            return "all"
        return "some" if any(c is not None for c in cs) else "none"

    kinds = [loop_kind(lp) for lp in sample]
    tasks_counted = sorted(t for t, d in by_task.items()
                           if any(d[f] for f, _, has in FORMATS if has))
    return {
        "failing_checks": failing, "by_format": by_format,
        # no interval: the checks of one loop are not independent
        "counted": {"k": counted, "n": failing},
        "counted_of_recorded": {"k": counted, "n": recorded},
        "by_task": dict(sorted(by_task.items())),
        "tasks": len(by_task), "tasks_counted": tasks_counted,
        "tasks_label_number": sorted(t for t, d in by_task.items() if d["label_number"]),
        "tasks_terse": sorted(t for t, d in by_task.items() if d["terse"]),
        "loops": len(sample),
        "loops_all_counted": kinds.count("all"), "loops_some_counted": kinds.count("some"),
        "loops_none_counted": kinds.count("none"),
    }


def _breaks_with_progress(sample: list[Loop], stops: dict) -> dict:
    """At how many breaks of a rule did the last check state a count below
    every count stated before it (a new best), or below the count of the
    check before it? A rule that needs the check output to repeat cannot
    break at a new best: an equal output states an equal count."""
    out = {}
    for cid in ("frozen", "fr", "fr-alone"):
        breaks = with_count = new_best = below_previous = 0
        for lp in sample:
            it, _ = stops[cid][lp.key]
            if it is None:
                continue
            breaks += 1
            seq = _counts(lp)
            k = max(i for i, x in enumerate(seq) if x[0] == it)
            c = seq[k][2]
            if c is None:
                continue
            with_count += 1
            before = [x[2] for x in seq[:k] if x[2] is not None]
            new_best += bool(before) and c < min(before)
            below_previous += seq[k - 1][2] is not None and c < seq[k - 1][2]
        out[cid] = {"breaks": breaks, "with_count": with_count, "new_best": new_best,
                    "below_previous": below_previous}
    return out


# --- everything ------------------------------------------------------------------

def run(root: Path, loops: list[Loop], sample: list[Loop], pilot: list[Loop],
        strata: tuple[str, ...]) -> tuple[dict, list[dict]]:
    with_checks = [lp for lp in loops if lp.has_checks]
    stops: dict[str, dict[str, tuple[int | None, str | None]]] = {}
    for cid, (rules, _) in CONFIGS.items():
        stops[cid] = {}
        for lp in with_checks:
            f = rules.first_fire(Trace(lp.run_id, [], lp.events))
            stops[cid][lp.key] = (f.iteration, f.pattern) if f else (None, None)
    deloop = DeLoopRepeat()
    stops["deloop"] = {}
    for lp in with_checks:
        f = deloop.first_fire(Trace(lp.run_id, external_steps(lp)))
        stops["deloop"][lp.key] = (f.iteration, f.pattern) if f else (None, None)

    ids = [*CONFIGS, "deloop"]
    stuck = [lp for lp in sample if lp.cls == "stuck"]
    passing = [lp for lp in sample if lp.cls == "passing"]
    by_key = {lp.key: lp for lp in with_checks}

    def block(ls: list[Loop]) -> dict:
        return {"loops": len(ls), "stuck": sum(lp.cls == "stuck" for lp in ls),
                "passing": sum(lp.cls == "passing" for lp in ls),
                "other": sum(lp.cls == "other" for lp in ls),
                "rows": {cid: _row(ls, stops[cid]) for cid in ids}}

    pooled = block(sample)
    rows = pooled["rows"]

    # 1. terse_check: which cut-offs go, which stay and why, what it costs
    cut_frozen, cut_terse = set(rows["frozen"]["cut_ids"]), set(rows["terse"]["cut_ids"])
    left = []
    for key in sorted(cut_terse):
        lp = by_key[key]
        it, guard = stops["terse"][key]
        tail = next(d.get("output_tail") for d in _checks(lp)
                    if d.get("iteration") == it and lp.checks[it] is d)
        left.append({"loop": key, "task": lp.task, "stop_at": it, "guard": guard,
                     "passed_at": lp.solved_at,
                     "output": "not recorded" if not tail else
                               ("terse" if is_terse(tail) else "recorded, not terse")})
    changed = sorted(k for k in stops["frozen"] if by_key[k] in sample
                     and stops["frozen"][k] != stops["terse"][k])
    changed_stuck = [k for k in changed if by_key[k].cls == "stuck"]
    changed_other = [k for k in changed if by_key[k].cls == "other"]
    terse = {
        "cut_frozen": len(cut_frozen), "cut_terse": len(cut_terse),
        "removed": len(cut_frozen - cut_terse), "added": len(cut_terse - cut_frozen),
        "left": left,
        "left_unrecorded": sum(x["output"] == "not recorded" for x in left),
        "left_tasks": sorted({x["task"] for x in left}),
        "left_sets": sorted({by_key[x["loop"]].set for x in left if x["output"] == "not recorded"}),
        "cut_tasks": sorted({by_key[k].task for k in cut_frozen}),
        "cut_guards": sorted({stops["frozen"][k][1] for k in cut_frozen}),
        "loops_changed": len(changed), "stuck_changed": len(changed_stuck),
        "other_changed": len(changed_other),
        "passing_changed": len(changed) - len(changed_stuck) - len(changed_other),
        # passing loops whose check output is terse where recorded: the loops the option is for
        "passing_on_terse_tasks": sum(
            lp.cls == "passing" and any(is_terse(d.get("output_tail")) for d in _checks(lp))
            for lp in sample),
    }

    # 2. first_repeat
    def earlier(a: str, b: str, ls: list[Loop]) -> dict:
        """Loops of `ls` that `a` stops with an effect, split by when `b` stops them."""
        sooner = same = later = only = 0
        for lp in ls:
            ia, ib = stops[a][lp.key][0], stops[b][lp.key][0]
            if judge(lp.iterations, lp.solved_at, ia)[0] == "none":
                continue
            if judge(lp.iterations, lp.solved_at, ib)[0] == "none":
                only += 1
            elif ia < ib:
                sooner += 1
            elif ia == ib:
                same += 1
            else:
                later += 1
        return {"sooner": sooner, "same": same, "later": later, "only": only}

    def missed(a: str, b: str, ls: list[Loop]) -> list[str]:
        """Loops that `b` stops with an effect and `a` does not."""
        return sorted(lp.key for lp in ls
                      if judge(lp.iterations, lp.solved_at, stops[b][lp.key][0])[0] != "none"
                      and judge(lp.iterations, lp.solved_at, stops[a][lp.key][0])[0] == "none")

    # the Rust rule against the DeLoop port: the same loops, the same iteration?
    dl_differ = []
    for lp in with_checks:
        a, b = stops["fr-alone"][lp.key][0], stops["deloop"][lp.key][0]
        if a != b:
            dl_differ.append({
                "loop": lp.key, "first_repeat": a, "deloop": b, "passed_at": lp.solved_at,
                "effect_first_repeat": judge(lp.iterations, lp.solved_at, a)[0],
                "effect_deloop": judge(lp.iterations, lp.solved_at, b)[0]})
    tasks = {}
    for task in sorted({lp.task for lp in sample}):
        ls = [lp for lp in sample if lp.task == task]
        tasks[task] = {"stuck": sum(lp.cls == "stuck" for lp in ls),
                       "passing": sum(lp.cls == "passing" for lp in ls),
                       "rows": {cid: {k: v for k, v in _row(ls, stops[cid]).items()
                                      if k in ("stuck_stopped", "saved", "cut_off")}
                                for cid in ("frozen", "terse", "fr", "fr-terse", "fr-alone")}}
    # passing loops in which the condition of first_repeat holds at all, and when
    fires_in_passing = [(lp, stops["fr-alone"][lp.key][0]) for lp in passing
                        if stops["fr-alone"][lp.key][0] is not None]
    first_repeat = {
        "vs_frozen_stuck": earlier("fr", "frozen", stuck),
        "alone_vs_frozen_stuck": earlier("fr-alone", "frozen", stuck),
        "frozen_stops_alone_misses": missed("fr-alone", "frozen", stuck),
        "alone_stops_frozen_misses": missed("frozen", "fr-alone", stuck),
        "alone_only_tasks": sorted({by_key[k].task for k in missed("frozen", "fr-alone", stuck)}),
        "neither": sorted(lp.key for lp in stuck
                          if lp.key not in rows["frozen"]["stopped_ids"]
                          and lp.key not in rows["fr-alone"]["stopped_ids"]),
        "deloop_loops_compared": len(with_checks), "deloop_differ": dl_differ,
        "deloop_differ_in_effect": sum(d["effect_first_repeat"] != d["effect_deloop"]
                                       for d in dl_differ),
        "deloop_differ_after_pass": sum(
            d["passed_at"] is not None and d["first_repeat"] is None
            and d["deloop"] > d["passed_at"] for d in dl_differ),
        "fires_in_passing": len(fires_in_passing),
        "fires_in_passing_before_pass": sum(it < lp.solved_at for lp, it in fires_in_passing),
        "baseline_first_iteration_stops": sum(
            stops["fr-baseline"][lp.key][0] == 1 for lp in sample),
        "baseline_cut_tasks": sorted({by_key[k].task for k in rows["fr-baseline"]["cut_ids"]}),
        "tasks": tasks,
    }

    # 3. counts
    stall = {}
    for n in STALL_TURNS:
        alone = {lp.key: (stall_stop(lp, n), f"count_stall:{n}") for lp in with_checks}
        alone = {k: v if v[0] is not None else (None, None) for k, v in alone.items()}

        def with_rules(cid: str) -> dict:
            out = {}
            for lp in with_checks:
                a, b = stops[cid][lp.key], alone[lp.key]
                first = min((x for x in (a, b) if x[0] is not None), key=lambda x: x[0],
                            default=(None, None))
                out[lp.key] = first
            return out

        stall[str(n)] = {"alone": _row(sample, alone), "with_np": _row(sample, with_rules("np")),
                         "with_frozen": _row(sample, with_rules("frozen"))}
        for r in stall[str(n)].values():
            r["cut_tasks"] = sorted({by_key[k].task for k in r["cut_ids"]})
            r["gained_tasks"] = sorted({by_key[k].task for k in r["stopped_ids"]
                                        if k not in rows["frozen"]["stopped_ids"]})
    counts = {
        "measurement": _count_measurement(sample),
        "breaks": _breaks_with_progress(sample, stops),
        "stall": stall,
        # the passing loop with the longest run of checks whose count does not fall
        "longest_flat_run_in_a_passing_loop": max(
            ({"loop": lp.key, "task": lp.task, "passed_at": lp.solved_at,
              "counts": [c for _, p, c in _counts(lp) if not p],
              "run": _longest_flat(_counts(lp))} for lp in passing),
            key=lambda x: (x["run"], x["loop"])),
    }

    results = {
        "configs": {cid: {"text": TEXT[cid], "options": CONFIGS[cid][1] if cid in CONFIGS else None}
                    for cid in ids},
        "sample": {k: v for k, v in pooled.items() if k != "rows"},
        "sample_tasks": len({lp.task for lp in sample}),
        "stuck_tasks": len({lp.task for lp in stuck}),
        "passing_tasks": len({lp.task for lp in passing}),
        "pooled": rows,
        "strata": {s: block([lp for lp in sample if lp.stratum == s]) for s in strata},
        "pilot": block(pilot),
        "terse": terse, "first_repeat": first_repeat, "counts": counts,
        "validation": against_binary(root, loops, stops),
        "binary": subprocess.run([str(root / WIGGUM), "--version"], capture_output=True,
                                 text=True, check=True).stdout.strip(),
    }
    per_loop = []
    for lp in with_checks:
        for cid in ids:
            it, pattern = stops[cid][lp.key]
            per_loop.append({"set": lp.set, "run_id": lp.run_id, "task": lp.task,
                             "mode": lp.mode, "stratum": lp.stratum, "class": lp.cls,
                             "iterations": lp.iterations, "passed_at": lp.solved_at,
                             "config": cid, "stop_at": it, "pattern": pattern})
    return results, per_loop


def _longest_flat(seq: list[tuple[int, bool, int | None]]) -> int:
    """The longest run of failing checks in a row, each with a count that is
    not below the lowest count before it."""
    best = run_ = 0
    for j in range(1, len(seq)):
        _, passed, c = seq[j]
        before = [x[2] for x in seq[:j] if x[2] is not None]
        if not passed and c is not None and before and c >= min(before):
            run_ += 1
            best = max(best, run_)
        else:
            run_ = 0
    return best


__all__ = ["CONFIGS", "FIRST_REPEAT", "NO_PROGRESS", "SAME_FAILURE", "TEXT", "run", "stall_stop"]
