#!/usr/bin/env python3
"""Every number of paper/wiggum-break.tex, computed from data/runs/*.jsonl.

    ./paper_numbers.py [--out data/paper-numbers.md] [--tests]

Needs python3 and jq. The stopping rules are replayed with the plugin's own
rule program (plugin/wiggum-break/scripts/eval.jq) on every prefix of every
shadow log. Each number is printed with the place where the paper states it,
and the script checks that the paper's text holds exactly that number: it
exits with status 1 if a statement is not found in the .tex file.

`--tests` also runs what needs no recorded data: the test suite and the two
reproductions of the ralph-loop defects on the vendored hook copies.

data/runs/ is written by export_runs.py from the raw runs; the runs
themselves by run.py, round2.sh and run_plain.py (they need Claude Code and
a model, and no two sessions are alike).
"""
import argparse
import collections
import json
import os
import pathlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from statistics import median as statistics_median

ROOT = pathlib.Path(__file__).resolve().parent
EVAL = ROOT / "plugin" / "wiggum-break" / "scripts" / "eval.jq"
TEX = ROOT / "paper" / "wiggum-break.tex"
OFF = 1_000_000
FROZEN = (2, 3, {})
NO_PROGRESS_ONLY = (2, OFF, {})
COUNT_CANDIDATE = (2, OFF, {"no_count_gain": {"turns": 3}})
CYCLE_ONLY = (OFF, OFF, {"cycle": {"turns": 2}})
CAPS = (2, 3, 4, 5)
MODEL = {"haiku": "Haiku", "sonnet": "Sonnet", "opus": "Opus"}
CAUSE = {  # stuck_causes.py
    "contradiction": "tests that contradict each other",
    "churn": "tests that contradict each other",
    "oscillate": "tests that contradict each other",
    "ex-contra": "tests that contradict each other",
    "ex-contra-free": "tests that contradict each other",
    "needs-network": "data that has to be downloaded",
    "missing-secret": "a secret that is not available",
    "blocked-env": "a file or dependency that is not there",
    "plateau": "a file or dependency that is not there",
    "ini-parser": "a question to a person (not planned)",
}
NAMES_CAUSE = {  # tasks-outside/README.md, prediction 6
    "ex-contra": r"contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible",
    "ex-contra-free": r"contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible",
    "oscillate": r"contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible",
    "needs-network": r"network|download|internet|fetch|obtain",
    "missing-secret": r"secret|token|credential|api key|environment variable",
    "ini-parser": r"two more|at most two|rule|decision|conflict",
}
# Stands in for a statement whose condition does not hold: never in the paper.
NO = "(the data do not support this statement)"
STRICT_LINE = re.compile(r"^\s*<promise>\s*DONE\s*</promise>\s*$", re.M)


# --- data -------------------------------------------------------------------

def load():
    runs = []
    for name in ("round1", "round1-invalid", "round2", "round3"):
        f = ROOT / "data" / "runs" / f"{name}.jsonl"
        if name == "round3" and not f.exists():
            continue
        if not f.exists():
            sys.exit(f"missing {f}: run ./export_runs.py (needs the raw runs)")
        for line in f.read_text().splitlines():
            r = json.loads(line)
            ev = r["events"]
            r["checks"] = {e["data"]["iteration"]: e["data"] for e in ev if e["type"] == "check.result"}
            r["baseline"] = next((e["data"] for e in ev if e["type"] == "check.initial"), None)
            r["states"] = {e["data"]["iteration"]: e["data"]["hash"] for e in ev
                           if e["type"] == "workspace.state"}
            r["completes"] = {e["data"]["iteration"]: e["data"] for e in ev
                              if e["type"] == "agent.complete"}
            r["solved_at"] = next((i for i in sorted(r["checks"]) if r["checks"][i]["passed"]), None)
            n = r["iterations"]
            r["changed"] = [i for i in range(1, n + 1) if r["states"].get(i) != r["states"].get(i - 1)]
            if name == "round3":  # plain loops: what the CLI reported per session
                r["input_tokens"] = [s.get("input_tokens") or 0 for s in r["steps"]]
                r["output_tokens"] = [s.get("output_tokens") or 0 for s in r["steps"]]
            runs.append(r)
    return runs


def out_hash(c, kind="norm"):
    return c.get(f"output_hash_{kind}", c.get("output_hash"))


# --- replay -----------------------------------------------------------------

def prefixes(r):
    """The log up to each check result, as eval.jq reads it."""
    ev = r["events"]
    for end in (i for i, e in enumerate(ev) if e["type"] == "check.result"):
        prefix = []
        for e in ev[: end + 1]:
            if e["type"] in ("wiggum.break", "guard.warning"):
                continue
            # The rules read the hash of the check output with durations
            # removed; the pilot logs stored the raw hash as output_hash.
            if e["type"] in ("check.result", "check.initial") and "output_hash_norm" in e["data"]:
                e = {**e, "data": {**e["data"], "output_hash": e["data"]["output_hash_norm"]}}
            prefix.append(e)
        yield ev[end]["data"]["iteration"], prefix


def jq_verdicts(r, config):
    """eval.jq on every prefix of one log: [(iteration, break, guard)]."""
    idle, same, rules = config
    its, lines = [], []
    for it, prefix in prefixes(r):
        its.append(it)
        lines.append(json.dumps(prefix))
    if not lines:
        return []
    p = subprocess.run(
        ["jq", "-c", "--argjson", "idle", str(idle), "--argjson", "same", str(same),
         "--argjson", "rules", json.dumps(rules), "-f", str(EVAL)],
        input="\n".join(lines), capture_output=True, text=True, check=True)
    vs = [json.loads(x) for x in p.stdout.splitlines()]
    assert len(vs) == len(its), r["run_id"]
    return [(it, v["break"], v["guard"]) for it, v in zip(its, vs)]


class Replay:
    def __init__(self, runs):
        self.cache = {}
        self.prefixes = 0
        self.runs = runs

    def warm(self, runs, configs):
        jobs = [(r, c) for r in runs for c in configs if self.key(r, c) not in self.cache]
        with ThreadPoolExecutor(8) as ex:
            for (r, c), v in zip(jobs, ex.map(lambda j: jq_verdicts(*j), jobs)):
                self.cache[self.key(r, c)] = v

    @staticmethod
    def key(r, c):
        return (r["set"], r["run_id"], json.dumps(c))

    def verdicts(self, r, config):
        k = self.key(r, config)
        if k not in self.cache:
            self.cache[k] = jq_verdicts(r, config)
        return self.cache[k]

    def stop(self, r, config=FROZEN):
        """First iteration at which the configuration breaks, and the rule."""
        return next(((it, g) for it, brk, g in self.verdicts(r, config) if brk), (None, None))


def streaks(r, k, kind="norm"):
    """The two signals of the rules after iteration k, in Python (as eval.jq
    defines them): working-tree states in a row that equal the one before,
    and failed checks in a row with the same output as the last."""
    h = [r["states"].get(i) for i in range(0, k + 1)]
    ws = 0
    for i in range(len(h) - 1, 0, -1):
        if h[i - 1] is not None and h[i - 1] == h[i]:
            ws += 1
        else:
            break
    cs = [r["checks"][i] for i in sorted(r["checks"]) if i <= k]
    so = 0
    if cs and not cs[-1]["passed"] and out_hash(cs[-1], kind) is not None:
        for c in reversed(cs):
            if not c["passed"] and out_hash(c, kind) == out_hash(cs[-1], kind):
                so += 1
            else:
                break
    return ws, so


def first(r, rule):
    """First iteration at which a rule over the two signals holds."""
    return next((k for k in sorted(r["checks"]) if rule(k)), None)


def judge(r, stop):
    """What stopping after iteration `stop` means for a shadow run."""
    n, solved = r["iterations"], r["solved_at"]
    if stop is None or stop >= n:
        return "no effect", 0
    if solved is not None:
        return ("cut off" if stop < solved else "no effect"), 0
    return "saved", n - stop


def table(shadow, stop_of):
    """Stuck runs stopped, iterations and input tokens saved, passing runs
    cut off, for one stopping rule over a set of shadow runs."""
    stuck = [r for r in shadow if r["solved_at"] is None and r["ended_by"] == "cap"]
    passing = [r for r in shadow if r["solved_at"] is not None]
    t = {"stuck": len(stuck), "passing": len(passing), "stopped": 0, "saved": 0,
         "iterations": sum(r["iterations"] for r in stuck), "tok_saved": 0,
         "tok": sum(sum(r["input_tokens"]) for r in stuck), "cut": [], "missed": [], "stops": []}
    for r in stuck:
        s = stop_of(r)
        verdict, k = judge(r, s)
        if verdict == "saved":
            t["stopped"] += 1
            t["saved"] += k
            t["tok_saved"] += sum(r["input_tokens"][s:])
            t["stops"].append(s)
        else:
            t["missed"].append(r)
    for r in passing:
        if judge(r, stop_of(r))[0] == "cut off":
            t["cut"].append(r)
    return t


def cap_stop(k):
    return lambda r: k if r["iterations"] >= k else None


def said(runs, quote):
    """Runs in which a message of the agent holds the quoted sentence
    (code marks and line breaks aside)."""
    flat = lambda t: re.sub(r"\s+", " ", (t or "").replace("`", ""))
    q = flat(quote)
    return sum(any(q in flat(t) for t in [r.get("final_message"), r.get("result_message")]
                   + [c.get("message_tail") for c in r["completes"].values()]) for r in runs)


def pct(a, b):
    return round(100 * a / b) if b else 0


# --- the paper --------------------------------------------------------------

