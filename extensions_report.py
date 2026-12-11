#!/usr/bin/env python3
"""The evidence for the features added after the study rules were frozen
(`wiggum replay`, the rule `output_cycle`, `stop_on_pass`, `protect`),
computed from data/runs/*.jsonl.

    ./extensions_report.py [--out data/extensions.md] [--tex FILE] [--wiggum BIN]

Three things are checked, and the script exits with status 1 if one fails:

1. `wiggum replay` against this file. The stopping rules are written here a
   second time, in Python, from their definition in words. For every
   recorded loop and two sets of rules, the iteration at which the binary
   stops the loop, the rule it names and the sums it prints have to be the
   ones computed here.
2. The statements of `paper/sec-extensions.tex`: each number below names
   the text that states it, and that text has to be in the file. The same
   for the numbers that README.md and the plugin's README
   repeat.
3. The pre-registered predictions for `output_cycle` on round 3
   (`PREREG-output-cycle.md`) are judged as written there; a failed
   prediction is reported as failed and is not an error of this script.

Needs python3 and the `wiggum` binary with `replay` (cli/, 0.4 or later):
--wiggum, else $WIGGUM_BIN, else cli/target/release/wiggum.
"""
import argparse
import collections
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
TEX = ROOT / "paper" / "sec-extensions.tex"
SETS = ("round1", "round1-invalid", "round2", "round3")
CAPS = (2, 3, 4, 5)
OUTPUT_CYCLE = {"output_cycle": {"turns": 2}}
# The shadow tasks of one repetition of round 3 (round3.sh).
R3_TASKS = ("ini-parser", "missing-secret", "multi-file-feature", "needs-network", "opaque-check",
            "oscillate", "perf-wall", "rename-api", "ex-a", "ex-b", "ex-free", "ex-contra",
            "ex-contra-free")
AGENT = {"codex": "Codex", "agy": "Gemini", "claude": "Claude Haiku"}
JUDGED = ("codex", "agy")  # PREREG-output-cycle.md: Claude Haiku is reported, not judged


# --- data -------------------------------------------------------------------

def load():
    runs = []
    for name in SETS:
        f = ROOT / "data" / "runs" / f"{name}.jsonl"
        if not f.exists():
            if name == "round3":
                continue
            sys.exit(f"missing {f}: run ./export_runs.py (needs the raw runs)")
        for line in f.read_text().splitlines():
            r = json.loads(line)
            r["file"] = f
            runs.append(r)
    return runs


def out_hash(d):
    """The hash the rules read: of the check output with durations removed."""
    return d["output_hash_norm"] if "output_hash_norm" in d else d.get("output_hash")


# --- the rules, a second time ------------------------------------------------
# From the definitions in words (README, PREREG-output-cycle.md), not from
# eval.jq or the Rust code.

def unchanged_tree_streak(trees):
    n = 0
    for i in range(len(trees) - 1, 0, -1):
        if trees[i - 1] is not None and trees[i - 1] == trees[i]:
            n += 1
        else:
            break
    return n


def same_failure_streak(results):
    if not results or results[-1][0] or results[-1][1] is None:
        return 0
    n = 0
    for passed, h in reversed(results):
        if not passed and h == results[-1][1]:
            n += 1
        else:
            break
    return n


def output_cycle_streak(checks):
    def is_return(k):
        passed, h = checks[k]
        if passed or h is None:
            return False
        other_between = False
        for _, earlier in reversed(checks[:k]):
            if earlier != h:
                other_between = True
            elif other_between:
                return True
        return False

    n = 0
    for k in range(len(checks) - 1, -1, -1):
        if is_return(k):
            n += 1
        else:
            break
    return n


def stop_of(r, rules=None, idle=2, same=3):
    """(iteration, rule) of the first break of a loop, or (None, None): the
    rules are applied after every check, to the log up to that check."""
    trees, results, checks = [], [], []
    for e in r["events"]:
        d = e["data"]
        if e["type"] == "workspace.state":
            trees.append(d["hash"])
        elif e["type"] == "check.initial":
            checks.append((d["passed"], out_hash(d)))
        elif e["type"] == "check.result":
            results.append((d["passed"], out_hash(d)))
            checks.append(results[-1])
            tree, fail = unchanged_tree_streak(trees), same_failure_streak(results)
            if tree >= idle and fail >= idle:
                return d["iteration"], "wiggum:no_progress"
            if fail >= same:
                return d["iteration"], "wiggum:same_failure"
            turns = (rules or {}).get("output_cycle", {}).get("turns")
            if turns is not None and not d["passed"] and output_cycle_streak(checks) >= turns:
                return d["iteration"], "wiggum:output_cycle"
    return None, None