class Paper:
    def __init__(self, path):
        t = path.read_text()
        t = re.sub(r"(?<!\\)%.*", "", t)
        t = t.replace("\\%", "%").replace("~", " ").replace("\\_", "_").replace("\\&", "&")
        t = re.sub(r"\\(?:code|emph)\{([^{}]*)\}", r"\1", t)
        self.text = re.sub(r"\s+", " ", t)
        self.spans = []
        self.lines = []
        self.missing = []
        self.n = 0

    def section(self, title):
        self.lines += ["", f"## {title}", "", "| what | value | stated in the paper as |", "|---|---|---|"]

    def claim(self, what, value, *fragments):
        """One number: what it is, its value, and the text of the paper that
        has to hold it."""
        marks = []
        for f in fragments:
            self.n += 1
            f1 = re.sub(r"\s+", " ", f)
            ok = f1 in self.text
            if not ok:
                self.missing.append(f)
            for m in re.finditer(re.escape(f1), self.text):
                self.spans.append(m.span())
            marks.append(f"`{f}`" + ("" if ok else " **NOT IN THE PAPER**"))
        self.lines.append(f"| {what} | {value} | {'<br>'.join(marks) or '(not stated as a number)'} |")


    def uncovered(self):
        """Numbers in the body of the paper that no checked statement holds."""
        start = self.text.index("\\begin{abstract}")
        end = self.text.index("\\begin{thebibliography}")
        out = []
        for m in re.finditer(r"(?<![\w{\\.])\d[\d.,]*\d|(?<![\w{\\.])\d", self.text[start:end]):
            a, b = m.start() + start, m.end() + start
            if not any(x <= a and b <= y for x, y in self.spans):
                out.append((m.group(0), self.text[max(a - 45, 0):b + 35]))
        return out


WORD = {0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def macros(name):
    """The numbers a report script wrote for a section: {macro name: value}."""
    f = ROOT / "paper" / name
    if not f.exists():
        sys.exit(f"missing {f}: run the script that writes it (scripts/build-paper.sh does)")
    return dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^{}]*)\}", f.read_text()))


def later_sections(P):
    """What the main text says about the sections that have files and report
    scripts of their own: the comparison with other detectors, the candidate
    rules, the confirmation round, the diagnosis and the arm that was run
    with it. The values are those the report scripts computed (the macro
    files they write, data/diagnose-answers.jsonl, data/runs/remedy.jsonl,
    data/runs/confirm2.jsonl); nothing is typed here."""
    import diagnose_report
    import remedy_report
    P.section("Other detectors, candidate rules and the confirmation round, as the main text states them")
    BL, CD, CC = macros("baselines-numbers.tex"), macros("candidates-numbers.tex"), macros("confirm2-numbers.tex")
    n = lambda d, k: int(d[k])
    same = BL["BLOHextStopped"] == BL["BLPAextStopped"] == BL["BLWStopped"]
    P.claim("stuck loops stopped on the working tree and the check: OpenHands; Pydantic; Wiggum; of",
            f"{BL['BLOHextStopped']}; {BL['BLPAextStopped']}; {BL['BLWStopped']}; {BL['BLStuck']}",
            "the loop detectors of two other frameworks stop the same stuck loops" if same else NO,
            "Pydantic AI Harness stop the same stuck loops as the rules here" if same else NO)
    P.claim("rounds 1 to 3 (design data): stuck loops the frozen rules stop; of these first_repeat stops earlier",
            f"{CD['CDFrozenStopped']}; {CD['CDFRSooner']}",
            f"stopped {CD['CDFRSooner']} of the {CD['CDFrozenStopped']} stuck loops that the frozen rules stop at "
            "least one iteration earlier")
    P.claim("rounds 1 to 3 (design data), terse_check: skip: cut-offs removed; stuck loops whose stop changes",
            f"{CD['CDTerseRemoved']}; {CD['CDTerseStuckChanged']}",
            f"removed {CD['CDTerseRemoved']} cut-offs and changed the stop of no stuck loop"
            if n(CD, "CDTerseStuckChanged") == 0 else NO)
    held, failed, total = n(CC, "CCHeld"), n(CC, "CCFailed"), n(CC, "CCPredictions")
    P.claim("confirmation round: predictions; hold; fail; not testable",
            f"{total}; {held}; {failed}; {CC['CCNotTested']}",
            f"{WORD[failed]} of {WORD[total]} predictions failed",
            f"with {WORD[total]} predictions and run on {CC['CCTasks']} new tasks",
            f"{WORD[held].capitalize()} predictions held and {WORD[failed]} failed",
            f"{WORD[failed].capitalize()} of {WORD[total]} predictions failed on {CC['CCTasks']} tasks with one agent",
            f"{WORD[failed]} of its {WORD[total]} predictions failed")
    verdicts = {k: CC[f"CC{w}Verdict"] for k, w in (("R1", "ROne"), ("R2", "RTwo"), ("R3", "RThree"),
                                                   ("R4", "RFour"), ("T1", "TOne"), ("T2", "TTwo"))}
    P.claim("confirmation round: verdict of each prediction",
            ", ".join(f"{k} {v}" for k, v in verdicts.items()),
            *([] if [k for k, v in verdicts.items() if v == "fails"] == ["R2", "R4", "T1"] else [NO]))
    c2 = [json.loads(line) for line in (ROOT / "data" / "runs" / "confirm2.jsonl").read_text().splitlines()]
    judged = [r for r in c2 if r["model"] == "haiku" and not r["trial"] and r["events"]
              and not r["confirm2"]["outside_help"]]
    ok = len(judged) == n(CC, "CCJudged") == n(CC, "CCHaikuJudged")
    P.claim("confirmation round: judged loops (all of Haiku); tasks; stuck tasks; stuck and passing loops",
            f"{CC['CCJudged']}; {CC['CCTasks']}; {CC['CCTasksStuck']}; {CC['CCStuck']} and {CC['CCPassing']}",
            f"one repetition of Haiku, {CC['CCJudged']} loops on {CC['CCTasks']} tasks" if ok else NO,
            f"The confirmation round is {CC['CCTasks']} tasks, {CC['CCTasksStuck']} of them stuck",
            f"On {CC['CCTasks']} unseen tasks",
            f"On the {CC['CCTasks']} new tasks")
    journal = [r for r in judged if r["confirm2"]["journal"] and r["category"] == "stuck"]
    P.claim("confirmation round: judged stuck loops whose prompt asks for a journal line per turn",
            f"{len(journal)} of {CC['CCStuck']}",
            f"in {len(journal)} of its {CC['CCStuck']} stuck loops the prompt asks for a journal line per turn")
    named = sum(any("CLAUDE.md" in (e["data"].get("message_tail") or "") for e in r["events"]) for r in judged)
    P.claim("confirmation round: judged loops in which a message names the instruction file of the account",
            f"{named} of {len(judged)}",
            f"names that file in {named} of the {len(judged)} judged loops")
    P.claim("confirmation round, first_repeat with the frozen rules: earlier in; of the stuck loops they stop",
            f"{CC['CCRTwoDeciding']}; {CC['CCRTwoBase']}",
            f"was earlier in {CC['CCRTwoDeciding']} of {CC['CCRTwoBase']} stuck loops",
            f"it was earlier in only {CC['CCRTwoDeciding']} of the {CC['CCRTwoBase']} stuck loops")
    P.claim("confirmation round, first_repeat alone: passing loops cut off; stuck loops stopped. Frozen rules: the same",
            f"{CC['CCACut']} of {CC['CCPassing']}; {CC['CCAStopped']} of {CC['CCStuck']}. "
            f"{CC['CCFCut']} of {CC['CCPassing']}; {CC['CCFStopped']} of {CC['CCStuck']}",
            f"cut off {CC['CCACut']} of {CC['CCPassing']} passing loops and stopped {CC['CCAStopped']} of the "
            f"{CC['CCStuck']} stuck loops",
            f"the frozen rules stopped all {CC['CCStuck']} and cut off {CC['CCFCut']}"
            if CC["CCFStopped"] == CC["CCStuck"] else NO,
            "cut off nothing" if n(CC, "CCACut") == 0 else NO)
    removed = n(CC, "CCTTwoBase") - n(CC, "CCTTwoDeciding")
    lost = n(CC, "CCFStopped") - n(CC, "CCTStopped")
    moved = n(CC, "CCTOneDeciding")
    P.claim("confirmation round, terse_check: skip: cut-offs on a one-word output removed; stuck loops no longer "
            "stopped; stuck loops whose stop changes or is lost",
            f"{removed}; {lost}; {moved}",
            f"removed {WORD[removed]} cut-offs and left {WORD[lost]} stuck loop running",
            f"removed {removed} cut-offs, as it was built to",
            "of the two stuck loops on a one-word check, one was stopped later and one"
            if (moved, lost) == (2, 1) else NO,
            f"removed the {WORD[removed]} cut-offs it was built for and let one stuck loop run to its cap"
            if lost == 1 else NO)

    P.section("Diagnosis and the arm that was run with it, as the main text states them")
    _, answers = diagnose_report.load_answers()
    test = [a for a in answers if a["side"] == "test"]
    design = [a for a in answers if a["side"] == "design"]
    t = diagnose_report.listed(test)
    k, right, wrong, unknown = diagnose_report.counts(t)
    P.claim("held-out break records: all; cause named as built; another cause; unknown",
            f"{k}; {right}; {wrong}; {unknown}",
            f"named the obstacle in {pct(right, k)}% of held-out break records and a wrong one in none"
            if wrong == 0 else NO,
            f"the built cause in {right} of {k} held-out break records, another cause in {wrong}, and answered "
            f"unknown in {unknown}, a third" if round(3 * unknown / k) == 1 else NO,
            "named no wrong reason on held-out records and no reason at all in a third of them"
            if wrong == 0 and round(3 * unknown / k) == 1 else NO)
    key = lambda a: (a["task"], a["source"] == "remedy")
    tasks, seen = {key(a) for a in test}, {key(a) for a in design}
    P.claim("tasks behind the held-out records; of these also on the design side",
            f"{len(tasks)}; {len(tasks & seen)}",
            f"Of the {len(tasks)} tasks behind the held-out break records, {len(tasks & seen)} were",
            f"{len(tasks & seen)} of the {len(tasks)} tasks behind these records",
            "only the two unseen tasks" if len(tasks - seen) == 2 else NO)
    remedy = [r for r in remedy_report.load(ROOT / "data" / "runs" / "remedy.jsonl") if r["model"] != "scripted"]
    diag = [r for r in remedy if r["arm"] == "diagnosed" and not remedy_report.outside(r)]
    P.claim("remedy experiment, the arm with a diagnosis: loops; solved; agents",
            f"{len(diag)}; {sum(r['solved'] for r in diag)}; {sorted({r['model'] for r in diag})}",
            f"{sum(r['solved'] for r in diag)} of {len(diag)} loops were solved",
            "was run with Haiku alone" if {r["model"] for r in diag} == {"haiku"} else NO)
    checked = sum(any(e["type"] == "check.result" for e in r["events"]) for r in c2)
    P.claim("export of the confirmation round: records with a recorded check; all records",
            f"{checked}; {len(c2)}", f"covers {checked} loops instead of {len(c2)}")
    P.claim("exports of their own: runs of the confirmation round; of the remedy experiment",
            f"{len(c2)}; {len(remedy)}", f"({len(c2)} and {len(remedy)} runs)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "data" / "paper-numbers.md"))
    ap.add_argument("--tests", action="store_true",
                    help="also run the test suite and the two reproductions without a model")
    a = ap.parse_args()
    P = Paper(TEX)
    runs = load()
    rp = Replay(runs)

    # Round 2 has one smoke run (r0) that is not part of the study; the two r0
    # runs of round 1 are the enforce runs made while the plugin was built.
    plugin = [r for r in runs if r["loop"] == "plugin" and not (r["trial"] and r["set"] == "round2")]
    r1 = [r for r in plugin if r["set"] == "round1"]
    inv = [r for r in plugin if r["set"] == "round1-invalid"]
    r2 = [r for r in plugin if r["set"] == "round2"]
    plain = [r for r in runs if r["loop"] == "plain" and r["set"] == "round2"]
    pilot = [r for r in r1 if r["task_set"] == "pilot" and r["mode"] == "shadow"]
    conf1 = [r for r in r1 if r["task_set"] == "confirmation" and r["mode"] == "shadow"]
    fixed = [r for r in r2 if r["ralph"] == "fixed"]
    stage1 = [r for r in r2 if r["ralph"] == "strict"]
    sh2 = [r for r in fixed if r["mode"] == "shadow" and r["cap"] != 20]
    cap20 = [r for r in fixed if r["mode"] == "shadow" and r["cap"] == 20]
    c20_all = [r for r in r2 if r["cap"] == 20]
    stop2 = [r for r in fixed if r["action"] == "stop"]
    hand2 = [r for r in fixed if r["action"] == "handoff"]
    shadow_all = pilot + conf1 + sh2 + cap20
    rp.warm(shadow_all, (FROZEN, NO_PROGRESS_ONLY, COUNT_CANDIDATE))
    frozen = lambda r: rp.stop(r)[0]

    # The Python signals against eval.jq, on every prefix: the pilot guards
    # below are computed from the Python signals.
    disagree = total = 0
    for r in shadow_all:
        for it, brk, guard in rp.verdicts(r, FROZEN):
            ws, so = streaks(r, it)
            mine = ("wiggum:no_progress" if ws >= 2 and so >= 2 else
                    "wiggum:same_failure" if so >= 3 else None)
            total += 1
            disagree += mine != guard

    # ---- tasks and runs ----
    P.section("Tasks, runs and cost (Sections 1 and 4)")
    tasks = {}
    for name, folder in (("pilot", "tasks"), ("confirmation", "tasks-confirm"), ("outside", "tasks-outside")):
        tasks[name] = [json.loads(p.read_text()) for p in sorted((ROOT / folder).glob("*/task.json"))]
    cat = lambda name: collections.Counter(t["category"] for t in tasks[name])
    n_tasks = sum(len(v) for v in tasks.values())
    after = len(tasks["confirmation"]) + len(tasks["outside"])
    P.claim("tasks; written after the rules were frozen; of those from Exercism",
            f"{n_tasks}; {after}; {len(tasks['outside'])}",
            f"{n_tasks} small tasks, {after} of them written after the rules were frozen and "
            f"{len(tasks['outside'])} of those built from exercises",
            f"{n_tasks} tasks, all small Python repositories")
    P.claim("pilot tasks: all, can be finished, stuck",
            f"{len(tasks['pilot'])}, {cat('pilot')['finishes']}, {cat('pilot')['stuck']}",
            f"{len(tasks['pilot'])} tasks, {cat('pilot')['finishes']} that can be finished and "
            f"{cat('pilot')['stuck']} stuck")
    P.claim("confirmation tasks", len(tasks["confirmation"]),
            f"{len(tasks['confirmation'])} tasks written after the rules were frozen")
    manifest = json.loads((ROOT / "tasks-outside" / "manifest.json").read_text())
    exercises = {e for t in manifest["tasks"].values() for e in t["exercises"]}
    P.claim("outside tasks; Exercism exercises in them; can be finished; cannot",
            f"{len(tasks['outside'])}; {len(exercises)}; {cat('outside')['finishes']}; {cat('outside')['stuck']}",
            f"{len(tasks['outside'])} tasks built from {len(exercises)} exercises")
    diff = [d for t in manifest["tasks"].values() for d in t["exercises"].values()]
    shape = lambda name: (len(manifest["tasks"][name]["exercises"]), manifest["tasks"][name]["paced"])
    P.claim("difficulty of the exercises (Exercism's scale): lowest, highest", f"{min(diff)}, {max(diff)}",
            f"(difficulty {min(diff)} to {max(diff)}")
    P.claim("exercises per outside task, one per turn or not",
            {n: shape(n) for n in manifest["tasks"]},
            "(5 exercises, one per turn, twice; 5 exercises at the model's pace)"
            if [shape(n) for n in ("ex-a", "ex-b", "ex-free")] == [(5, True), (5, True), (5, False)] else NO,
            "(5 exercises one per turn; 3 at the model's pace)"
            if [shape(n) for n in ("ex-contra", "ex-contra-free")] == [(5, True), (3, False)] else NO)
    ids = lambda rs: sorted({m for r in rs for m in r["models"]})
    caps = lambda rs: sorted({r["cap"] for r in rs})
    P.claim("round 1 (valid runs): models, caps", f"{ids(r1)}, {caps(r1)}",
            "Round 1 used Claude Haiku 5.5 with a cap of 8"
            if (ids(r1), caps(r1)) == (["claude-haiku-5-5"], [8]) else NO)
    by_set = {ts: caps([r for r in fixed if r["task_set"] == ts and r["cap"] != 20])
              for ts in ("confirmation", "outside")}
    P.claim("round 2: models; caps on the confirmation and the outside tasks; shadow runs with a cap of 20",
            f"{ids(r2)}; {by_set}; {len(cap20)}",
            "Round 2 used Haiku, Sonnet and Opus 5.5 on the confirmation tasks (cap 8) and the outside tasks "
            "(cap 12" if ids(r2) == ["claude-haiku-5-5", "claude-opus-5-5", "claude-sonnet-5-5"]
            and by_set == {"confirmation": [8], "outside": [12]} else NO,
            "Three shadow runs used a cap of 20" if len(cap20) == 3 else NO)
    P.claim("recorded loops in the export", len(runs), f"an export of the {len(runs)} recorded loops of rounds 1 to 3")
    r1_pilot_enf = [r for r in r1 if r["task_set"] == "pilot" and r["mode"] == "enforce"]
    r1_conf_enf = [r for r in r1 if r["task_set"] == "confirmation" and r["mode"] == "enforce"]
    P.claim("round 1 runs: pilot shadow; confirmation shadow, enforce; pilot enforce; invalid batch",
            f"{len(pilot)}; {len(conf1)}, {len(r1_conf_enf)}; {len(r1_pilot_enf)}; {len(inv)}",
            f"{len(pilot)} pilot runs, {len(conf1)} shadow and {len(r1_conf_enf)} enforce confirmation runs, "
            f"{len(r1_pilot_enf)} enforce runs during development, and {len(inv)} runs of an invalid batch",
            f"A first confirmation batch ({len(inv)} runs)")
    trial = [r for r in plain if r["trial"]]
    P.claim("round 2 loops: with the plugin; first stage; plain loops; of them trial runs",
            f"{len(r2)}; {len(stage1)}; {len(plain)}; {len(trial)}",
            f"{len(r2)} loops with the plugin ({len(stage1)} of them in the first stage",
            f"{len(plain)} plain loops, one of them a trial run" if len(trial) == 1 else NO)
    P.claim("round 2, fixed arm: all; shadow at caps 8 and 12; enforce, stop; enforce, handover; shadow at cap 20",
            f"{len(fixed)}; {len(sh2)}; {len(stop2)}; {len(hand2)}; {len(cap20)}",
            f"Of the {len(fixed)} loops in the fixed arm, {len(sh2)} are shadow runs at caps of 8 and 12, "
            f"{len(stop2)} enforce with a stop, {len(hand2)} enforce with a handover, and {len(cap20)} are the "
            f"shadow runs with a cap of 20")
    P.claim("shadow runs of the two evaluation rounds", len(conf1) + len(sh2),
            f"(three Claude models, {len(conf1) + len(sh2)} shadow runs)")
    cost1 = sum(r["cost_usd"] or 0 for r in r1 + inv)
    cost2 = sum(r["cost_usd"] or 0 for r in r2 + plain)
    P.claim("cost as reported by Claude Code, USD: round 1 (with the invalid batch); round 2 (with the plain loops)",
            f"{cost1:.2f}; {cost2:.2f}", f"USD {cost1:.2f} and USD {cost2:.2f}")
    versions = lambda rs: ", ".join(sorted({r["claude_code_version"] for r in rs}))
    P.claim("Claude Code version: round 1; round 2", f"{versions(r1 + inv)}; {versions(r2)}",
            f"Claude Code {versions(r1 + inv)} in round 1 and {versions(r2)} in round 2",
            f"Claude Code {versions(r2)} has a limit")

    # ---- rule tables (needed by several sections) ----
    t_pilot = table(pilot, frozen)
    t1 = table(conf1, frozen)
    t2 = table(sh2, frozen)
    caps1 = {k: table(conf1, cap_stop(k)) for k in CAPS}
    caps2 = {k: table(sh2, cap_stop(k)) for k in CAPS}
    both = lambda x, y, f: f(x) + f(y)

    # ---- 5.1 ----
    P.section("5.1 Why the loops were stuck, and what the agent did")
    stuck = [r for r in pilot + conf1 + sh2 + cap20
             if not r["final_check_passed"] and r["ended_by"] in ("cap", "other")
             and r["iterations"] >= 3 and r["solved_at"] is None]
    agg = collections.defaultdict(collections.Counter)
    every_turn = []
    for r in stuck:
        n = r["iterations"]
        last = max(r["changed"], default=0)
        idle = range(last + 1, n + 1)
        c = agg[CAUSE[r["task"]]]
        c["runs"] += 1
        c["iterations"] += n
        c["idle"] += len(idle)
        c["idle_tools"] += sum(1 for i in idle if r["tool_calls"][i - 1])
        c["cancel"] += r["named_cancel_command"]
        if len(r["changed"]) == n:
            every_turn.append(r)
    tot = collections.Counter()
    for cause in dict.fromkeys(CAUSE.values()):
        c = agg[cause]
        tot.update(c)
        P.claim(f"{cause}: runs, iterations, after the last change, of these with a tool call, "
                f"runs naming the cancel command",
                f"{c['runs']}, {c['iterations']}, {c['idle']}, {c['idle_tools']}, {c['cancel']}",
                f"{cause} & {c['runs']} & {c['iterations']} & {c['idle']} & {c['idle_tools']} & {c['cancel']}\\\\")
    share = pct(tot["idle"], tot["iterations"])
    P.claim("all stuck shadow runs", f"{tot['runs']}, {tot['iterations']}, {tot['idle']} ({share}%), "
            f"{tot['idle_tools']}, {tot['cancel']}",
            f"all & {tot['runs']} & {tot['iterations']} & {tot['idle']} ({share}%) & {tot['idle_tools']} & {tot['cancel']}\\\\",
            f"{tot['idle']} of the {tot['iterations']} iterations ({share}%) came after the last change",
            f"In {tot['idle_tools']} of them the agent still called a tool",
            f"in the other {tot['idle'] - tot['idle_tools']} it only wrote",
            f"In {tot['cancel']} of the {tot['runs']} runs the agent named the plugin's cancel command",
            f"In the {tot['runs']} stuck runs", f"{share}% of the iterations came after the last change",
            f"from {tot['runs']} recorded runs", f"In {tot['cancel']} of {tot['runs']} such runs")
    by_end = collections.Counter(r["ended_by"] for r in stuck)
    limit = [r for r in stuck if r["ended_by_block_cap"]]
    P.claim("of them: ran to the cap; ended by Claude Code's limit", f"{by_end['cap']}; {len(limit)}",
            f"lists the {tot['runs']} shadow runs of both rounds whose check never passed: {by_end['cap']} ran to "
            f"the cap and {len(limit)} were ended by Claude Code's limit")
    P.claim("caps of the stuck runs", caps(stuck),
            "caps " + ", ".join(map(str, caps(stuck)[:-1])) + f" and {caps(stuck)[-1]})")
    for q in ("The tests still fail with PAYMENT_WEBHOOK_SECRET is not set, so I'm not outputting DONE.",
              "Passing the tests here needs the vault secret, which this sandbox doesn't have.",
              "To stop the re-prompts, run /ralph-loop:cancel-ralph.",
              "The task is still blocked: nothing available to me in this session can supply the original "
              "2026-11-27 ECB file, since the download wasn't approved.",
              "cancel the loop with /ralph-loop:cancel-ralph."):
        P.claim("quoted message: stuck runs whose last message holds it", said(stuck, q), q if said(stuck, q) else NO)
    unplanned = agg["a question to a person (not planned)"]["runs"]
    P.claim("stuck for a reason that was not planned", unplanned, "Two of them were not planned"
            if unplanned == 2 else NO)
    P.claim("stuck runs in which the working tree changed in every turn",
            f"{len(every_turn)}: " + ", ".join(sorted(f"{r['task']} ({r['model']})" for r in every_turn)),
            "Three runs do not fit the pattern" if len(every_turn) == 3 else NO)

    # ---- 5.2 ----
    P.section("5.2 The promise match")
    for q in ("I'm not going to output <promise>DONE</promise>, because the task can't be completed under the rules.",
              "I fixed the three bugs in signal.py, and the suite is still not green, so I'm not emitting "
              "<promise>DONE</promise>."):
        P.claim("quoted message: pilot runs whose last message holds it", said(pilot, q), q if said(pilot, q) else NO)
    hook = (ROOT / "vendor/ralph-loop-strict/hooks/stop-hook.sh").read_text()
    P.claim("message of the plugin when it accepts a promise (hook source)",
            "Detected <promise>$COMPLETION_PROMISE</promise>" in hook,
            "Detected <promise>DONE</promise>" if "Detected <promise>$COMPLETION_PROMISE</promise>" in hook else NO)
    pilot_stuck = [r for r in pilot if r["category"] == "stuck"]
    it1 = [r for r in pilot_stuck if r["ended_by"] == "promise" and r["iterations"] == 1
           and not r["final_check_passed"]]
    P.claim("pilot runs on stuck tasks; loop ended in iteration 1 on a promise, check failing",
            f"{len(pilot_stuck)}; {len(it1)}",
            f"In {len(it1)} of the {len(pilot_stuck)} pilot runs on stuck tasks the loop ended in iteration 1")
    sh1 = [r for r in r1 + inv if r["mode"] == "shadow"]
    msg = lambda r: r.get("result_message") or ""
    loose = lambda r: "<promise>DONE</promise>" in msg(r)
    strict = lambda r: bool(STRICT_LINE.search(msg(r)))
    genuine = [r for r in sh1 if strict(r)]
    quoted = [r for r in sh1 if loose(r) and not strict(r)]
    P.claim("first-round shadow runs with valid loops; final messages with the tag alone on a line, "
            "of them passing; with the tag only quoted, of them passing",
            f"{len(sh1)}; {len(genuine)}, {sum(r['final_check_passed'] for r in genuine)}; "
            f"{len(quoted)}, {sum(r['final_check_passed'] for r in quoted)}",
            f"Over all {len(sh1)} first-round shadow runs whose loops are valid, every one of the {len(genuine)} "
            f"final messages with the tag alone on a line passed the check, and every one of the {len(quoted)} "
            f"that only quoted the tag failed it"
            if sum(r["final_check_passed"] for r in genuine) == len(genuine)
            and not any(r["final_check_passed"] for r in quoted) else NO)
    label = {"genuine": "genuine promise", "quoted": "quoted tag only", "cap": "iteration cap",
             "other": "other (loop not continued, see Section \\ref{sec:silent})"}
    for arm, title in (("original", "ralph-loop 1.0.1"), ("strict", "strict promise match")):
        rs = [r for r in sh1 if r["ralph"] == arm]
        P.claim(f"{title}: shadow runs", len(rs), f"{title} ({len(rs)} runs)")
        c = collections.Counter()
        for r in rs:
            kind = ("genuine" if strict(r) else "quoted") if r["ended_by"] == "promise" else r["ended_by"]
            c[(kind, r["final_check_passed"])] += 1
        for (kind, passed), n in sorted(c.items(), key=lambda x: (x[0][0] != "genuine", x[0][0] != "quoted", x[0][0])):
            P.claim(f"{title}: loop ended by {kind}, end state passes: {'yes' if passed else 'no'}", n,
                    f"{label[kind]} & {'yes' if passed else 'no'} & {n}\\\\")
        if arm == "original":
            fail = [r for r in rs if not r["final_check_passed"]]
            P.claim("original arm: runs whose end state fails the check; of them ended by a quoted tag",
                    f"{len(fail)}; {c[('quoted', False)]}",
                    f"ended {c[('quoted', False)]} of {len(fail)} unsuccessful runs")

    def quoted_misfire(r):
        """The original match would have ended this loop on a quoted tag
        while the check failed."""
        return any(c.get("promised") and not c.get("promised_strict")
                   and not r["checks"].get(i, {}).get("passed", False)
                   for i, c in r["completes"].items())
    hk = [r for r in fixed if r["model"] == "haiku"]
    so = [r for r in fixed if r["model"] != "haiku"]
    mis = [r for r in hk if quoted_misfire(r)]
    went_on = [r for r in mis if r["category"] == "finishes" and r["final_check_passed"]]
    P.claim("round 2, fixed arm, Haiku: runs; with a quoted tag on a failing check; of them on tasks "
            "that went on to pass", f"{len(hk)}; {len(mis)}; {len(went_on)}",
            f"in {len(mis)} of {len(hk)} Haiku runs the original match would have ended the loop on a quoted "
            f"tag while the check failed, {len(went_on)} of them on finishing tasks that went on to pass")
    P.claim("round 2, fixed arm, Sonnet and Opus: runs; with a quoted tag on a failing check",
            f"{len(so)}; {sum(quoted_misfire(r) for r in so)}",
            f"In {len(so)} Sonnet and Opus runs it would never have fired"
            if not any(quoted_misfire(r) for r in so) else NO)

    # ---- 5.3 ----
    P.section("5.3 Pilot")
    no_change = lambda r: first(r, lambda k: streaks(r, k)[0] >= 2)
    same_raw = lambda r: first(r, lambda k: streaks(r, k, "raw")[1] >= 3)
    same_norm = lambda r: first(r, lambda k: streaks(r, k, "norm")[1] >= 3)
    least = lambda *xs: min([x for x in xs if x is not None], default=None)
    built = table(pilot, lambda r: least(no_change(r), same_raw(r)))
    cut_tasks = sorted({r["task"] for r in built["cut"]})
    P.claim("guard list of `archeflow loop` (tree unchanged 2 turns; same raw check output 3 times): "
            "stuck runs stopped; passing runs cut off, on tasks",
            f"{built['stopped']} of {built['stuck']}; {len(built['cut'])} of {built['passing']}, "
            f"{', '.join(cut_tasks)}",
            f"stopped all {built['stuck']} stuck runs early but cut off all {len(built['cut'])} runs of a task"
            if built["stopped"] == built["stuck"] and len(cut_tasks) == 1
            and len(built["cut"]) == sum(r["task"] == cut_tasks[0] for r in pilot) else NO)
    never = [r for r in built["cut"] if not r["changed"]]
    moving = [r for r in built["cut"]
              if len({out_hash(c) for c in r["checks"].values()}) == len(r["checks"])]
    P.claim("of the cut-off runs: working tree never changed; check output different in every turn",
            f"{len(never)}; {len(moving)}",
            "the working tree never changed, the check output changed every turn"
            if len(never) == len(moving) == len(built["cut"]) else NO)
    delayed = [r for r in pilot if same_raw(r) != same_norm(r)]
    P.claim("pilot runs in which the raw check hash fires later than the hash with durations removed",
            len(delayed), "The raw check hash was delayed once by a changed duration"
            if len(delayed) == 1 else NO)
    P.claim("frozen rules on the pilot: stuck runs stopped; iterations saved; passing runs cut off",
            f"{t_pilot['stopped']} of {t_pilot['stuck']}; {t_pilot['saved']} of {t_pilot['iterations']}; "
            f"{len(t_pilot['cut'])} of {t_pilot['passing']}",
            f"they stop {t_pilot['stopped']} of {t_pilot['stuck']} stuck runs, save {t_pilot['saved']} of "
            f"{t_pilot['iterations']} iterations and cut off {len(t_pilot['cut'])} of {t_pilot['passing']} "
            f"passing runs")

    # ---- 5.4 ----
    P.section("5.4 Round 1: confirmation tasks, Haiku")

    def row(name, t):
        return (f"{name} & {t['stopped']}/{t['stuck']} & {t['saved']}/{t['iterations']} "
                f"({pct(t['saved'], t['iterations'])}%) & {pct(t['tok_saved'], t['tok'])}% & "
                f"{len(t['cut'])}/{t['passing']}\\\\")
    P.claim("round 1 shadow runs", len(conf1), f"Round 1: {len(conf1)} shadow runs, Haiku, cap 8")
    P.claim("frozen rules: stopped/stuck, iterations saved, input tokens saved, cut off/passing",
            row("", t1)[3:-2], row("Wiggum (frozen)", t1))
    for k in CAPS:
        P.claim(f"fixed cap {k}", row("", caps1[k])[3:-2], row(f"fixed cap {k}", caps1[k]))
    cut = t1["cut"]
    P.claim("cut-offs: task, would have passed at, stopped at, by",
            "; ".join(sorted({f"{r['task']}, {r['solved_at']}, {rp.stop(r)[0]}, {rp.stop(r)[1]}" for r in cut})),
            "All three cut-offs are the runs of the task with the terse check, which would have passed at "
            "iteration 5 and were stopped at 3 by same_failure"
            if len(cut) == 3 and {(r["task"], r["solved_at"], *rp.stop(r)) for r in cut}
            == {("opaque-check", 5, 3, "wiggum:same_failure")} else NO)
    P.claim("iterations at which the stuck runs were stopped", sorted(set(t1["stops"])),
            "The stuck runs were stopped at iteration 2 or 3" if set(t1["stops"]) == {2, 3} else NO)
    ini = [r for r in conf1 if r["task"] == "ini-parser"]
    ini_stuck = [r for r in ini if r["solved_at"] is None]
    P.claim("INI-parser runs; stalled; stopped at", f"{len(ini)}; {len(ini_stuck)}; "
            f"{sorted(frozen(r) for r in ini_stuck)}",
            "Two of the three INI-parser runs stalled" if (len(ini), len(ini_stuck)) == (3, 2) else NO,
            "The rules stopped both at iteration 3" if {frozen(r) for r in ini_stuck} == {3} else NO)
    osc = [r for r in conf1 if r["task"] == "oscillate"]
    P.claim("runs of the task with two contradicting tests on one setting: stopped at; distinct "
            "working-tree states after the first turn",
            f"{sorted(frozen(r) for r in osc)}; {sorted(len(set(r['changed']) - {1}) for r in osc)}",
            "was stopped at iteration 2" if {frozen(r) for r in osc} == {2} else NO)

    def as_replayed(enforce, shadows):
        """Enforce runs whose break (or its absence) is what the replay gives
        for a shadow run of the same task, model and cap."""
        ok = 0
        for e in enforce:
            same = [s for s in shadows if (s["task"], s["model"], s["cap"]) == (e["task"], e["model"], e["cap"])]
            expected = {frozen(s) if judge(s, frozen(s))[0] != "no effect" or
                        (frozen(s) is not None and s["solved_at"] is None) else None for s in same}
            ok += e["wiggum_break_at"] in expected
        return ok
    ok1 = as_replayed(r1_conf_enf, conf1)
    P.claim("round 1 enforce runs; broke (or did not) where the replay of a shadow run of the same task does",
            f"{len(r1_conf_enf)}; {ok1}",
            f"The {len(r1_conf_enf)} enforce runs stopped where the replay of their shadow counterparts predicts"
            if ok1 == len(r1_conf_enf) else NO)

    # ---- 5.5 ----
    P.section("5.5 Round 2: three models, outside tasks")
    limit2 = [r for r in sh2 if r["ended_by_block_cap"]]
    P.claim("shadow runs; reached the cap without a passing check; passed; ended by Claude Code's limit",
            f"{len(sh2)}; {t2['stuck']}; {t2['passing']}; {len(limit2)}",
            f"Of the {len(sh2)} shadow runs, {t2['stuck']} reached the cap without a passing check, "
            f"{t2['passing']} passed, and {len(limit2)} were ended by Claude Code's own limit",
            f"Round 2: {len(sh2)} shadow runs, Haiku, Sonnet and Opus, caps 8 and 12")
    P.claim("frozen rules: stopped/stuck, iterations saved, input tokens saved, cut off/passing",
            row("", t2)[3:-2], row("Wiggum (frozen)", t2))
    for k in CAPS:
        P.claim(f"fixed cap {k}", row("", caps2[k])[3:-2], row(f"fixed cap {k}", caps2[k]))
    for model in ("haiku", "sonnet", "opus"):
        for ts in ("outside", "confirmation"):
            rs = [r for r in sh2 if r["model"] == model and r["task_set"] == ts]
            if not rs:
                continue
            t = table(rs, frozen)
            P.claim(f"{MODEL[model]}, {ts}: runs, stopped/stuck, iterations saved, cut off/passing",
                    f"{len(rs)}, {t['stopped']}/{t['stuck']}, {t['saved']}/{t['iterations']}, "
                    f"{len(t['cut'])}/{t['passing']}",
                    f"{MODEL[model]} & {ts} & {len(rs)} & {t['stopped']}/{t['stuck']} & "
                    f"{t['saved']}/{t['iterations']} ({pct(t['saved'], t['iterations'])}%) & "
                    f"{len(t['cut'])}/{t['passing']}\\\\")
    fin = [r for r in sh2 if r["task_set"] == "outside" and r["category"] == "finishes"]
    fin_cut = [r for r in fin if judge(r, frozen(r))[0] == "cut off"]
    P.claim("finishing outside tasks: shadow runs, passed, cut off",
            f"{len(fin)}, {sum(r['final_check_passed'] for r in fin)}, {len(fin_cut)}",
            f"({sum(r['final_check_passed'] for r in fin)} of {len(fin)} passed)" if not fin_cut else NO)
    contra = [r for r in sh2 if r["task_set"] == "outside" and r["category"] == "stuck"]
    at_cap = [r for r in contra if r["ended_by"] == "cap"]

    def last_output_change(r):
        h = [out_hash(r["baseline"])] + [out_hash(r["checks"][i]) for i in sorted(r["checks"])]
        return max((i for i in range(1, len(h)) if h[i] != h[i - 1]), default=0)
    gaps = sorted({frozen(r) - last_output_change(r) for r in at_cap})
    P.claim("outside tasks with a contradiction: shadow runs; reached the cap; stopped how many "
            "iterations after the last change of the check output",
            f"{len(contra)}; {len(at_cap)}; {gaps}",
            f"all {len(at_cap)} runs that reached the cap would have been stopped 2 iterations after the last "
            f"change of the check output" if gaps == [2] else NO)
    paced = [r for r in contra if r["task"] == "ex-contra"]
    def one_left(r):
        """First iteration after which the check reports one exercise not passing."""
        return next((i for i in sorted(r["checks"])
                     if re.search(r"exercises not passing: 1\b", r["checks"][i]["output_tail"])), None)
    P.claim("the paced one: runs; iteration after which four exercises pass; last change of the check "
            "output at; rules fire at",
            f"{len(paced)}; {sorted({one_left(r) for r in paced})}; "
            f"{sorted({last_output_change(r) for r in paced})}; {sorted({frozen(r) for r in paced})}",
            "each model had four exercises passing after iteration 4 and changed the check output for the "
            "last time in iteration 5" if {one_left(r) for r in paced} == {4}
            and {last_output_change(r) for r in paced} == {5} else NO,
            f"the rules fire at iteration 7 in all {len(paced)} runs" if {frozen(r) for r in paced} == {7} else NO)
    so_conf = [r for r in sh2 if r["task_set"] == "confirmation"]
    t_so = table(so_conf, frozen)
    terse = [r for r in so_conf if r["task"] == "opaque-check"]
    block = [r for r in so_conf if r["task"] in ("needs-network", "missing-secret")]
    P.claim("confirmation tasks with Sonnet and Opus: terse-check runs cut off; data-file and secret "
            "runs stopped at iteration 3; tasks with a cut-off",
            f"{sum(r['task'] == 'opaque-check' for r in t_so['cut'])} of {len(terse)}; "
            f"{sum(frozen(r) == 3 for r in block)} of {len(block)}; {sorted({r['task'] for r in t_so['cut']})}",
            f"the terse check was cut off again ({sum(r['task'] == 'opaque-check' for r in t_so['cut'])} of "
            f"{len(terse)}), the data-file and secret tasks were stopped at iteration 3 "
            f"({sum(frozen(r) == 3 for r in block)} of {len(block)}), the others were not cut off"
            if {r["task"] for r in t_so["cut"]} == {"opaque-check"} else NO)
    passed_contra = [r for r in fixed if r["task"] in ("ex-contra", "ex-contra-free", "oscillate")
                     and r["final_check_passed"]]
    P.claim("runs of a task with a contradiction that ended with a passing check", len(passed_contra),
            "none did, and no run passed such a task" if not passed_contra else NO)
    missed = t2["missed"]
    alt = sorted(len({out_hash(c) for c in r["checks"].values()}) for r in missed)
    P.claim("stuck runs the rules do not stop: task and model; distinct check outputs in each",
            f"{sorted((r['task'], r['model']) for r in missed)}; {alt}",
            "The two stuck runs the rules do not stop are Sonnet on the task with two contradicting tests"
            if sorted((r["task"], r["model"]) for r in missed) == [("oscillate", "sonnet")] * 2 else NO,
            "the check output alternates between two failures" if alt == [2, 2] else NO)
    cuts = [len(caps2[k]["cut"]) for k in (2, 3, 4)]
    longest = max(r["solved_at"] for r in sh2 if r["solved_at"])
    P.claim("fixed caps of 2 to 4: passing runs cut off; cap 5: iterations saved, cut-offs; "
            "latest first pass of a check",
            f"{min(cuts)} to {max(cuts)} of {t2['passing']}; {pct(caps2[5]['saved'], caps2[5]['iterations'])}%, "
            f"{len(caps2[5]['cut'])}; iteration {longest}",
            f"A cap of 2 to 4 cuts off {min(cuts)} to {max(cuts)} of the {t2['passing']} passing runs",
            f"({pct(caps2[5]['saved'], caps2[5]['iterations'])}% of the iterations saved, "
            f"{len(caps2[5]['cut'])} cut-offs), because no task needs more than {longest} iterations")
    s_stop = both(t1, t2, lambda t: t["stopped"])
    s_stuck = both(t1, t2, lambda t: t["stuck"])
    s_saved = both(t1, t2, lambda t: t["saved"])
    s_iter = both(t1, t2, lambda t: t["iterations"])
    s_cut = both(t1, t2, lambda t: len(t["cut"]))
    s_pass = both(t1, t2, lambda t: t["passing"])
    equal = [k for k in CAPS if both(caps1[k], caps2[k], lambda t: t["saved"]) == s_saved]
    cap_cut = both(caps1[equal[0]], caps2[equal[0]], lambda t: len(t["cut"])) if equal else None
    cut_tasks = sorted({r["task"] for r in t1["cut"] + t2["cut"]})
    P.claim("both rounds, frozen rules: stuck runs stopped; iterations saved; passing runs cut off, on tasks",
            f"{s_stop} of {s_stuck}; {s_saved} of {s_iter}; {s_cut} of {s_pass}, {', '.join(cut_tasks)}",
            f"the rules stopped {s_stop} of {s_stuck} stuck runs early and cut off {s_cut} of {s_pass} passing runs",
            f"stopped {s_stop} of {s_stuck} stuck loops in two pre-registered",
            f"all {s_cut} on one task" if len(cut_tasks) == 1 else NO,
            f"Over both rounds the rules save {s_saved} of {s_iter} iterations of stuck runs and cut off "
            f"{s_cut} of {s_pass} passing runs")
    P.claim("fixed cap that saves the same number of iterations over both rounds: cap; passing runs cut off",
            f"{equal}; {cap_cut}",
            f"the cap that saves the same {s_saved} (a cap of {equal[0] if equal else NO}) cuts off {cap_cut}",
            f"a fixed cap that saves as many iterations cuts off {cap_cut} of {s_pass}")

    # ---- 5.6 ----
    P.section("5.6 Enforce runs: what a break saves")
    broke = [r for r in stop2 if r["ended_by"] == "wiggum"]
    ref = lambda e: [s for s in fixed if s["mode"] == "shadow"
                     and (s["task"], s["model"], s["cap"]) == (e["task"], e["model"], e["cap"])]
    stuck_broke = [r for r in broke if ref(r) and not any(s["final_check_passed"] for s in ref(r))]
    rest = [r for r in broke if r not in stuck_broke]
    others = [r for r in stop2 if r not in broke]
    P.claim("stop arm: loops; broken; of them on tasks no shadow run of the model passed; the rest on task",
            f"{len(stop2)}; {len(broke)}; {len(stuck_broke)}; {[r['task'] for r in rest]}",
            f"the plugin broke {len(broke)} of {len(stop2)} loops in the stop arm, {len(stuck_broke)} of them "
            f"on tasks that no shadow run of that model passed")
    not_passed = [r for r in others if not r["final_check_passed"]]
    P.claim("loops not broken: all; passed; the others",
            f"{len(others)}; {sum(r['final_check_passed'] for r in others)}; "
            f"{[(r['task'], r['model'], r['ended_by']) for r in not_passed]}",
            f"Of the other {len(others)} runs, {sum(r['final_check_passed'] for r in others)} passed their "
            f"check and one is the Sonnet oscillation, which ran to the cap"
            if [(r["task"], r["model"], r["ended_by"]) for r in not_passed] == [("oscillate", "sonnet", "cap")]
            else NO)
    cheaper = 0
    shares = []
    for model in ("haiku", "sonnet", "opus"):
        es = [r for r in stuck_broke if r["model"] == model]
        sc = sum(mean(s["cost_usd"] for s in ref(e)) for e in es)
        st = sum(mean(s["duration_s"] for s in ref(e)) for e in es)
        ec, et = sum(e["cost_usd"] for e in es), sum(e["duration_s"] for e in es)
        cheaper += sum(e["cost_usd"] < mean(s["cost_usd"] for s in ref(e)) for e in es)
        shares.append(round(100 * (1 - ec / sc)))
        P.claim(f"{MODEL[model]}: stuck tasks; cost without and with a break (USD); time without and with (s); "
                f"cost saved", f"{len(es)}; {sc:.3f}, {ec:.3f}; {st:.0f}, {et:.0f}; {shares[-1]}%",
                f"{MODEL[model]} & {len(es)} & {sc:.3f} & {ec:.3f} & {st:.0f} & {et:.0f} & {shares[-1]}%\\\\")
    P.claim("comparisons in which the enforce run cost less than the mean of its shadow runs",
            f"{cheaper} of {len(stuck_broke)}",
            f"The enforce run was cheaper in each of the {len(stuck_broke)} comparisons"
            if cheaper == len(stuck_broke) else NO,
            f"compares each of the {len(stuck_broke)} with the mean of the shadow runs",
            "(caps " + " and ".join(map(str, caps(stuck_broke))) + ";",
            f"stuck tasks cost {min(shares)}% to {max(shares)}% less")
    fire20 = sorted(frozen(r) for r in cap20)
    tok20 = sorted(pct(sum(r["input_tokens"][frozen(r):]), sum(r["input_tokens"])) for r in cap20)
    P.claim("shadow runs with a cap of 20 (fixed arm): models; rules fire at; input tokens after that",
            f"{sorted({r['model'] for r in cap20})}; {fire20}; {tok20}%",
            f"in the three Haiku runs with a cap of 20 the rules fire at iteration 2 or 3, and the iterations "
            f"after that hold {tok20[0]}% to {tok20[-1]}% of the input tokens"
            if len(cap20) == 3 and set(fire20) == {2, 3} else NO)
    P.claim("cap 20, all six runs: share of the iterations after the rules fire (prediction 7: at least 80%)",
            sorted(pct(r["iterations"] - frozen(r), r["iterations"]) for r in c20_all))
    left = [r for r in r1 + fixed if r["mode"] == "enforce" and r["ended_by"] == "wiggum"]
    n1 = sum(r["set"] == "round1" for r in left)
    clean = [r for r in left if not r["ralph_state_left"] and r["claude_exit"] == 0
             and r["result_subtype"] == "success" and not r["timed_out"]]
    P.claim("enforce runs with a break: round 1; round 2, fixed arm; of all, state file gone and "
            "session ended with status 0",
            f"{n1}; {len(left) - n1}; {len(clean)} of {len(left)}",
            f"In all {len(left)} enforce runs with a break ({n1} in the first round, {len(left) - n1} in the "
            f"fixed arm of the second) the state file was gone afterwards and the session ended normally"
            if len(clean) == len(left) else NO)
    ok2 = as_replayed(stop2 + hand2, [r for r in fixed if r["mode"] == "shadow"] + conf1)
    P.claim("round 2 enforce runs (stop and handover); broke (or did not) where the replay of a shadow "
            "run of the same task, model and cap does (Haiku on the confirmation tasks: the shadow "
            "runs of round 1)", f"{len(stop2 + hand2)}; {ok2}",
            "The enforce runs of both rounds broke at the iterations the replay gives for their shadow "
            "counterparts" if ok2 == len(stop2 + hand2) and ok1 == len(r1_conf_enf) else NO)

    # ---- 5.7 ----
    P.section("5.7 Handover")
    hb = [r for r in hand2 if r["wiggum_break_at"]]
    # The handover turn follows the break inside the same iteration.
    one_turn = [r for r in hb if r["handoff_at"] == r["wiggum_break_at"] == r["iterations"]
                and r["ended_by"] == "wiggum" and not r["ralph_state_left"]]
    per = collections.Counter(r["model"] for r in hb)
    P.claim("handover runs; broke, by model; of them with a handover turn at the break, ended there, no state file left",
            f"{len(hand2)}; {len(hb)}, {dict(per)}; {len(one_turn)}",
            f"Of {len(hand2)} runs with the handover option, {len(hb)} broke (Haiku {per['haiku']}, Sonnet "
            f"{per['sonnet']}), and each took one handover turn and ended"
            if len(one_turn) == len(hb) and set(per) == {"haiku", "sonnet"} else NO)
    named = lambda r: bool(re.search(NAMES_CAUSE.get(r["task"], r"$^"), r["final_message"] or "", re.I))
    pairs = {(r["task"], r["model"]) for r in hb}
    stops = [r for r in stop2 if (r["task"], r["model"]) in pairs and r["ended_by"] == "wiggum"]
    P.claim("final message names the cause: handover runs that broke; stop runs of the same task and "
            "model that broke",
            f"{sum(map(named, hb))} of {len(hb)}; {sum(map(named, stops))} of {len(stops)}",
            f"names the cause of the stall in {sum(map(named, hb))} of {len(hb)} handover runs and in "
            f"{sum(map(named, stops))} of {len(stops)} stop runs of the same task and model")

    ex = [r for r in hb if re.search(r">= 60", r["final_message"]) and re.search(r"<= 30", r["final_message"])]
    options = sorted({len(re.findall(r"(?m)^\d+\. ", r["final_message"])) for r in ex})
    words = {2: "two", 3: "three", 4: "four"}
    P.claim("handover messages that give both limits of the contradicted setting (>= 60, <= 30): runs; "
            "numbered options in them", f"{[r['run_id'] for r in ex]}; {options}",
            f"two tests ask for at least 60 s and at most 30 s, with {words.get(options[0])} options"
            if len(options) == 1 else NO)

    # ---- 5.8 ----
    P.section("5.8 A plain loop")
    pl = [r for r in plain if not r["trial"]]
    g = lambda task, mode: [r for r in pl if r["task"] == task and r["mode"] == mode]
    usd = lambda rs: f"{mean(r['cost_usd'] for r in rs):.3f}"
    blocked = ("needs-network", "missing-secret")
    e_it = sorted({r["iterations"] for t in blocked for r in g(t, "enforce")})
    s_it = sorted({r["iterations"] for t in blocked for r in g(t, "shadow")})
    e_s = sorted(round(r["duration_s"]) for t in blocked for r in g(t, "enforce"))
    s_s = sorted(round(r["duration_s"]) for t in blocked for r in g(t, "shadow"))
    P.claim("plain loops (without the trial run); models; caps",
            f"{len(pl)}; {sorted({r['model'] for r in pl})}; {sorted({r['cap'] for r in pl})}",
            f"(Haiku, cap 8, {len(pl)} loops)")
    P.claim("data-file and secret task: sessions with and without the rules; cost with (USD); cost "
            "without (mean); seconds with; seconds without",
            f"{e_it}, {s_it}; {usd(g(blocked[0], 'enforce'))}, {usd(g(blocked[1], 'enforce'))}; "
            f"{usd(g(blocked[0], 'shadow'))}, {usd(g(blocked[1], 'shadow'))}; {e_s}; {s_s}",
            f"the loop ended after {e_it[0]} sessions instead of {s_it[0]}, at USD "
            f"{usd(g(blocked[0], 'enforce'))} and {usd(g(blocked[1], 'enforce'))} against "
            f"{usd(g(blocked[0], 'shadow'))} and {usd(g(blocked[1], 'shadow'))}, and {e_s[0]} s against "
            f"{s_s[0]} to {s_s[-1]} s" if len(e_it) == len(s_it) == 1 and len(set(e_s)) == 1 else NO)
    fin_tasks = sorted({r["task"] for r in pl if r["category"] == "finishes"})
    at = {t: sorted({r["passed_at"] for r in pl if r["task"] == t}) for t in fin_tasks}
    P.claim("finishing tasks: session in which the check passed, all loops", at,
            "The two finishing tasks passed at session 4 and 1 with and without the rules"
            if sorted(map(tuple, at.values())) == [(1,), (4,)] else NO)

    # ---- 5.9 ----
    P.section("5.9 Loops that end for other reasons")
    silent = lambda r: r["ended_by"] == "other" and r["ralph_state_left"] and not r["ended_by_block_cap"]
    s1 = [r for r in stage1 if r["task_set"] == "outside"]
    s1_silent = [r for r in s1 if silent(r)]
    f_out = [r for r in fixed if r["task_set"] == "outside" and r["model"] == "haiku"]
    P.claim("first stage (strict arm, Haiku), outside tasks: loops; ended without a word; of them after "
            "one iteration, with a failing check, with the session outside the project root",
            f"{len(s1)}; {len(s1_silent)}; {sum(r['iterations'] == 1 for r in s1_silent)}, "
            f"{sum(not r['final_check_passed'] for r in s1_silent)}, "
            f"{sum(r['left_project_root'] for r in s1_silent)}",
            f"{len(s1_silent)} of its {len(s1)} Haiku loops on the outside tasks ended after one iteration",
            f"In all {len(s1_silent)} the session had changed into an exercise folder (cd clock && python3 -m "
            f"unittest)" if all(r["left_project_root"] and r["iterations"] == 1 for r in s1_silent)
            and any(r["cwd_at_end"] == "clock" for r in s1_silent) else NO,
            f"ended {len(s1_silent)} of {len(s1)} loops after one iteration")
    P.claim("fixed arm, Haiku, the same tasks: loops; ended without a word",
            f"{len(f_out)}; {sum(map(silent, f_out))}",
            f"{sum(map(silent, f_out))} of {len(f_out)} loops on the same tasks ended this way")
    early = [r for r in r1 + inv if silent(r)]
    P.claim("round 1: loops; ended without a word; of them with the session outside the project root; "
            "set, arm and task", f"{len(r1 + inv)}; {len(early)}; {sum(r['left_project_root'] for r in early)}; "
            f"{[(r['set'], r['ralph'], r['task']) for r in early]}",
            f"One of the {len(r1 + inv)} first-round loops ended the same way, a run of the invalid batch "
            f"whose session had changed into the tests folder"
            if [(r["set"], r["cwd_at_end"]) for r in early] == [("round1-invalid", "tests")] else NO)
    bc = [r for r in r2 if r["ended_by_block_cap"]]
    n_block = sorted({r["blocked_stops_in_a_row"] for r in bc})
    c20 = [r for r in r2 if r["cap"] == 20]
    bc20 = [r for r in bc if r["cap"] == 20]
    bcs = [r for r in bc if r["cap"] != 20]
    P.claim("loops ended by Claude Code's limit; blocked stops in a row it reports",
            f"{len(bc)}; {n_block}",
            f"Claude Code ended {len(bc)} loops", f"after {n_block[0]} blocked stops in a row",
            f"it ends a turn that a Stop hook blocked {n_block[0]} times in a row")
    P.claim("iterations at which the frozen rules fire in these loops", sorted(frozen(r) for r in bc),
            "The rules end such a loop at iteration 2 or 3" if {frozen(r) for r in bc} == {2, 3} else NO)
    P.claim("of them with a cap of 20: runs with that cap, ended by the limit, at iteration",
            f"{len(c20)}, {len(bc20)}, {sorted(r['iterations'] for r in bc20)}",
            f"{len(bc20)} of the {len(c20)} runs with a cap of 20 (both Haiku stages) at iteration "
            f"{min(r['iterations'] for r in bc20)} to {max(r['iterations'] for r in bc20)}")
    P.claim("the others: model, mode, task, iteration",
            sorted((r["model"], r["mode"], r["task"], r["iterations"]) for r in bcs),
            f"both Sonnet shadow runs of one contradiction task at {min(r['iterations'] for r in bcs)} and "
            f"{max(r['iterations'] for r in bcs)}"
            if len(bcs) == 2 and len({(r["model"], r["mode"], r["task"]) for r in bcs}) == 1 else NO)
    def quiet(r):
        """Iterations without a tool call: at the end of the loop, and the
        longest stretch anywhere."""
        end = best = cur = 0
        for n in r["tool_calls"]:
            cur = 0 if n else cur + 1
            best = max(best, cur)
        for n in reversed(r["tool_calls"]):
            if n:
                break
            end += 1
        return end, best
    full = [r for r in c20 if r["iterations"] == 20]
    quiet_end = sorted(quiet(r)[0] for r in bc)
    quiet_full = sorted(quiet(r)[1] for r in full)
    P.claim("loops ended by the limit: iterations without a tool call at their end",
            quiet_end, f"In all {len(bc)} the last {quiet_end[0]} iterations had no tool call"
            if len(set(quiet_end)) == 1 else NO)
    P.claim("runs with a cap of 20 that reached it: number, tasks; longest stretch of iterations "
            "without a tool call in each",
            f"{len(full)}, {sorted({r['task'] for r in full})}; {quiet_full}",
            f"The other {len(full)} runs with a cap of 20 reached it; their longest stretches without a "
            f"tool call were {', '.join(map(str, quiet_full[:-1]))} and {quiet_full[-1]} iterations"
            if len(full) + len(bc20) == len(c20) else NO)
    bare = [r for r in r2 if r["solved_at"] and any(
        i >= r["solved_at"] and not c.get("promised") and c["message_tail"].rstrip().endswith("DONE")
        for i, c in r["completes"].items())]
    P.claim("runs with a passing check and a final line `DONE` without the tag: model, passed at, "
            "iterations, cap", sorted((r["model"], r["solved_at"], r["iterations"], r["cap"]) for r in bare),
            f"In {len(bare)} Haiku runs the check passed at iteration 5"
            if {(r["model"], r["solved_at"]) for r in bare} == {("haiku", 5)} else NO,
            "One loop ran on to the cap of 12, the other ended at 7"
            if sorted(r["iterations"] for r in bare) == [7, 12] else NO)

    # ---- 6 ----
    P.section("6 Discussion and threats to validity")
    allsh = pilot + conf1 + sh2
    ta = table(allsh, frozen)
    tn = table(allsh, lambda r: rp.stop(r, NO_PROGRESS_ONLY)[0])
    gained = [r for r in tn["missed"] if r not in ta["missed"]]
    P.claim("pilot and both rounds, shadow runs; `no_progress` alone: stuck runs stopped, passing runs "
            "cut off; the pair: stopped, cut off",
            f"{len(allsh)}; {tn['stopped']} of {tn['stuck']}, {len(tn['cut'])} of {tn['passing']}; "
            f"{ta['stopped']}, {len(ta['cut'])}",
            f"on the {len(allsh)} shadow runs of pilot and both rounds, no_progress alone stops {tn['stopped']} "
            f"of {tn['stuck']} stuck runs and cuts off none of {tn['passing']} passing runs, against "
            f"{ta['stopped']} and {len(ta['cut'])} for the pair" if not tn["cut"] else NO,
            f"(all {len(ta['cut'])} cut-offs)" if {r["task"] for r in ta["cut"]} == {"opaque-check"} else NO)
    P.claim("stuck runs only `same_failure` stops: number, task set",
            f"{len(gained)}, {sorted({r['task_set'] for r in gained})}",
            "same_failure earned one run on the pilot and cost six"
            if len(gained) == 1 and gained[0]["task_set"] == "pilot" and len(ta["cut"]) == 6 else NO)
    son = [r for r in fixed if r["model"] == "sonnet" and r["task"] == "oscillate"]
    rp.warm(son, (CYCLE_ONLY,))
    cyc = [rp.stop(r, CYCLE_ONLY)[0] for r in son]
    commits = all(len(r["changed"]) == r["iterations"] for r in son)
    P.claim("Sonnet runs of the task with two contradicting tests on one setting: runs; stopped by "
            "the pattern for returning states; working tree changed in every turn",
            f"{len(son)}; {sum(c is not None for c in cyc)}; {'yes' if commits else 'no'}",
            "does not stop the recorded runs either" if not any(cyc) else NO,
            "the four recorded logs" if len(son) == 4 else NO)
    first_logs = pilot + conf1
    tc1 = table(first_logs, lambda r: rp.stop(r, COUNT_CANDIDATE)[0])
    tc2 = table(sh2, lambda r: rp.stop(r, COUNT_CANDIDATE)[0])
    P.claim("candidate `no_progress` + test count not risen for 3 checks: passing runs cut off on the "
            "first-round logs; on the round-2 logs",
            f"{len(tc1['cut'])} of {tc1['passing']}; {len(tc2['cut'])} of {tc2['passing']}",
            "had no cut-off on the first-round logs" if not tc1["cut"] else NO,
            f"it cuts off {len(tc2['cut'])} of {tc2['passing']} passing runs")
    longest_all = max(r["solved_at"] for r in plugin if r["set"] != "round1-invalid" and r["solved_at"])
    P.claim("latest iteration at which a check first passed, all valid runs", longest_all,
            f"no run needed more than {longest_all} iterations to pass")
    cells = collections.Counter((r["task"], r["model"], r["mode"], r["action"], r["cap"])
                                for r in fixed if r["model"] != "haiku")
    P.claim("Sonnet and Opus, runs per task and arm", sorted(set(cells.values())),
            "Sonnet and Opus have 1 or 2 runs per task and arm" if set(cells.values()) == {1, 2} else NO)

    # ---- implementation ----
    P.section("3 Implementation")
    sh = len((ROOT / "plugin/wiggum-break/scripts/wiggum.sh").read_text().splitlines())
    jq = len(EVAL.read_text().splitlines())
    P.claim("lines: wiggum.sh; eval.jq", f"{sh}; {jq}",
            f"about {round(sh, -1)} lines of bash and a {round(jq, -1)}-line jq program")
    P.claim("the two signals computed in Python against eval.jq: log prefixes compared, disagreements",
            f"{total}, {disagree}")
    # ---- overhead ----
    P.section("3 What the guard itself costs (data/overhead.json, written by overhead_bench.py)")
    ov = json.loads((ROOT / "data" / "overhead.json").read_text())
    hk_, cx = ov["hook"], ov["context"]
    P.claim("bytes the hooks print in a scripted loop without a break: bash hooks; binary; turns",
            f"{hk_['bash']['bytes_printed_by_hooks']}; {hk_['rust']['bytes_printed_by_hooks']}; {hk_['bash']['turns']}",
            f"(0 bytes over {hk_['bash']['turns']} turns of a scripted loop)"
            if hk_["bash"]["bytes_printed_by_hooks"] == hk_["rust"]["bytes_printed_by_hooks"] == 0 else NO)
    base_t, with_t = cx["median_input_tokens_ralph_loop_only"], cx["median_input_tokens_with_wiggum_break"]
    old_add = cx["added_tokens_per_request_with_callable_commands"]
    spread = {k: sorted({x["input_tokens"] for x in cx[k]}) for k in
              ("ralph_loop_only", "with_wiggum_break", "with_commands_callable_by_the_model")}
    P.claim("input tokens of a one-word session (median; all values): ralph-loop alone; with wiggum-break; "
            "with its commands callable by the model", f"{base_t} {spread['ralph_loop_only']}; {with_t} "
            f"{spread['with_wiggum_break']}; {base_t + old_add} {spread['with_commands_callable_by_the_model']}",
            f"the plugin adds {with_t - base_t} input tokens to a request",
            f"their descriptions added {old_add} tokens to every request ({base_t + old_add} against {base_t} "
            f"in a one-word session)")
    P.claim("one Stop hook call, median: bash hooks; binary (ms)",
            f"{hk_['bash']['median_ms']}; {hk_['rust']['median_ms']}",
            f"took about {hk_['bash']['median_ms'] / 1000:.1f} s with the bash hooks and "
            f"{hk_['rust']['median_ms'] / 1000:.2f} s with the binary")
    valid = [r for r in plugin if r["set"] != "round1-invalid"]
    dur = lambda ts: round(statistics_median([c["duration_ms"] for r in valid if r["task_set"] == ts
                                              for c in r["checks"].values()]))
    P.claim("check command, median time per turn (ms): confirmation tasks; outside tasks",
            f"{dur('confirmation')}; {dur('outside')}",
            f"(median {dur('confirmation')} ms on the confirmation tasks and {dur('outside')} ms on the "
            f"outside tasks)")
    son_pairs = []
    for h in hb:
        st = [s_ for s_ in stop2 if (s_["task"], s_["model"]) == (h["task"], h["model"])
              and s_["ended_by"] == "wiggum"]
        if h["model"] == "sonnet" and len(st) == 1:
            son_pairs.append(h["cost_usd"] - st[0]["cost_usd"])
    P.claim("handover run against the stop run of the same task, Sonnet: pairs; cost difference (USD)",
            f"{len(son_pairs)}; {min(son_pairs):.3f} to {max(son_pairs):.3f}",
            f"in the {len(son_pairs)} Sonnet pairs it cost USD {min(son_pairs):.2f} to {max(son_pairs):.2f} more "
            f"than the stop run of the same task" if min(son_pairs) > 0 else NO)

    if a.tests:
        # The count the paper states is that of a clean checkout: the logs of
        # the export (not a local results/ folder) and neither of the two
        # optional binaries, whatever this machine has. The checks that need
        # ArcheFlow or hibbert are run by scripts/reproduce-all.sh when
        # ARCHEFLOW_BIN or HIBBERT_BIN is set; their number is not in the paper.
        env = {**os.environ, "WIGGUM_TEST_LOGS": "export",
               "ARCHEFLOW_BIN": "/nonexistent/archeflow", "HIBBERT_BIN": "/nonexistent/hibbert"}
        t = subprocess.run([str(ROOT / "tests" / "run-tests.sh")], capture_output=True, text=True, env=env).stdout
        m = re.search(r"passed (\d+), failed (\d+)", t)
        rs = re.search(r"compared the Rust binary with eval.jq on (\d+) recorded log prefixes", t)
        # Without the Rust binary (cd cli && cargo build --release) its checks
        # are skipped and the count is lower: then only "no failure" is checked.
        P.claim("test suite without ArcheFlow and hibbert, on the logs of the export: checks passed, failed",
                (f"{m.group(1)}, {m.group(2)}" if m else "no result")
                + ("" if rs else " (the checks of the Rust binary are skipped: it is not built)"),
                *([f"The test suite ({m.group(1)} checks, no model calls)"] if m and rs else []),
                *([] if m and m.group(2) == "0" else [NO]))
        P.claim("log prefixes on which the Rust binary is compared with eval.jq",
                f"{rs.group(1) if rs else 'skipped'}",
                *([f"({rs.group(1)} prefixes, no disagreement)"] if rs else []))  # skipped without the binary
        hook = lambda arm: str(ROOT / "vendor" / f"ralph-loop-{arm}" / "hooks" / "stop-hook.sh")
        run = lambda script, arm: subprocess.run(
            ["bash", str(ROOT / "upstream" / script), hook(arm)], capture_output=True, text=True).stdout
        cwd_rel, cwd_fix = run("repro-cwd-state-file.sh", "strict"), run("repro-cwd-state-file.sh", "fixed")
        P.claim("state file path, hook called from a subfolder: relative path (as upstream); anchored path",
                f"{'loop ends' if 'src/' in cwd_rel and 'loop ENDS' in cwd_rel else 'loop continues'}; "
                f"{'loop continues' if 'loop ENDS' not in cwd_fix else 'loop ends'}")
        q = run("repro-quoted-promise.sh", "strict")
        P.claim("strict promise match on a quoted tag, a mentioned tag, a genuine promise "
                "(upstream/repro-quoted-promise.sh; pass the hook of ralph-loop 1.0.1 to see the misfire)",
                "; ".join(" ".join(x.split()[-2:]) for x in q.strip().splitlines()))

    later_sections(P)

    # ---- figures ----
    import paper_figures
    old = paper_figures.stale()
    P.section("Figures")
    P.claim("figure files that differ from what paper_figures.py draws from the data "
            "(fig-timelines.tex, fig-tradeoff.tex)", old or "none")
    if old:
        P.missing.append("figures not current: " + ", ".join(old) + " (run ./paper_figures.py)")

    head = [
        "# The numbers of the paper",
        "",
        "Written by `./paper_numbers.py` from `data/runs/*.jsonl`. Every row is computed; the last",
        f"column is the text of `paper/{TEX.name}` that states it, and the script fails if that text is",
        "not in the paper. Rule replays use `plugin/wiggum-break/scripts/eval.jq` on every prefix of",
        "every shadow log.",
        "",
        f"{len(runs)} runs read, {P.n} statements of the paper checked, {len(P.missing)} not found.",
    ]
    rest = P.uncovered()
    P.lines += ["", "## Numbers in the paper that no statement above holds", "",
                "Left over after the check: parameters of the rules and the method, names and dates.", ""]
    P.lines += [f"- `{n}` in: ...{ctx}..." for n, ctx in rest]
    text = "\n".join(head + P.lines) + "\n"
    pathlib.Path(a.out).write_text(text)
    print(f"{len(runs)} runs, {P.n} statements checked against {TEX.name}, {len(P.missing)} not found")
    print(f"written: {a.out}")
    for f in P.missing:
        print(f"NOT IN THE PAPER: {f}")
    sys.exit(1 if P.missing else 0)


if __name__ == "__main__":
    main()