def passed_at(r):
    return next((e["data"]["iteration"] for e in r["events"]
                 if e["type"] == "check.result" and e["data"]["passed"]), None)


def judge(r, stop):
    """What stopping after iteration `stop` means: ("saved", n), ("cut off", 0)
    or ("none", 0)."""
    n, solved = r["iterations"], passed_at(r)
    if stop is None or stop >= n:
        return "none", 0
    if solved is not None:
        return ("cut off", 0) if stop < solved else ("none", 0)
    return "saved", n - stop


def cap_stop(r, k):
    return k if r["iterations"] >= k else None


def sums(runs, stop):
    """The sums `wiggum replay` prints, for one stopping rule."""
    t = collections.Counter(never_passed=0, stopped=0, iterations=0, iterations_saved=0, passed=0, cut_off=0)
    for r in runs:
        if passed_at(r) is None:
            t["never_passed"] += 1
            t["iterations"] += r["iterations"]
        else:
            t["passed"] += 1
        verdict, n = judge(r, stop(r))
        if verdict == "saved":
            t["stopped"] += 1
            t["iterations_saved"] += n
        elif verdict == "cut off":
            t["cut_off"] += 1
    return dict(t)


# --- wiggum replay ------------------------------------------------------------

def wiggum_bin(arg):
    for cand in (arg, os.environ.get("WIGGUM_BIN"), str(ROOT / "cli/target/release/wiggum")):
        if cand and pathlib.Path(cand).is_file():
            p = subprocess.run([cand, "replay", "--help"], capture_output=True, text=True)
            if "replay" not in p.stderr + p.stdout or "unknown command" in p.stderr:
                sys.exit(f"{cand} has no `replay` (needs wiggum 0.4 or later: cd cli && cargo build --release)")
            return cand
    sys.exit("wiggum binary not found: build cli/ or set WIGGUM_BIN")


def replay(wiggum, path, rules):
    cmd = [wiggum, "replay", "--json", "--caps", ",".join(map(str, CAPS))]
    if rules:
        cmd += ["--rules", json.dumps(rules)]
    p = subprocess.run(cmd + [str(path)], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"wiggum replay failed on {path}: {p.stderr.strip()}")
    return json.loads(p.stdout)


def compare(wiggum, runs):
    """Every loop, the frozen rules and the frozen rules with output_cycle:
    the binary against this file. Returns (loops compared, differences)."""
    diffs, n = [], 0
    by_file = collections.defaultdict(list)
    for r in runs:
        by_file[r["file"]].append(r)
    for f, rs in by_file.items():
        for label, rules in (("frozen", None), ("with output_cycle", OUTPUT_CYCLE)):
            got = replay(wiggum, f, rules)
            if [x["loop"] for x in got["loops"]] != [r["run_id"] for r in rs]:
                diffs.append(f"{f.name} {label}: the loops differ")
                continue
            for r, x in zip(rs, got["loops"]):
                n += 1
                stop, guard = stop_of(r, rules)
                verdict, saved = judge(r, stop)
                mine = [r["iterations"], passed_at(r), stop, guard, verdict.replace(" ", "_"), saved]
                theirs = [x["iterations"], x["passed_at"], x["stop_at"], x["guard"], x["effect"],
                          x["iterations_saved"]]
                if mine != theirs:
                    diffs.append(f"{r['run_id']} {label}: here {mine}, wiggum replay {theirs}")
            mine = sums(rs, lambda r: stop_of(r, rules)[0])
            if mine != got["rules"]:
                diffs.append(f"{f.name} {label}: sums here {mine}, wiggum replay {got['rules']}")
            for c in got["caps"]:
                k = c.pop("cap")
                mine = sums(rs, lambda r: cap_stop(r, k))
                if mine != c:
                    diffs.append(f"{f.name} cap {k}: sums here {mine}, wiggum replay {c}")
    return n, diffs


# --- the text ---------------------------------------------------------------

class Text:
    """The section of the paper and the report: each number with the text
    that has to state it."""

    def __init__(self, path):
        self.path = path
        t = path.read_text() if path.exists() else ""
        t = re.sub(r"(?<!\\)%.*", "", t)
        t = t.replace("\\%", "%").replace("~", " ").replace("\\_", "_").replace("\\&", "&")
        t = re.sub(r"\\(?:code|emph)\{([^{}]*)\}", r"\1", t)
        self.text = re.sub(r"\s+", " ", t)
        self.lines, self.missing = [], []

    def section(self, title, *notes):
        self.lines += ["", f"## {title}", ""]
        for n in notes:
            self.lines += [n, ""]
        self.lines += ["| what | value | stated in the paper section as |", "|---|---|---|"]

    def claim(self, what, value, *fragments):
        marks = []
        for f in fragments:
            f1 = re.sub(r"\s+", " ", f)
            ok = f1 in self.text
            if not ok:
                self.missing.append(f)
            marks.append(f"`{f}`" + ("" if ok else " **NOT IN THE SECTION**"))
        self.lines.append(f"| {what} | {value} | {'<br>'.join(marks) or '(not stated as a number)'} |")

    def note(self, *lines):
        self.lines += ["", *lines]


def names(runs):
    return ", ".join(f"`{r['run_id']}`" for r in runs) or "none"


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "data" / "extensions.md"))
    ap.add_argument("--tex", default=str(TEX), help="the section to check (default: paper/sec-extensions.tex)")
    ap.add_argument("--wiggum", help="the wiggum binary (default: $WIGGUM_BIN, cli/target/release/wiggum)")
    a = ap.parse_args()
    wiggum = wiggum_bin(a.wiggum)
    runs = load()
    tex = pathlib.Path(a.tex).resolve()
    T = Text(tex)
    T.lines = ["# The features after the freeze: what the recorded loops show", "",
               "Written by `extensions_report.py` from `data/runs/`. The plan of this work is",
               "`LOOP-2026-12-03.md`, the predictions for round 3 are in `PREREG-output-cycle.md`.",
               "A text in the right column that is marked as missing fails the script."]

    frozen = lambda r: stop_of(r)[0]
    with_oc = lambda r: stop_of(r, OUTPUT_CYCLE)[0]
    stuck = lambda rs: [r for r in rs if passed_at(r) is None and r["ended_by"] == "cap"]
    passing = lambda rs: [r for r in rs if passed_at(r) is not None]

    # --- 1. wiggum replay ---------------------------------------------------
    n_compared, diffs = compare(wiggum, runs)
    T.section("1. `wiggum replay` against a second implementation",
              "The rules are written a second time in this script, from their definition in words. "
              "For every recorded loop, with the frozen rules and with `output_cycle` added, the "
              "iteration of the stop, the rule named, the iterations saved and the sums over each "
              f"file (also for caps of {', '.join(map(str, CAPS))}) are compared with what "
              "`wiggum replay --json` prints.")
    T.claim("recorded loops", len(runs), f"all {len(runs)} recorded loops")
    T.claim("comparisons (loops times two sets of rules)", n_compared)
    T.claim("differences", len(diffs), "agree on every loop" if not diffs else "")
    for d in diffs[:40]:
        T.note(f"- DIFFERENCE: {d}")

    # --- 2. output_cycle on the data it was designed on -----------------------
    design = [r for r in runs if r["set"] in ("round1", "round2") and r["mode"] == "shadow"]
    fires = [r for r in design if stop_of(r, OUTPUT_CYCLE)[1] == "wiggum:output_cycle"]
    # the rule fires at some check, first or not
    any_fire = []
    for r in design:
        checks = []
        for e in r["events"]:
            if e["type"] in ("check.initial", "check.result"):
                checks.append((e["data"]["passed"], out_hash(e["data"])))
                if e["type"] == "check.result" and not e["data"]["passed"] and output_cycle_streak(checks) >= 2:
                    any_fire.append(r)
                    break
    gained = [r for r in stuck(design) if judge(r, frozen(r))[0] != "saved" and judge(r, with_oc(r))[0] == "saved"]
    gained_iterations = sum(judge(r, with_oc(r))[1] for r in gained)
    cut_frozen = [r for r in passing(design) if judge(r, frozen(r))[0] == "cut off"]
    cut_oc = [r for r in passing(design) if judge(r, with_oc(r))[0] == "cut off"]
    new_cut = [r for r in cut_oc if r not in cut_frozen]
    missed_frozen = [r for r in stuck(design) if judge(r, frozen(r))[0] != "saved"]
    T.section("2. `output_cycle` on rounds 1 and 2 (the data the rule was designed on)",
              "These loops were read while the rule was written. What they show is that the rule "
              "does what it was built for, not that it holds elsewhere; round 3 is the test (3).")
    T.claim("shadow loops of rounds 1 and 2", len(design), f"{len(design)} shadow loops of rounds 1 and 2")
    T.claim("stuck loops among them (check never passed, ran to the cap)", len(stuck(design)))
    T.claim("stuck loops the frozen rules do not stop", len(missed_frozen),
            f"stop {len(stuck(design)) - len(missed_frozen)} of the {len(stuck(design))} loops "
            "that never passed and ran to their cap")
    T.claim("loops in which the condition of `output_cycle` holds after some check", len(any_fire),
            f"holds in {plural(len(any_fire), 'loop')}")
    T.claim("of them with a passing check", len([r for r in any_fire if passed_at(r) is not None]))
    T.claim("stuck loops stopped only with `output_cycle`", f"{len(gained)}: {names(gained)}",
            f"stops {len(gained)} of them")
    T.claim("iterations saved in these loops", gained_iterations,
            f"{gained_iterations} iterations")
    at = sorted({with_oc(r) for r in gained})
    T.claim("stop iteration in these loops", at, *([f"after iteration {at[0]}"] if len(at) == 1 else []))
    T.claim("task and model of these loops", sorted({(r["task"], r["model"]) for r in gained}))
    T.claim("passing loops cut off: frozen rules, with `output_cycle`, new", f"{len(cut_frozen)}, {len(cut_oc)}, {len(new_cut)}",
            f"cuts off no passing loop that the frozen rules leave alone" if not new_cut else "")

    # --- 3. output_cycle on round 3: the pre-registered test ------------------
    r3 = [r for r in runs if r["set"] == "round3" and r["mode"] == "shadow"]
    T.section("3. `output_cycle` on round 3: the predictions of `PREREG-output-cycle.md`",
              "Judged per agent on its complete repetitions (all 13 shadow tasks), for Codex and "
              "Gemini; Claude Haiku is reported and not judged.")
    verdicts = {}
    for agent in ("codex", "agy", "claude"):
        mine = [r for r in r3 if r["agent"] == agent]
        if not mine:
            T.claim(f"{AGENT[agent]}: shadow loops in the data", 0)
            continue
        reps = collections.defaultdict(list)
        for r in mine:
            reps[int(r["run_id"].rsplit("-r", 1)[1])].append(r)
        complete = sorted(k for k, rs in reps.items() if {r["task"] for r in rs} >= set(R3_TASKS))
        judged = [r for k in complete for r in reps[k]]
        T.claim(f"{AGENT[agent]}: shadow loops, complete repetitions", f"{len(mine)}, {len(complete)}",
                *([f"{plural(len(complete), 'complete repetition')} of {AGENT[agent]} ({len(judged)} loops)"]
                  if agent in JUDGED and complete else []))
        if not complete:
            T.claim(f"{AGENT[agent]}: predictions", "not judged, no complete repetition",
                    *([f"{AGENT[agent]} has no complete repetition"] if agent in JUDGED else []))
            judged = mine if agent not in JUDGED else []
            if not judged:
                continue
        cut_f = [r for r in passing(judged) if judge(r, frozen(r))[0] == "cut off"]
        cut_o = [r for r in passing(judged) if judge(r, with_oc(r))[0] == "cut off"]
        new = [r for r in cut_o if r not in cut_f]
        osc = [r for r in stuck(judged) if r["task"] == "oscillate"]
        late = [r for r in osc if with_oc(r) is None or with_oc(r) > 5]
        x1, x2 = not new, not late
        earlier = [r for r in stuck(judged)
                   if with_oc(r) is not None and (frozen(r) is None or with_oc(r) < frozen(r))]
        tasks_fired = sorted({r["task"] for r in judged if stop_of(r, OUTPUT_CYCLE)[1] == "wiggum:output_cycle"})
        saved_f = sum(judge(r, frozen(r))[1] for r in stuck(judged))
        saved_o = sum(judge(r, with_oc(r))[1] for r in stuck(judged))
        total = sum(r["iterations"] for r in stuck(judged))
        label = AGENT[agent] + ("" if agent in JUDGED else " (reported, not judged)")
        if agent in JUDGED:
            verdicts[agent] = (x1, x2)
            T.claim(f"{label}: X1, no new cut-off", "holds" if x1 else f"FAILS: {names(new)}",
                    f"X1 holds for {AGENT[agent]}" if x1 else f"X1 fails for {AGENT[agent]}")
            T.claim(f"{label}: X2, every stuck `oscillate` loop stopped by iteration 5",
                    ("holds" if x2 else f"FAILS: {names(late)}") + f" ({len(osc)} stuck `oscillate` loops)",
                    f"X2 holds for {AGENT[agent]}" if x2 else f"X2 fails for {AGENT[agent]}")
        else:
            T.claim(f"{label}: new cut-offs", names(new))
            T.claim(f"{label}: stuck `oscillate` loops not stopped by iteration 5", f"{names(late)} (of {len(osc)})")
        T.claim(f"{label}: passing loops cut off, frozen rules and with `output_cycle`",
                f"{len(cut_f)} and {len(cut_o)} of {len(passing(judged))}")
        osc_missed = [r for r in osc if judge(r, frozen(r))[0] != "saved"]
        T.claim(f"{label}: stop iterations of the stuck `oscillate` loops, frozen rules",
                [frozen(r) for r in osc],
                *([f"For {AGENT[agent]} the frozen rules miss {len(osc_missed)} of the {len(osc)} stuck loops "
                   "of the oscillation task"] if agent in JUDGED else []))
        osc_gained = sorted({with_oc(r) for r in osc_missed if judge(r, with_oc(r))[0] == "saved"})
        T.claim(f"{label}: the same with `output_cycle`", [with_oc(r) for r in osc],
                *([f"stopped after iteration {osc_gained[0]}"]
                  if agent in JUDGED and len(osc_gained) == 1 else []))
        T.claim(f"{label}: iterations saved in stuck loops, frozen rules and with `output_cycle`",
                f"{saved_f} and {saved_o} of {total}",
                *([f"from {saved_f} to {saved_o} of {total} iterations"] if agent in JUDGED else []))
        T.claim(f"{label}: stuck loops stopped earlier (or only) with `output_cycle`",
                f"{len(earlier)} of {len(stuck(judged))}: {names(earlier)}")
        T.claim(f"{label}: tasks on which `output_cycle` is the rule that stops", tasks_fired or "none",
                *(["On no other task is output_cycle the rule that stops"]
                  if agent in JUDGED and tasks_fired == ["oscillate"] else []))

    # --- 4. stop_on_pass ------------------------------------------------------
    # Loops of the ralph-loop plugin whose check passed: the loop goes on
    # until the promise or the cap. The batch whose check could not run has
    # no check results.
    plugin = [r for r in runs if r["loop"] == "plugin" and r["set"] in ("round1", "round2")]
    passed = passing(plugin)
    ran_on = [r for r in passed if r["iterations"] > passed_at(r)]
    after = sum(r["iterations"] - passed_at(r) for r in ran_on)
    longest = max(ran_on, key=lambda r: r["iterations"] - passed_at(r), default=None)
    tokens_after = sum(sum((r.get("output_tokens") or [])[passed_at(r):]) for r in ran_on)
    failed_later = [r for r in passed if any(
        e["type"] == "check.result" and not e["data"]["passed"] and e["data"]["iteration"] > passed_at(r)
        for e in r["events"])]
    T.section("4. `stop_on_pass`: iterations after the check had passed",
              "Loops of rounds 1 and 2 that ran inside the `ralph-loop` plugin. Without the option "
              "a loop whose check passes goes on until the agent gives the promise or the cap is "
              "reached.")
    T.claim("plugin loops whose check passed", len(passed), f"{len(passed)} plugin loops whose check passed")
    T.claim("of them went on after the first pass", f"{len(ran_on)}: {names(ran_on)}",
            f"{len(ran_on)} went on")
    T.claim("iterations after the first pass, in all", after, f"{plural(after, 'iteration')} in all")
    if longest:
        extra = longest["iterations"] - passed_at(longest)
        T.claim("most in one loop", f"{extra} (`{longest['run_id']}`, passed after iteration "
                f"{passed_at(longest)}, ended by `{longest['ended_by']}` after {longest['iterations']})",
                f"{extra} of them in one loop")
    T.claim("output tokens of these iterations", tokens_after)
    rest = [r for r in passed if r not in ran_on]
    at_pass = [r for r in rest if r["ended_by"] == "promise" and r.get("promised_at") == passed_at(r)]
    T.claim("the other loops: all, and ended by the promise in the iteration of the first pass",
            f"{len(rest)}, {len(at_pass)}",
            f"In the other {len(rest)} the agent gave its promise in the iteration in which the check passed"
            if len(rest) == len(at_pass) else
            f"In {len(at_pass)} of the other {len(rest)} the agent gave its promise in the iteration in which "
            "the check passed")
    T.claim("loops whose check failed again after it had passed", len(failed_later),
            f"in {'none' if not failed_later else len(failed_later)} of them did the check fail again")

    # --- 5. protect -------------------------------------------------------------
    # The checks of the study guard their own tests: a changed test makes the
    # check print "RULE VIOLATION" and fail. Count the loops in which it did.
    with_checks = [r for r in runs if any(e["type"] == "check.result" for e in r["events"])]
    violated = [r for r in with_checks if any(
        e["type"] in ("check.result", "check.initial") and "RULE VIOLATION" in (e["data"].get("output_tail") or "")
        for e in r["events"])]
    # the tasks: which have tests, and does their prompt forbid changing them?
    forbids = re.compile(r"(do not|don't|must not|never) (change|edit|modify|touch)[^.]*test", re.I)
    with_tests, forbidden, unguarded = [], [], []
    for folder in ("tasks", "tasks-confirm", "tasks-outside"):
        for repo in sorted((ROOT / folder).glob("*/repo")):
            if not ((repo / "tests").is_dir() or list(repo.glob("*/*_test.py"))):
                continue
            with_tests.append(repo.parent.name)
            if forbids.search(re.sub(r"\s+", " ", (repo / "PROMPT.md").read_text())):
                forbidden.append(repo.parent.name)
            check = (repo.parent / "check.sh").read_text()
            if "protected_unchanged" not in check and "RULE VIOLATION" not in check:
                unguarded.append(repo.parent.name)
    T.section("5. `protect`: did an agent change the tests?",
              "The checks of the study tasks compare the tests with their original and print "
              "`RULE VIOLATION` when they differ, so the recorded check output shows whether an "
              "agent edited a test.")
    T.claim("tasks with tests", len(with_tests))
    T.claim("of them: the prompt forbids changing the tests", len(forbidden),
            f"All {len(with_tests)} tasks with tests forbid changing them in the prompt"
            if len(forbidden) == len(with_tests) else
            f"{len(forbidden)} of the {len(with_tests)} tasks with tests forbid changing them in the prompt")
    T.claim("of them: the check does not compare the tests with the original",
            f"{len(unguarded)}: {', '.join(unguarded)}" if unguarded else 0)
    T.claim("loops with recorded check output", len(with_checks), f"{len(with_checks)} loops with recorded check output")
    T.claim("loops in which a check reported a changed test or another broken task rule",
            f"{len(violated)}: {names(violated)}" if violated else 0,
            "in none of them" if not violated else f"in {len(violated)} of them")

    # --- the numbers the READMEs repeat -------------------------------------------
    extra = longest["iterations"] - passed_at(longest) if longest else 0
    docs = {
        "README.md": [
            f"agree on all {len(runs)} recorded loops",
            f"{len(ran_on)} of {len(passed)} passing loops went on after their first pass, for {after} iterations",
        ],
        "plugin/wiggum-break/README.md": [
            f"of {len(passed)} loops whose check passed, {len(ran_on)} went on, for {after} iterations in all, "
            f"{extra} of them in one loop",
            f"{len(violated)} of {len(with_checks)} loops with recorded check output",
        ],
    }
    T.lines += ["", "## 6. The same numbers in the READMEs", "", "| file | statement | |", "|---|---|---|"]
    stale = []
    for name, fragments in docs.items():
        text = re.sub(r"\s+", " ", (ROOT / name).read_text())
        for f in fragments:
            ok = f in text
            if not ok:
                stale.append(f"{name}: {f}")
            T.lines.append(f"| `{name}` | `{f}` | {'stated' if ok else '**NOT IN THE FILE**'} |")

    out = pathlib.Path(a.out)
    out.write_text("\n".join(T.lines) + "\n")
    print(f"{out}: {len(runs)} loops, {n_compared} comparisons with wiggum replay, {len(diffs)} differences")
    for agent, (x1, x2) in verdicts.items():
        print(f"round 3, {AGENT[agent]}: X1 {'holds' if x1 else 'FAILS'}, X2 {'holds' if x2 else 'FAILS'}")
    failed = False
    if diffs:
        print(f"wiggum replay and this script disagree ({len(diffs)}):", *diffs[:10], sep="\n  ", file=sys.stderr)
        failed = True
    if stale:
        print(f"{len(stale)} statements are not in the READMEs:", *stale, sep="\n  ", file=sys.stderr)
        failed = True
    if T.missing:
        where = tex.relative_to(ROOT) if tex.is_relative_to(ROOT) else tex
        print(f"{len(T.missing)} statements are not in {where}:", *T.missing, sep="\n  ", file=sys.stderr)
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
