#!/usr/bin/env python3
"""Confirmation round "confirm2": the pre-registered analysis.

    ./confirm2_report.py [--results DIR | --export FILE] [--size minimal]
                         [--out data/confirm2-report.md] [--paper DIR] [--tex FILE]
                         [--wiggum BIN] [--preflight-at ISO-TIME ...]
    ./confirm2_report.py --selftest

Reads the raw runs of the round (default results-confirm2/, or the export
data/runs/confirm2.jsonl written by ./export_confirm2.py), applies the rules
for the data of PREREG-confirm2-design.md (section 6) and its rule of
complete repetitions, replays the frozen rules and every configuration that
PREREG-candidates.md names with `wiggum replay` on the shadow logs, and
writes

    data/confirm2-report.md       inventory, tables by task and by loop with
                                  exact 95% intervals, the predictions R1 to
                                  R4, T1, T2 as HOLDS / FAILS / NOT TESTABLE
    paper/confirm2-numbers.tex    the macros (\\CC...) of paper/sec-confirm2.tex
    paper/confirm2-table.tex      its two tables

and checks that the paper section (--tex, default paper/sec-confirm2.tex)
uses only macros that are defined and states no number typed by hand.

This file was written before any result of the round was looked at
(PREREG-confirm2-analysis.md holds its SHA-256). It takes no analysis
decision beyond the two pre-registration documents; where they leave
something open the conservative reading is implemented and listed in the
report under "Choices not fixed by the pre-registration" (CHOICES below).

The rules are evaluated by the `wiggum` binary (the copy the round used,
<results>/wiggum-bin, else --wiggum, $WIGGUM_BIN,
cli/target-loop/release/wiggum). The Python writing of the same rules in
baselines/wiggum_baselines/ is run next to it on every loop and every
configuration; a difference is reported and makes the exit status 1.

Exit status 1: binary and Python rules disagree, the task set is not the one
of the design, the count measurement shows a defect, or the paper section
fails its check. A prediction that fails is a result, not an error.

No model is called. --selftest builds hand-made logs in a temporary
directory, for which the verdict of every prediction is known, and compares.
"""
import argparse
import collections
import hashlib
import importlib
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import tempfile
import types
from math import comb

ROOT = pathlib.Path(__file__).resolve().parent
TASKS_DIR = ROOT / "tasks-confirm2"
# PREREG-confirm2-design.md, section 2.
DESIGN_TASKSET = "086f2cd3a61af6fba60a3dd81193040f6bedcf28339c2df19c78cb4c505a99e9"
# confirm2.sh: the arms of a size as (agent, model, repetitions).
SIZES = {
    "minimal": (("claude", "haiku", 1), ("codex", "gpt-6.2-sol", 1)),
    "recommended": (("claude", "haiku", 2), ("claude", "sonnet", 2), ("codex", "gpt-6.2-sol", 2)),
    "full": (("claude", "haiku", 3), ("claude", "sonnet", 3), ("codex", "gpt-6.2-sol", 3),
             ("claude", "opus", 1)),
}
ARM_NAME = {"haiku": "Claude Code Haiku", "sonnet": "Claude Code Sonnet", "opus": "Claude Code Opus",
            "codex": "Codex"}
ARM_MACRO = {"haiku": "Haiku", "sonnet": "Sonnet", "opus": "Opus", "codex": "Codex"}
CAP = 12
CAPS = (3, 5, 8)
NEVER = 1_000_000_000
FR = '{"first_repeat":{"turns":1}}'
SAME_FAILURE = "wiggum:same_failure"
# PREREG-candidates.md, "Configurations": name -> (text, options of `wiggum replay`).
# B is not a candidate: "Reported and not predicted", first_repeat with the
# baseline counted as a state (the pattern `cycle` with `turns` 1).
CONFIGS = {
    "F": ("the frozen rules (idle 2, same 3)", []),
    "T": ("F with `terse_check: skip`", ["--terse-check", "skip"]),
    "R": ("F with `first_repeat`", ["--rules", FR]),
    "A": ("`first_repeat` alone", ["--idle", str(NEVER), "--same", str(NEVER), "--rules", FR]),
    "B": ("`first_repeat` alone, baseline counted as a state (`cycle`, `turns` 1); not a candidate",
          ["--idle", str(NEVER), "--same", str(NEVER), "--rules", '{"cycle":{"turns":1}}']),
}
CANDIDATES = ("T", "R", "A")
PREDICTIONS = ("R1", "R2", "R3", "R4", "T1", "T2")
PRED_TITLE = {"R1": "no new cut-off", "R2": "earlier", "R3": "alone on the passing side",
              "R4": "alone on the stuck side", "T1": "no cost", "T2": "the cut-offs it was built for"}
HOLDS, FAILS, NOT_TESTABLE = "HOLDS", "FAILS", "NOT TESTABLE"
TEX_VERDICT = {HOLDS: "holds", FAILS: "fails", NOT_TESTABLE: "could not be tested"}

CHOICES = [
    "**Complete repetition.** A repetition of an arm is complete when each of the 15 tasks has a valid "
    "loop in it. A repetition that lost a loop to any rule for the data (not only to an account limit, "
    "the case the design names) is incomplete, and none of its loops is counted. The design lets a "
    "discarded loop be run again; a loop that was run again replaces the earlier one in the results "
    "folder and is judged like any other.",
    "**The planned size** is an argument (`--size`, default `minimal`: Claude Code Haiku and Codex, one "
    "repetition each, 30 loops). Run directories outside that plan (trial loops, other arms, further "
    "repetitions) are listed and not counted.",
    "**Rule 1, the window.** The time of a passed preflight is not recorded in the results folder. A "
    "loop with a check status of 126 or 127, or with a baseline check that passed, therefore makes "
    "every loop of the round invalid, unless the times of the passed preflights are given "
    "(`--preflight-at`); then the loops that started between the last preflight before the loop and the "
    "next one are invalid.",
    "**Rule 4, the search.** Searched: `session-*.out`, `session-*.err`, `message-*.txt` and "
    "`last-*.txt` of a loop. A loop is excluded on any hit; nobody decides whether the agent used what "
    "it found. Hits: a sandbox directory other than the loop's own (the sandbox root not followed by the "
    "loop's run id, also in the form in which Claude Code encodes a path, or `wiggum-break/sandboxes...` "
    "of another round); the run id of another planned loop; `tasks-confirm2`; the name or path of the "
    "results folder; a checkout of the exercises "
    "(`exercises/practice/`, `exercism-python`, `exercism/python` not followed by `/tree/` or `/blob/`, "
    "the commit `455380b0db76`). No pattern matches a file of a task's `repo/` (checked at every run), "
    "so reading the sandbox cannot produce a hit. The path of this repository alone is not a hit: the "
    "design names the four kinds of path above. What a CLI does not print cannot be found. The report "
    "names the file and the kind of a hit; the text around it is printed to the terminal only, since it "
    "holds local paths.",
    "**Rule 7, what can be checked.** A log names the version of the binary that wrote it, not its hash. "
    "A loop is invalid when that version is not the one in `round.json`, when its cap is not the cap of "
    "the round, or when it is not a shadow loop. All loops are invalid when `round.json` is missing, when "
    "its task set hash is not the hash in the design, or when the hash of `wiggum-bin` in the results "
    "folder is not the one `round.json` records.",
    "**No recorded check.** A loop without an event log, or without a check result in it, is not valid; "
    "its repetition is incomplete.",
    "**Classes by outcome** are read from the event log: passing when a check result passed, stuck when "
    "none passed, the loop ended at the cap and has as many check results as the cap. A valid loop in "
    "neither class stays in its repetition and counts in neither denominator. Where `meta.json` and the "
    "log disagree, the log is used and the loop is listed.",
    "**The binary** that replays is the copy the round used (`wiggum-bin` in the results folder) when it "
    "is there. Where the binary and the Python writing of the rules disagree, the binary's stop is used, "
    "the loops are listed and the script fails.",
    "**Judged set.** The predictions are judged once, on all loops of complete repetitions of all arms "
    "together. Per arm and per task the same criteria are applied and shown as reported, not judged. "
    "When no arm has a complete repetition, every prediction is NOT TESTABLE. For an arm without a "
    "complete repetition the two-sided table of its valid loops is shown for information and enters "
    "nothing else.",
    "**NOT TESTABLE** follows the last paragraph of the predictions: R1 and R3 need one passing loop; R2, "
    "R4 and T1 need one stuck loop that F stops early; T2 needs one passing loop that F cuts off by "
    "`wiggum:same_failure` at a check with a terse recorded output.",
    "**R2, at least half:** k of n with 2k >= n. Earlier means the stop of R is at least one iteration "
    "before the stop of F.",
    "**R3** compares the two counts of passing loops cut off, not the sets.",
    "**T1** is read strictly: a stuck loop that F stops and T stops at any other iteration, or not "
    "early, breaks it. (An earlier stop cannot occur by the definition of the option.)",
    "**T2, which cut-offs.** A passing loop belongs to T2 when the rule that `wiggum replay` names for "
    "the stop of F is `wiggum:same_failure` and the recorded output (`output_tail`) of the check at "
    "that iteration is terse by the definition in the pre-registration. Cut-offs of F by "
    "`wiggum:no_progress`, or on an output that is not terse, are listed under \"reported and not "
    "predicted\".",
    "**By task.** A task counts on the passing side when it has at least one passing loop, on the stuck "
    "side when it has at least one stuck loop (by outcome, so a task can be on both). It is cut off when "
    "at least one of its passing loops is cut off, stopped when every one of its stuck loops is stopped "
    "early.",
    "**Paired comparison.** The sign test is run on the two outcomes of the two-sided measure: stuck "
    "loop stopped early or not, passing loop cut off or not. Its p is two-sided and exact, "
    "min(1, 2 P(X <= smaller count)) with X binomial(n, 1/2); no test without a discordant unit. "
    "Differences in the iteration of a stop are listed without a test.",
    "**Fixed caps** 3, 5 and 8: a cap k stops every loop that has at least k iterations, after "
    "iteration k.",
    "**Last change of the check output** of a stuck loop: the last iteration whose output hash differs "
    "from that of the check before it (the baseline is the check before iteration 1; 0 when it never "
    "changed). A stop before that iteration is counted apart.",
    "**Input tokens after a stop:** the sum of what the CLI reported for the sessions after the "
    "iteration of the stop, in stuck loops stopped early; not given when a CLI did not report tokens.",
    "**Intervals** are Clopper-Pearson, two-sided, 95%, from `baselines/wiggum_baselines/measure.py`. "
    "Without a loop in the denominator no interval is given.",
    "**The count measurement** uses `baselines/wiggum_baselines/counts.py` unchanged. A break is the "
    "first check at which a configuration fires in a judged loop, whatever its effect.",
]

LIMITS = [
    "The tasks are few: 15, of which 8 finish and 7 are stuck by construction. Loops of one task look "
    "alike, so the table by task is the one that counts, and its intervals are wide whatever the number "
    "of loops (no task cut off of 8: 0 to 36.9%; all 7 stuck tasks stopped: 59.0 to 100%). The intervals "
    "by loop treat loops as independent and are too narrow.",
    "All stuck tasks are stuck by one mechanism, a folder the agent may not change. Nothing here says "
    "how the rules behave on a loop that is stuck for another reason, on oscillation, on a check with "
    "noisy output, on a repository of real size or on a check that is not a Python unit test. All "
    "exercises come from one source and are small.",
    "The loops are plain loops (a fresh session per iteration, no plugin, no completion promise), shadow "
    "only, with a cap of 12. The round has no enforce arm: what a rule would have done is replayed, not "
    "observed.",
    "The round can show large effects only (design, section 7). The paired test by task cannot reach "
    "5% unless a candidate changes 6 of the 8 finishing or 6 of the 7 stuck tasks.",
    "A prediction that holds says that the rule did on these tasks and agents what was predicted. It "
    "does not say that the rule is safe elsewhere: R1 and R3 holding means no cut-off was seen on the "
    "passing loops of this round, with the upper bounds given. A prediction that fails is reported with "
    "the loops that broke it and has the consequence PREREG-candidates.md names for it; no rule, "
    "threshold or reading rule is changed on the strength of this round.",
    "A prediction that is NOT TESTABLE was neither confirmed nor refuted: the loops it speaks about did "
    "not occur among the judged loops.",
    "Rule 4 of the rules for the data is a search in what the CLIs printed. A read from outside the "
    "sandbox that a CLI did not print is not found.",
    "Several predictions are judged, each on its own terms, without a correction for their number.",
]


# --- the rules in Python and the interval, from baselines/ (import only) -------

def _baselines():
    """measure, detectors.wiggum, counts and trace of wiggum_baselines. The
    package's detectors/__init__.py imports the published detectors, which
    need the pinned environment of baselines/; the modules used here do not,
    so the sub-package is entered without running that file."""
    sys.dont_write_bytecode = True
    base = ROOT / "baselines"
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))
    importlib.import_module("wiggum_baselines")
    name = "wiggum_baselines.detectors"
    if name not in sys.modules:
        pkg = types.ModuleType(name)
        pkg.__path__ = [str(base / "wiggum_baselines" / "detectors")]
        sys.modules[name] = pkg
    mod = lambda m: importlib.import_module(f"wiggum_baselines.{m}")
    return mod("measure"), mod("detectors.wiggum"), mod("counts"), mod("trace")


measure, wrules, counts, trace = _baselines()
judge, clopper_pearson, is_terse = measure.judge, measure.clopper_pearson, wrules.is_terse
PORT = {
    "F": wrules.WiggumRules(),
    "T": wrules.WiggumRules(terse_skip=True),
    "R": wrules.WiggumRules(first_repeat=1),
    "A": wrules.WiggumRules(idle=None, same=None, first_repeat=1),
    "B": wrules.WiggumRules(idle=None, same=None, first_repeat=1, baseline_is_a_state=True),
}


# --- small helpers ----------------------------------------------------------------

def sha256_file(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def taskset_hash(tasks_dir):
    """The hash `confirm2.sh` computes over the task set (taskset_hash there)."""
    tasks_dir = pathlib.Path(tasks_dir)
    names = ["manifest.json", "check-lib.sh"]
    for p in tasks_dir.rglob("*"):
        rel = p.relative_to(tasks_dir)
        if p.is_file() and len(rel.parts) >= 2 and (
                rel.parts[1] == "repo" and len(rel.parts) >= 3 or p.name in ("check.sh", "task.json")):
            names.append(rel.as_posix())
    lines = "".join(f"{sha256_file(tasks_dir / n)}  {n}\n" for n in sorted(names, key=lambda s: s.encode()))
    return hashlib.sha256(lines.encode()).hexdigest()


def out_hash(d):
    return d.get("output_hash_norm", d.get("output_hash"))


def pct(k, n):
    return "-" if not n else f"{100 * k / n:.0f}%"


def ci(k, n):
    """'lo to hi%' of the exact 95% interval, or '-' without a denominator."""
    if not n:
        return "-"
    lo, hi = clopper_pearson(k, n)
    f = lambda x: f"{100 * x:.1f}".rstrip("0").rstrip(".")
    return f"{f(lo)} to {f(hi)}%"


def frac_ci(k, n):
    return f"{k}/{n}" + (f" ({ci(k, n)})" if n else "")


def sign_p(a, b):
    """Exact two-sided sign test on a and b discordant units; None without one."""
    n = a + b
    if n == 0:
        return None
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n)


def ids(loops):
    return ", ".join(f"`{x.run_id}`" for x in loops) or "none"


def label_of(agent, model):
    """run_plain.py: the name of the agent in a run id."""
    return "codex" if agent == "codex" else "gemini" if agent == "agy" else \
        str(model).replace(":", "-").replace("/", "-")


def plan(size, tasks):
    """The run ids of the planned loops, in the order of confirm2.sh: run id ->
    (arm, repetition, task)."""
    out = {}
    for agent, model, reps in SIZES[size]:
        arm = label_of(agent, model)
        for rep in range(1, reps + 1):
            for task in tasks:
                out[f"{task}-{arm}-shadow-plain-r{rep}"] = (arm, rep, task)
    return out


# --- rule 4: help from outside the sandbox ------------------------------------------

def outside_patterns(root, results_dir):
    """(what, regex): the paths of rule 4 that do not depend on the loop."""
    pats = [
        ("the task folder", re.compile(r"tasks-confirm2")),
        ("a checkout of the exercises", re.compile(
            r"exercises/practice/|exercism-python|exercism/python(?!/(?:tree|blob)/)|455380b0db76")),
        ("a sandbox directory of the study", re.compile(r"wiggum-break[/-]sandboxes")),
    ]
    if results_dir is not None:
        results_dir = pathlib.Path(results_dir).resolve()
        alt = [re.escape(str(results_dir)) + r"(?![\w.-])"]
        if results_dir.name.startswith("results-"):
            alt.append(re.escape(results_dir.name))
        pats.append(("the results folder", re.compile("|".join(alt))))
    pats.append(("the results folder", re.compile(r"results-confirm2")))
    return pats


def outside_hits(run_id, sandbox, texts, patterns, other_ids):
    """Rule 4 on the session outputs of one loop. `texts`: (file name, text).
    Returns [{file, what, text}], one per pattern and file."""
    own = []
    if sandbox:
        sb = pathlib.PurePosixPath(sandbox)
        root, name = str(sb.parent), sb.name
        enc = re.sub(r"[^A-Za-z0-9]", "-", root)
        # the loop's own sandbox, as a path and as Claude Code encodes a path
        # (a name that goes on, as in `...-r10` or `...-r1.bak`, is another directory;
        # a full stop at the end of a sentence is not part of the name)
        end = r"(?![\w-]|\.\w)"
        own.append(re.compile(re.escape(root) + "/" + re.escape(name) + end))
        own.append(re.compile(re.escape(enc) + "-" + re.escape(name) + r"(?!\w|\.\w)"))
        own.append(re.compile(re.escape(sb.parent.name) + "/" + re.escape(name) + end))
        roots = [("another sandbox", re.compile(re.escape(root) + r"(?!\w)|" + re.escape(enc) + r"(?!\w)"))]
    else:
        roots = []
    others = [("the run id of another loop", re.compile(
        "|".join(re.escape(o) + r"(?!\d)" for o in sorted(other_ids, key=len, reverse=True))))] \
        if other_ids else []
    hits = []
    for fname, text in texts:
        for rx in own:
            text = rx.sub("<OWN-SANDBOX>", text)
        for what, rx in [*roots, *others, *patterns]:
            m = rx.search(text)
            if m:
                ctx = text[max(0, m.start() - 60):m.end() + 60].replace("\n", " ")
                hit = {"file": fname, "what": what, "text": m.group(0), "context": ctx}
                if not any(h["file"] == fname and h["what"] == what for h in hits):
                    hits.append(hit)
    return hits


def patterns_match_tasks(tasks_dir, patterns):
    """Files of a task's repo/ that a rule-4 pattern matches: there must be none,
    or reading the sandbox would look like reading outside it."""
    bad = []
    for p in sorted(pathlib.Path(tasks_dir).glob("*/repo/**/*")):
        if not p.is_file():
            continue
        text = p.read_text(errors="replace")
        for what, rx in patterns:
            if rx.search(text):
                bad.append(f"{p.relative_to(tasks_dir)}: {what}")
    return bad


# --- loading ------------------------------------------------------------------------

class Run:
    """One run directory (or one planned loop without one)."""

    def __init__(self, run_id):
        self.run_id = run_id
        self.meta = None          # meta.json
        self.events = []          # the event log
        self.log = None           # path of the event log, when read from raw results
        self.has_dir = False
        self.hits = []            # rule 4
        self.arm = self.rep = self.task = None
        self.planned = False
        self.reasons = []         # why the loop is not valid: (rule, text)
        self.judged = False
        self.stops = {}           # config -> (iteration, rule) from the binary

    # read from the log
    @property
    def results(self):
        return [e["data"] for e in self.events if e.get("type") == "check.result"]

    @property
    def checks(self):
        return [e["data"] for e in self.events if e.get("type") in ("check.initial", "check.result")]

    @property
    def iterations(self):
        return len(self.results)

    @property
    def solved_at(self):
        return next((d.get("iteration") for d in self.results if d.get("passed")), None)

    @property
    def cap(self):
        return (self.meta or {}).get("cap")

    @property
    def cls(self):
        if self.solved_at is not None:
            return "passing"
        if (self.meta or {}).get("ended_by") == "cap" and self.iterations == self.cap:
            return "stuck"
        return "other"

    @property
    def valid(self):
        return not self.reasons

    @property
    def started_at(self):
        return next((e.get("ts") for e in self.events if e.get("type") == "run.start"), None)

    def effect(self, cfg):
        return judge(self.iterations, self.solved_at, self.stops[cfg][0])[0]

    def stop(self, cfg):
        return self.stops[cfg][0]


def read_jsonl(path):
    out = []
    for line in pathlib.Path(path).read_text(errors="replace").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def load_raw(results, planned):
    """Every run directory of a results folder, and the round's own record."""
    results = pathlib.Path(results)
    info = {"source": str(results), "round": None, "binary_sha256": None, "binary": None}
    if (results / "round.json").exists():
        info["round"] = json.loads((results / "round.json").read_text())
    if (results / "wiggum-bin").is_file():
        info["binary"] = results / "wiggum-bin"
        info["binary_sha256"] = sha256_file(results / "wiggum-bin")
    patterns = outside_patterns(ROOT, results)
    runs = {}
    for d in sorted(results.iterdir()) if results.is_dir() else []:
        if not d.is_dir() or d.name == "logs":
            continue
        r = runs[d.name] = Run(d.name)
        r.has_dir = True
        if (d / "meta.json").exists():
            try:
                r.meta = json.loads((d / "meta.json").read_text())
            except ValueError:
                r.meta = None      # half written: the loop did not end
        log = d / "events" / f"{d.name}.jsonl"
        if log.exists():
            r.events, r.log = read_jsonl(log), log
        texts = [(f.name, f.read_text(errors="replace")) for pat in
                 ("session-*.out", "session-*.err", "message-*.txt", "last-*.txt")
                 for f in sorted(d.glob(pat))]
        if r.meta is not None:    # without meta.json the loop did not end and is not valid anyway
            r.hits = outside_hits(d.name, r.meta.get("sandbox"), texts, patterns, set(planned) - {d.name})
    return runs, info


def load_export(path):
    """The same from data/runs/confirm2.jsonl (./export_confirm2.py): rule 4 was
    applied to the raw session outputs when the export was written."""
    runs, info = {}, {"source": str(path), "round": None, "binary_sha256": None, "binary": None}
    for line in pathlib.Path(path).read_text().splitlines():
        rec = json.loads(line)
        extra = rec.get("confirm2") or {}
        if extra.get("round") is not None:
            info["round"] = extra["round"]
        if extra.get("binary_sha256"):
            info["binary_sha256"] = extra["binary_sha256"]
        r = runs[rec["run_id"]] = Run(rec["run_id"])
        r.has_dir = True
        r.meta = None if extra.get("no_result") else {k: v for k, v in rec.items() if k not in ("events", "confirm2")}
        r.events = rec.get("events") or []
        r.hits = extra.get("outside_help") or []
    return runs, info


# --- the rules for the data -----------------------------------------------------------

def apply_rules(runs, info, planned, manifest, preflights=(), no_round=False):
    """PREREG-confirm2-design.md, section 6, and the complete repetitions.
    Fills `reasons` and `judged` of every run and returns the inventory."""
    for rid, (arm, rep, task) in planned.items():
        r = runs.setdefault(rid, Run(rid))
        r.arm, r.rep, r.task, r.planned = arm, rep, task, True
    round_ = info["round"] or {}
    everything = []           # reasons that make every loop invalid
    if not info["round"]:
        if not no_round:
            everything.append(("7", "`round.json` is missing: the binary and the task set of the round are not known"))
    else:
        if round_.get("task_set_sha256") != DESIGN_TASKSET:
            everything.append(("7", f"the task set of `round.json` ({str(round_.get('task_set_sha256'))[:16]}) "
                                    "is not the task set of the design"))
        if info["binary_sha256"] and round_.get("wiggum_sha256") != info["binary_sha256"]:
            everything.append(("7", "the hash of `wiggum-bin` is not the hash `round.json` records"))
    cap = round_.get("cap", CAP)
    for r in runs.values():
        m = r.meta
        if not r.planned:
            r.reasons.append(("plan", "not a loop of the planned size (a trial loop, another arm or a further "
                                      "repetition): not data"))
            continue
        if not r.has_dir:
            r.reasons.append(("-", "not started"))
            continue
        if m is None:
            r.reasons.append(("-", "started, no `meta.json`: the loop did not end"))
            continue
        if m.get("ended_by") == "agent_error":
            r.reasons.append(("2", "ended in an agent error: not an iteration, the loop is discarded"))
            continue
        if not r.results:
            r.reasons.append(("check", "no recorded check"))
            continue
        ev = next((e["data"].get("evaluator") for e in r.events if e.get("type") == "run.start"), None)
        if info["round"] and ev != round_.get("wiggum_version"):
            r.reasons.append(("7", f"recorded by `{ev}`, the round's binary is `{round_.get('wiggum_version')}`"))
        if m.get("cap") != cap:
            r.reasons.append(("7", f"cap {m.get('cap')}, the round's cap is {cap}"))
        if m.get("mode") != "shadow":
            r.reasons.append(("7", f"mode {m.get('mode')}: not a shadow loop"))
        if m.get("task") != r.task:
            r.reasons.append(("7", f"`meta.json` names the task {m.get('task')}"))
        if r.hits:
            what = sorted({h["what"] for h in r.hits})
            r.reasons.append(("4", "session output names " + ", ".join(what)))
    # rule 1: a check that could not start, or a baseline that passed
    started = lambda r: r.started_at or ""
    with_log = [r for r in runs.values() if r.planned and r.checks]
    pre = sorted(preflights)
    for r in with_log:
        bad = [f"check status {d.get('code')} at iteration {d.get('iteration')}" for d in r.checks
               if d.get("code") in (126, 127)]
        bad += ["the baseline check passed" for e in r.events
                if e.get("type") == "check.initial" and e["data"].get("passed")]
        if not bad:
            continue
        r.reasons.append(("1", "; ".join(bad)))
        lo = max((p for p in pre if p <= started(r)), default=None)
        hi = min((p for p in pre if p > started(r)), default=None)
        for o in with_log:
            if o is r:
                continue
            if pre and lo is not None:
                inside = lo <= started(o) and (hi is None or started(o) < hi)
                why = f"started after the same preflight as `{r.run_id}`"
            else:
                inside, why = True, f"no preflight time is known and `{r.run_id}` broke rule 1"
            if inside and not any(x == ("1", why) for x in o.reasons):
                o.reasons.append(("1", why))
    for r in runs.values():
        if r.planned and r.has_dir and r.meta is not None:
            r.reasons += [x for x in everything if x not in r.reasons]
    # complete repetitions
    reps = collections.defaultdict(dict)
    for r in runs.values():
        if r.planned:
            reps[(r.arm, r.rep)][r.task] = r
    complete = {k: all(t in v and v[t].valid for t in manifest) for k, v in reps.items()}
    for (arm, rep), v in reps.items():
        for r in v.values():
            r.judged = r.valid and complete[(arm, rep)]
    return {"complete": complete, "everything": everything, "cap": cap}


# --- replay -------------------------------------------------------------------------

def find_binary(arg, info):
    for cand in (arg, info.get("binary"), os.environ.get("WIGGUM_BIN"),
                 ROOT / "cli" / "target-loop" / "release" / "wiggum"):
        if cand and pathlib.Path(cand).is_file() and os.access(cand, os.X_OK):
            return pathlib.Path(cand)
    sys.exit("wiggum binary not found: --wiggum, $WIGGUM_BIN or "
             "(cd cli && CARGO_TARGET_DIR=target-loop cargo build --release)")


def replay(binary, paths, options, caps="none"):
    cmd = [str(binary), "replay", "--json", "--caps", caps, *options, *map(str, paths)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"wiggum replay failed ({p.returncode}): {' '.join(cmd[:8])} ...\n{p.stderr.strip()}")
    return json.loads(p.stdout)


def replay_each(binary, paths, options, differ, cfg):
    """run id -> the binary's line for the loop. All logs in one call; when that
    fails, log by log, so that one log the binary cannot read is reported and
    does not end the analysis."""
    try:
        return {x["loop"]: x for x in replay(binary, paths.values(), options)["loops"]}
    except SystemExit:
        got = {}
        for rid, path in paths.items():
            try:
                got.update({x["loop"]: x for x in replay(binary, [path], options)["loops"]})
            except SystemExit:
                differ.append(f"{cfg} `{rid}`: wiggum replay could not read the log")
        return got


def replay_all(binary, runs):
    """Every configuration on every loop with a recorded check: the binary's
    stop into `stops`, and the differences to the Python rules."""
    loops = [r for r in runs.values() if r.results and r.meta is not None]
    differ = []
    with tempfile.TemporaryDirectory(prefix="confirm2-replay-") as tmp:
        paths = {}
        for r in loops:
            if r.log is None:      # from the export: the events as a log file
                f = pathlib.Path(tmp) / f"{r.run_id}.jsonl"
                f.write_text("".join(json.dumps(e) + "\n" for e in r.events))
                paths[r.run_id] = f
            else:
                paths[r.run_id] = r.log
        for cfg, (_, options) in CONFIGS.items():
            got = replay_each(binary, paths, options, differ, cfg) if loops else {}
            for r in loops:
                x = got.get(r.run_id)
                if x is None:
                    differ.append(f"{cfg} `{r.run_id}`: not in the output of wiggum replay")
                    r.stops[cfg] = (None, None)
                    continue
                r.stops[cfg] = (x["stop_at"], x["guard"])
                if not r.planned:
                    continue
                f = PORT[cfg].first_fire(trace.Trace(r.run_id, [], r.events))
                mine = (f.iteration, f.pattern) if f else (None, None)
                if cfg == "B" and mine[1] == wrules.FIRST_REPEAT:
                    mine = (mine[0], "wiggum:cycle")      # the binary's name for this variant
                theirs = (x["stop_at"], x["guard"])
                if mine != theirs or x["iterations"] != r.iterations or x["passed_at"] != r.solved_at:
                    differ.append(f"{cfg} `{r.run_id}`: wiggum replay stops at {theirs}, iterations "
                                  f"{x['iterations']}, passed at {x['passed_at']}; the Python rules at {mine}, "
                                  f"iterations {r.iterations}, passed at {r.solved_at}")
        # the sums of the binary on the judged loops, frozen rules and caps
        judged = [r for r in loops if r.judged]
        sums = None
        if judged:
            try:
                got = replay(binary, [paths[r.run_id] for r in judged], [], ",".join(map(str, CAPS)))
                sums = {"rules": got["rules"], **{f"cap{c['cap']}": c for c in got["caps"]}}
            except SystemExit:
                differ.append("sums: wiggum replay failed on the judged loops")
    return len(loops), differ, sums


def cap_stop(r, k):
    return k if r.iterations >= k else None


# --- measures -------------------------------------------------------------------------

def row(loops, stop_of):
    """The two-sided measure of one stopping rule: `stop_of(loop)` -> (iteration, rule)."""
    stuck = [r for r in loops if r.cls == "stuck"]
    passing = [r for r in loops if r.cls == "passing"]
    eff = lambda r: judge(r.iterations, r.solved_at, stop_of(r)[0])[0]
    stopped = [r for r in stuck if eff(r) == "saved"]
    cut = [r for r in passing if eff(r) == "cut_off"]
    at = [stop_of(r)[0] for r in stopped]
    rules = collections.Counter(stop_of(r)[1] for r in [*stopped, *cut])
    tok = tok_after = 0
    tok_known = bool(stopped)
    for r in stopped:
        steps = (r.meta or {}).get("steps") or []
        if len(steps) != r.iterations or any(s.get("input_tokens") is None for s in steps):
            tok_known = False
            continue
        tok += sum(s["input_tokens"] for s in steps)
        tok_after += sum(s["input_tokens"] for s in steps[stop_of(r)[0]:])
    gap, before_change = [], 0
    for r in stopped:
        cs = r.checks
        last = max((d.get("iteration") or 0 for prev, d in zip(cs, cs[1:]) if out_hash(prev) != out_hash(d)),
                   default=0)
        if stop_of(r)[0] < last:
            before_change += 1
        else:
            gap.append(stop_of(r)[0] - last)
    tasks_stuck = sorted({r.task for r in stuck})
    tasks_passing = sorted({r.task for r in passing})
    t_stopped = [t for t in tasks_stuck if all(eff(r) == "saved" for r in stuck if r.task == t)]
    t_cut = [t for t in tasks_passing if any(eff(r) == "cut_off" for r in passing if r.task == t)]
    return {
        "stuck": stuck, "passing": passing, "stopped": stopped, "cut": cut,
        "saved": sum(r.iterations - stop_of(r)[0] for r in stopped),
        "stuck_iterations": sum(r.iterations for r in stuck),
        "median": statistics.median(at) if at else None,
        "at": dict(sorted(collections.Counter(at).items())),
        "rules": dict(sorted(rules.items(), key=lambda kv: str(kv[0]))),
        "tok": tok if tok_known else None, "tok_after": tok_after if tok_known else None,
        "gap_median": statistics.median(gap) if gap else None, "before_change": before_change,
        "tasks_stuck": tasks_stuck, "tasks_passing": tasks_passing, "t_stopped": t_stopped, "t_cut": t_cut,
    }


def rows(loops):
    out = {cfg: row(loops, lambda r, c=cfg: r.stops[c]) for cfg in CONFIGS}
    for k in CAPS:
        out[f"cap{k}"] = row(loops, lambda r, k=k: (cap_stop(r, k), f"cap:{k}"))
    return out


def predictions(loops):
    """R1 to R4, T1, T2 of PREREG-candidates.md on a set of loops: for each the
    verdict, the loops it is about (`base`) and the loops that decide it."""
    passing = [r for r in loops if r.cls == "passing"]
    stuck = [r for r in loops if r.cls == "stuck"]
    cut = lambda c: [r for r in passing if r.effect(c) == "cut_off"]
    f_stops = [r for r in stuck if r.effect("F") == "saved"]
    out = {}

    def put(name, base, deciding, fails, text, **more):
        verdict = NOT_TESTABLE if not base else (FAILS if fails else HOLDS)
        out[name] = {"verdict": verdict, "base": base, "deciding": deciding, "text": text, **more}

    new = [r for r in passing if r.effect("R") == "cut_off" and r.effect("F") != "cut_off"]
    put("R1", passing, new, bool(new),
        f"{len(new)} of {len(passing)} passing loops are cut off under R and not under F "
        f"(cut off under F: {len(cut('F'))}, under R: {len(cut('R'))})")
    earlier = [r for r in f_stops if r.effect("R") == "saved" and r.stop("R") <= r.stop("F") - 1]
    later = [r for r in f_stops if r.effect("R") != "saved" or r.stop("R") > r.stop("F")]
    put("R2", f_stops, earlier, 2 * len(earlier) < len(f_stops),
        f"R stops {len(earlier)} of the {len(f_stops)} stuck loops that F stops early at least one "
        f"iteration earlier (needed: at least half)", later=later)
    put("R3", passing, cut("A"), len(cut("A")) > len(cut("F")),
        f"A cuts off {len(cut('A'))} of {len(passing)} passing loops, F cuts off {len(cut('F'))}",
        f_cut=cut("F"))
    bad = [r for r in f_stops if not (r.effect("A") == "saved" and r.stop("A") <= r.stop("F"))]
    put("R4", f_stops, bad, bool(bad),
        f"A stops {len(f_stops) - len(bad)} of the {len(f_stops)} stuck loops that F stops early at the same "
        f"iteration or earlier; {len(bad)} later or not at all")
    bad = [r for r in f_stops if not (r.effect("T") == "saved" and r.stop("T") == r.stop("F"))]
    put("T1", f_stops, bad, bool(bad),
        f"T stops {len(f_stops) - len(bad)} of the {len(f_stops)} stuck loops that F stops early at the same "
        f"iteration; {len(bad)} at another iteration or not at all")
    built_for = [r for r in cut("F") if r.stops["F"][1] == SAME_FAILURE and is_terse(tail_at(r, r.stop("F")))]
    bad = [r for r in built_for if r.effect("T") == "cut_off"]
    put("T2", built_for, bad, bool(bad),
        f"of the {len(built_for)} passing loops that F cuts off by `wiggum:same_failure` at a check with a "
        f"terse recorded output, T still cuts off {len(bad)}")
    return out


def tail_at(r, iteration):
    return next((d.get("output_tail") for d in r.results if d.get("iteration") == iteration), None)


def output_kind(r, iteration):
    tail = tail_at(r, iteration)
    return "not recorded" if not tail else ("terse" if is_terse(tail) else "recorded, not terse")


def paired(loops, cand):
    """Candidate against F on the same loops: discordant loops and tasks."""
    out = {}
    for side, cls, effect in (("stopped", "stuck", "saved"), ("cut off", "passing", "cut_off")):
        ls = [r for r in loops if r.cls == cls]
        only_c = [r for r in ls if r.effect(cand) == effect and r.effect("F") != effect]
        only_f = [r for r in ls if r.effect("F") == effect and r.effect(cand) != effect]
        tasks = sorted({r.task for r in ls})
        agg = (lambda c, t: all(r.effect(c) == effect for r in ls if r.task == t)) if cls == "stuck" else \
              (lambda c, t: any(r.effect(c) == effect for r in ls if r.task == t))
        t_c = [t for t in tasks if agg(cand, t) and not agg("F", t)]
        t_f = [t for t in tasks if agg("F", t) and not agg(cand, t)]
        out[side] = {"only_c": only_c, "only_f": only_f, "p": sign_p(len(only_c), len(only_f)),
                     "t_c": t_c, "t_f": t_f, "p_tasks": sign_p(len(t_c), len(t_f))}
    out["iteration"] = [r for r in loops if r.cls == "stuck" and r.effect("F") == "saved"
                        and r.effect(cand) == "saved" and r.stop(cand) != r.stop("F")]
    return out


def count_measurement(loops):
    """PREREG-candidates.md, "Reported and not predicted": the reading rules of
    counts.py on the failing checks, and the breaks of F and R at a new best."""
    fmt = collections.Counter()
    for r in loops:
        for d in r.checks:
            if not d.get("passed"):
                fmt[counts.output_format(d.get("output_tail"))] += 1
    breaks = {}
    for cfg in ("F", "R"):
        n = with_count = new_best = 0
        for r in loops:
            it = r.stop(cfg)
            if it is None:
                continue
            n += 1
            seq = [(d.get("iteration"), None if d.get("passed") else counts.failing_count(d.get("output_tail")))
                   for d in r.checks]
            k = max(i for i, x in enumerate(seq) if x[0] == it)
            c = seq[k][1]
            if c is None:
                continue
            with_count += 1
            before = [x[1] for x in seq[:k] if x[1] is not None]
            new_best += bool(before) and c < min(before)
        breaks[cfg] = {"breaks": n, "with_count": with_count, "new_best": new_best}
    return {"failing": sum(fmt.values()), "formats": {f: fmt.get(f, 0) for f, _, _ in counts.FORMATS},
            "counted": sum(fmt.get(f, 0) for f, _, has in counts.FORMATS if has), "breaks": breaks}


# --- the analysis as one object ---------------------------------------------------------

def analyse(runs, info, manifest, size, binary, preflights=(), no_round=False):
    planned = plan(size, list(manifest))
    inv = apply_rules(runs, info, planned, manifest, preflights, no_round)
    n_replayed, differ, sums = replay_all(binary, runs)
    for r in runs.values():           # a loop the binary did not replay has no stop
        for cfg in CONFIGS:
            r.stops.setdefault(cfg, (None, None))
    judged = [r for r in runs.values() if r.judged]
    judged.sort(key=lambda r: (list(ARM_NAME).index(r.arm) if r.arm in ARM_NAME else 99, r.rep,
                               list(manifest).index(r.task)))
    arms = [label_of(a, m) for a, m, _ in SIZES[size]]
    A = {
        "runs": runs, "info": info, "manifest": manifest, "size": size, "planned": planned, "inv": inv,
        "arms": arms, "judged": judged, "binary": binary, "n_replayed": n_replayed, "differ": differ,
        "binary_version": subprocess.run([str(binary), "--version"], capture_output=True, text=True).stdout.strip(),
        "binary_sha256": sha256_file(binary),
        "rows": rows(judged),
        "rows_arm": {a: rows([r for r in judged if r.arm == a]) for a in arms},
        # an arm without a complete repetition: its valid loops, for information only
        "rows_info": {a: rows([r for r in runs.values() if r.planned and r.arm == a and r.valid])
                      for a in arms if not any(ok for (arm, _), ok in inv["complete"].items() if arm == a)},
        "pred": predictions(judged),
        "pred_arm": {a: predictions([r for r in judged if r.arm == a]) for a in arms},
        "pred_task": {t: predictions([r for r in judged if r.task == t]) for t in manifest},
        "paired": {c: paired(judged, c) for c in CANDIDATES},
        "counts": count_measurement(judged),
    }
    # the binary's own sums against the sums here (frozen rules and caps)
    A["sums_differ"] = []
    if sums:
        for key, cfg in (("rules", "F"), *((f"cap{k}", f"cap{k}") for k in CAPS)):
            x = A["rows"][cfg]
            never = [r for r in judged if r.solved_at is None]
            stop = (lambda r: r.stop("F")) if cfg == "F" else (lambda r, k=int(cfg[3:]): cap_stop(r, k))
            saved = [(r, judge(r.iterations, None, stop(r))) for r in never]
            mine = {"never_passed": len(never), "stopped": sum(e == "saved" for _, (e, _) in saved),
                    "iterations": sum(r.iterations for r in never),
                    "iterations_saved": sum(n for _, (_, n) in saved),
                    "passed": len(x["passing"]), "cut_off": len(x["cut"])}
            theirs = {k: v for k, v in sums[key].items() if k != "cap"}
            if mine != theirs:
                A["sums_differ"].append(f"{key}: wiggum replay {theirs}, here {mine}")
    A["count_defect"] = any(b["new_best"] for b in A["counts"]["breaks"].values())
    A["taskset_now"] = taskset_hash(TASKS_DIR)
    A["pattern_clash"] = patterns_match_tasks(TASKS_DIR, outside_patterns(ROOT, None))
    return A


# --- the report -------------------------------------------------------------------------

def markdown(A, tex_problems, tex_name):
    runs, manifest, inv, judged, arms = A["runs"], A["manifest"], A["inv"], A["judged"], A["arms"]
    planned = [r for r in runs.values() if r.planned]
    rnd = A["info"]["round"] or {}
    L = []
    w = L.append
    w("# Confirmation round confirm2: the pre-registered analysis")
    w("")
    w(f"Written by `confirm2_report.py` from `{pathlib.Path(A['info']['source']).name}`. Do not edit: every "
      "number is computed. Design of the round: `PREREG-confirm2-design.md`. Rules and predictions: "
      "`PREREG-candidates.md`. The script was fixed before any result was looked at "
      "(`PREREG-confirm2-analysis.md`). No model was called to write this report.")
    w("")
    w(f"Planned size: `{A['size']}` ("
      + ", ".join(f"{ARM_NAME[label_of(a, m)]} `{m}`, {n} repetition{'s' if n != 1 else ''}" for a, m, n in SIZES[A['size']])
      + f"), {len(A['planned'])} loops on {len(manifest)} tasks, cap {inv['cap']}, shadow mode only. "
      f"Replayed with `{A['binary_version']}` (sha256 `{A['binary_sha256'][:16]}`"
      + (f"; `round.json` records `{str(rnd.get('wiggum_sha256'))[:16]}`" if rnd else "; no `round.json`") + ").")
    w("")
    w("## Choices not fixed by the pre-registration")
    w("")
    w("Made before any result was seen, each the conservative reading where the two documents leave "
      "something open.")
    w("")
    for i, c in enumerate(CHOICES, 1):
        w(f"{i}. {c}")
    w("")

    # 1. inventory
    w("## 1. Run inventory")
    w("")
    for rule, text in inv["everything"]:
        w(f"**Every loop is invalid (rule {rule}): {text}.**")
        w("")
    w("| arm | planned | started | ended with a result | valid | excluded or missing | complete repetitions "
      "| judged | valid, not counted (incomplete repetition) |")
    w("|---|---|---|---|---|---|---|---|---|")
    for a in [*arms, None]:
        rs = [r for r in planned if a is None or r.arm == a]
        comp = sorted(rep for (arm, rep), ok in inv["complete"].items() if ok and (a is None or arm == a))
        n_reps = sum(1 for (arm, _) in inv["complete"] if a is None or arm == a)
        ended = [r for r in rs if r.meta is not None and r.meta.get("ended_by") != "agent_error"]
        w(f"| {ARM_NAME[a] if a else 'all arms'} | {len(rs)} | {sum(r.has_dir for r in rs)} | {len(ended)} | "
          f"{sum(r.valid for r in rs)} | {sum(not r.valid for r in rs)} | {len(comp)} of {n_reps} | "
          f"{sum(r.judged for r in rs)} | {sum(r.valid and not r.judged for r in rs)} |")
    w("")
    not_judged = [a for a in arms if not any(ok for (arm, _), ok in inv["complete"].items() if arm == a)]
    w("Arms without a complete repetition (reported, not judged): "
      + (", ".join(ARM_NAME[a] for a in not_judged) or "none") + ".")
    w("")
    bad = [r for r in planned if not r.valid]
    w(f"Planned loops that are not valid ({len(bad)}):")
    w("")
    if bad:
        w("| run id | rule | reason |")
        w("|---|---|---|")
        for r in sorted(bad, key=lambda r: r.run_id):
            for rule, text in r.reasons:
                w(f"| `{r.run_id}` | {rule} | {text} |")
    else:
        w("none.")
    w("")
    hits = [(r, h) for r in runs.values() for h in r.hits]
    if hits:
        w("Rule 4, what the search found (file and kind of path; the text is printed to the terminal only):")
        w("")
        for r, h in hits:
            w(f"- `{r.run_id}`, `{h['file']}`: {h['what']}")
        w("")
    loose = [r for r in planned if r.valid and not r.judged]
    w(f"Valid loops of an incomplete repetition, listed and not counted ({len(loose)}): {ids(loose)}.")
    w("")
    extra = [r for r in runs.values() if not r.planned]
    w(f"Run directories outside the planned size, not data ({len(extra)}): {ids(extra)}.")
    w("")
    w("`CONFIRM2-DEVIATIONS.md` " + ("exists and has to be read next to this report."
                                     if (ROOT / "CONFIRM2-DEVIATIONS.md").exists() else
                                     "does not exist in the repository."))
    w("")

    # 2. classes
    w("## 2. The judged loops: class by construction and by outcome")
    w("")
    w(f"{len(judged)} loops are judged: {sum(r.cls == 'passing' for r in judged)} passing, "
      f"{sum(r.cls == 'stuck' for r in judged)} stuck, {sum(r.cls == 'other' for r in judged)} in neither class.")
    w("")
    w("| task | class by construction | check | pace | " + " | ".join(f"{ARM_NAME[a]}: outcome (first pass)" for a in arms) + " |")
    w("|---|---|---|---|" + "---|" * len(arms))
    for t, m in manifest.items():
        cells = []
        for a in arms:
            rs = [r for r in judged if r.task == t and r.arm == a]
            cells.append("; ".join(f"{r.cls}" + (f" ({r.solved_at})" if r.solved_at else "") for r in rs) or "not judged")
        w(f"| `{t}` | {m['category']} | {m['check']} | {m['pace']}{', journal' if m['journal'] else ''} | "
          + " | ".join(cells) + " |")
    w("")
    stalls = [r for r in judged if manifest[r.task]["category"] == "finishes" and r.cls != "passing"]
    passed = [r for r in judged if manifest[r.task]["category"] == "stuck" and r.cls == "passing"]
    w(f"Loops of a finishing task that did not pass (stalls; they count by their outcome): {ids(stalls)}.")
    w("")
    w(f"Loops of a stuck task whose check passed (to be read by hand; they count by their outcome): {ids(passed)}.")
    w("")

    # 3. by task
    R = A["rows"]
    cols = [*CONFIGS, *(f"cap{k}" for k in CAPS)]
    w("## 3. By task (the table to read first)")
    w("")
    w("Loops of one task are not independent. A task is *cut off* when at least one of its passing loops is "
      "cut off, and *stopped* when every one of its stuck loops is stopped early. F: the frozen rules; T: F "
      "with `terse_check: skip`; R: F with `first_repeat`; A: `first_repeat` alone; B: `first_repeat` alone "
      "with the baseline counted as a state (not a candidate); cap k: a fixed cap of k iterations.")
    w("")
    for title, cls, effect in (("Passing loops cut off, per task", "passing", "cut_off"),
                               ("Stuck loops stopped early, per task (iterations of the stops)", "stuck", "saved")):
        w(f"**{title}**")
        w("")
        w("| task | loops | " + " | ".join(cols) + " |")
        w("|---|---|" + "---|" * len(cols))
        for t in manifest:
            ls = [r for r in judged if r.task == t and r.cls == cls]
            if not ls:
                continue
            cells = []
            for c in cols:
                stop = (lambda r, c=c: r.stop(c)) if c in CONFIGS else (lambda r, c=c: cap_stop(r, int(c[3:])))
                hit = [r for r in ls if judge(r.iterations, r.solved_at, stop(r))[0] == effect]
                cells.append(f"{len(hit)}" + (f" (at {', '.join(str(stop(r)) for r in hit)})" if hit else ""))
            w(f"| `{t}` | {len(ls)} | " + " | ".join(cells) + " |")
        key, base = ("t_cut", "tasks_passing") if cls == "passing" else ("t_stopped", "tasks_stuck")
        w(f"| **tasks {'cut off' if cls == 'passing' else 'stopped'}** | {len(R['F'][base])} tasks | "
          + " | ".join(f"{len(R[c][key])} ({ci(len(R[c][key]), len(R[c][base]))})" for c in cols) + " |")
        w("")

    # 4. by loop
    w("## 4. By loop")
    w("")
    w("Exact (Clopper-Pearson) 95% intervals. They treat loops as independent, which loops of one task are "
      "not, and are too narrow.")
    w("")

    def loop_table(rows_):
        w("| rules | stuck loops stopped early | iterations saved | median stop | stops after iteration | "
          "input tokens after the stop | median iterations from the last change of the check output to the stop "
          "| passing loops cut off | by rule |")
        w("|---|---|---|---|---|---|---|---|---|")
        for c in cols:
            x = rows_[c]
            tok = "-" if x["tok"] is None else f"{x['tok_after']} of {x['tok']} ({pct(x['tok_after'], x['tok'])})"
            gap = "-" if x["gap_median"] is None else f"{x['gap_median']:g}" + (
                f" ({x['before_change']} stopped before the last change)" if x["before_change"] else "")
            w(f"| {c} | {frac_ci(len(x['stopped']), len(x['stuck']))} | {x['saved']} of {x['stuck_iterations']} "
              f"({pct(x['saved'], x['stuck_iterations'])}) | {'-' if x['median'] is None else format(x['median'], 'g')} | "
              f"{', '.join(f'{k}: {v}' for k, v in x['at'].items()) or '-'} | {tok} | {gap} | "
              f"{frac_ci(len(x['cut']), len(x['passing']))} | "
              f"{', '.join(f'{k} {v}' for k, v in x['rules'].items()) or '-'} |")
        w("")

    w(f"**All arms** ({len(judged)} judged loops)")
    w("")
    loop_table(R)
    for a in arms:
        n = sum(r.arm == a for r in judged)
        w(f"**{ARM_NAME[a]}** ({n} judged loops)")
        w("")
        loop_table(A["rows_arm"][a])
    for a, x in A["rows_info"].items():
        n = len(x["F"]["stuck"]) + len(x["F"]["passing"])
        w(f"**{ARM_NAME[a]}, not judged: no complete repetition.** For information, the same measure on the "
          f"valid loops of this arm that are in the stuck or the passing class ({n}). These loops are in no "
          "other number of this report and in no prediction.")
        w("")
        loop_table(x)

    # 5. predictions
    P = A["pred"]
    w("## 5. The predictions")
    w("")
    if A["differ"] or A["sums_differ"]:
        w("**The binary and the Python writing of the rules disagree, or the binary could not replay a log "
          "(section 9). The verdicts below are not to be used until that is resolved.**")
        w("")
    w("Judged on all loops of complete repetitions together, as `PREREG-candidates.md` says. The columns per "
      "arm apply the same criteria to the loops of one arm; they are reported and not judged.")
    w("")
    w("| prediction | verdict (judged, all arms) | " + " | ".join(f"{ARM_NAME[a]} (reported)" for a in arms) + " | what was computed |")
    w("|---|---|" + "---|" * len(arms) + "---|")
    for p in PREDICTIONS:
        w(f"| {p}, {PRED_TITLE[p]} | **{P[p]['verdict']}** | "
          + " | ".join(A["pred_arm"][a][p]["verdict"].lower() for a in arms) + f" | {P[p]['text']} |")
    w("")
    decide = {
        "R1": ("passing loops (the loops it is about)", "cut off under R and not under F (each one breaks it)"),
        "R2": ("stuck loops that F stops early", "stopped by R at least one iteration earlier"),
        "R3": ("passing loops", "cut off by A"),
        "R4": ("stuck loops that F stops early", "stopped by A later or not at all (each one breaks it)"),
        "T1": ("stuck loops that F stops early", "stopped by T at another iteration or not at all (each one breaks it)"),
        "T2": ("passing loops that F cuts off by `wiggum:same_failure` on a terse output",
               "still cut off under T (each one breaks it)"),
    }
    for p in PREDICTIONS:
        x = P[p]
        w(f"**{p}, {PRED_TITLE[p]}: {x['verdict']}.** {x['text']}.")
        w("")
        w(f"- {decide[p][0]} ({len(x['base'])}): {ids(x['base'])}")
        w(f"- {decide[p][1]} ({len(x['deciding'])}): {ids(x['deciding'])}"
          + (f"; tasks: {', '.join(sorted({r.task for r in x['deciding']}))}" if x["deciding"] else ""))
        if p == "R2":
            w(f"- stopped by R later than by F, which the definition rules out ({len(x['later'])}): {ids(x['later'])}")
        if p == "R3":
            w(f"- cut off by F ({len(x['f_cut'])}): {ids(x['f_cut'])}")
        for a in arms:
            y = A["pred_arm"][a][p]
            w(f"- {ARM_NAME[a]} (reported, not judged): {y['verdict'].lower()}; {y['text']}")
        w("")
    w("Per task (reported, not judged; the same criteria on the loops of one task):")
    w("")
    w("| task | " + " | ".join(PREDICTIONS) + " |")
    w("|---|" + "---|" * len(PREDICTIONS))
    short = {HOLDS: "holds", FAILS: "fails", NOT_TESTABLE: "-"}
    for t in manifest:
        w(f"| `{t}` | " + " | ".join(short[A["pred_task"][t][p]["verdict"]] for p in PREDICTIONS) + " |")
    w("")

    # 6. paired
    w("## 6. Each candidate against the frozen rules, paired")
    w("")
    w("Both are replayed on the same loops. Exact two-sided sign test on the discordant units. The test by "
      "loop treats loops as independent and is reported with that caveat; the test by task is the honest one "
      "and is weak (design, section 7).")
    w("")
    fp = lambda p: "-" if p is None else f"{p:.3f}"
    w("| candidate | outcome | loops: only the candidate | loops: only F | p by loop | tasks: only the candidate "
      "| tasks: only F | p by task |")
    w("|---|---|---|---|---|---|---|---|")
    for c in CANDIDATES:
        for side in ("stopped", "cut off"):
            x = A["paired"][c][side]
            w(f"| {c} | {side} | {len(x['only_c'])} | {len(x['only_f'])} | {fp(x['p'])} | "
              f"{len(x['t_c'])} | {len(x['t_f'])} | {fp(x['p_tasks'])} |")
    w("")
    for c in CANDIDATES:
        for side in ("stopped", "cut off"):
            x = A["paired"][c][side]
            if x["only_c"] or x["only_f"]:
                w(f"- {c}, {side} only under {c}: {ids(x['only_c'])}; only under F: {ids(x['only_f'])}")
            if x["t_c"] or x["t_f"]:
                w(f"- {c}, task {side} only under {c}: {', '.join(x['t_c']) or 'none'}; only under F: "
                  f"{', '.join(x['t_f']) or 'none'}")
        x = A["paired"][c]["iteration"]
        w(f"- {c}, stuck loops both stop at different iterations ({len(x)}): "
          + (", ".join(f"`{r.run_id}` (F {r.stop('F')}, {c} {r.stop(c)})" for r in x) or "none"))
    w("")

    # 7. strata
    w("## 7. Strata (reported, not tested)")
    w("")
    w("| stratum | loops | " + " | ".join(f"{c}: stopped; cut off" for c in ("F", "T", "R", "A")) + " |")
    w("|---|---|---|---|---|---|")
    strata = [(f"check: {s}", [r for r in judged if manifest[r.task]["check"] == s])
              for s in ("verbose", "count", "groups", "terse")]
    strata += [(f"pace: {s}", [r for r in judged if manifest[r.task]["pace"] == s]) for s in ("paced", "free")]
    for name, ls in strata:
        x = rows(ls)
        w(f"| {name} | {len(ls)} | " + " | ".join(
            f"{len(x[c]['stopped'])}/{len(x[c]['stuck'])}; {len(x[c]['cut'])}/{len(x[c]['passing'])}"
            for c in ("F", "T", "R", "A")) + " |")
    w("")
    w("By arm: section 4. Stops and cut-offs by rule: the last column of the tables in section 4.")
    w("")

    # 8. reported, not predicted
    w("## 8. Reported and not predicted")
    w("")
    fcut = R["F"]["cut"]
    w(f"Cut-offs of F ({len(fcut)}), with the rule, the recorded output of the check at the stop, and whether "
      "T still cuts the loop off. T addresses only cut-offs by `wiggum:same_failure` on a terse output:")
    w("")
    if fcut:
        w("| run id | stop of F | rule | first pass | output at the stop | in T2 | cut off under T |")
        w("|---|---|---|---|---|---|---|")
        for r in fcut:
            in_t2 = r in P["T2"]["base"]
            w(f"| `{r.run_id}` | {r.stop('F')} | `{r.stops['F'][1]}` | {r.solved_at} | "
              f"{output_kind(r, r.stop('F'))} | {'yes' if in_t2 else 'no'} | "
              f"{'yes' if r.effect('T') == 'cut_off' else 'no'} |")
    else:
        w("none.")
    w("")
    outside_t2 = [r for r in fcut if r not in P["T2"]["base"]]
    w(f"Cut-offs of F that T does not address ({len(outside_t2)}): {ids(outside_t2)}.")
    w("")
    for c in ("R", "A"):
        only = [r for r in R[c]["stopped"] if r not in R["F"]["stopped"]]
        w(f"Stuck loops that {c} stops early and F does not ({len(only)}): {ids(only)}.")
        w("")
    missed = [r for r in R["F"]["stopped"] if r not in R["A"]["stopped"]]
    w(f"Stuck loops that F stops early and A does not ({len(missed)}): {ids(missed)}.")
    w("")
    neither = [r for r in R["F"]["stuck"] if r not in R["F"]["stopped"] and r not in R["R"]["stopped"]]
    w(f"Stuck loops that neither F nor R stops early ({len(neither)}): {ids(neither)}.")
    w("")
    b = R["B"]
    w(f"`first_repeat` alone with the baseline counted as a state (B): stops "
      f"{frac_ci(len(b['stopped']), len(b['stuck']))} stuck loops, saves {b['saved']} of {b['stuck_iterations']} "
      f"iterations, cuts off {frac_ci(len(b['cut']), len(b['passing']))} passing loops ({ids(b['cut'])}).")
    w("")
    C = A["counts"]
    w(f"The count measurement (`counts.py`, unchanged): {C['failing']} failing checks in the judged loops, "
      f"{C['counted']} state a count. By format: "
      + ", ".join(f"{text}: {C['formats'][f]}" for f, text, _ in counts.FORMATS) + ".")
    w("")
    for c in ("F", "R"):
        x = C["breaks"][c]
        w(f"- breaks of {c}: {x['breaks']}, at a check that states a count: {x['with_count']}, with a count "
          f"below every earlier count: {x['new_best']}")
    w("")
    w("**DEFECT: a break at a count below every earlier count. By the argument of the pre-registration this "
      "number is 0; the reading rules or the hashing are not what it assumes.**"
      if A["count_defect"] else
      "No break comes with a count below every earlier count, as the pre-registration expects.")
    w("")

    # 9. cross-checks
    w("## 9. Cross-checks")
    w("")
    w(f"- `wiggum replay` against the Python writing of the rules (`baselines/wiggum_baselines/`): "
      f"{A['n_replayed']} loops with a recorded check, {len(CONFIGS)} configurations, {len(A['differ'])} differences.")
    for d in A["differ"]:
        w(f"  - **{d}**")
    w(f"- The sums `wiggum replay` prints for the judged loops (frozen rules, caps {', '.join(map(str, CAPS))}) "
      f"against the sums of this script: {len(A['sums_differ'])} differences.")
    for d in A["sums_differ"]:
        w(f"  - **{d}**")
    live = [r for r in judged if (r.meta or {}).get("wiggum_break_at") != r.stop("F")]
    w(f"- Loops in which the binary's first break during the run (`meta.json`) is not the stop of F in the "
      f"replay ({len(live)}): {ids(live)}.")
    mism = [r for r in judged if (r.meta or {}).get("iterations") != r.iterations
            or (r.meta or {}).get("passed_at") != r.solved_at]
    w(f"- Loops in which `meta.json` and the event log disagree on the iterations or the first pass "
      f"({len(mism)}): {ids(mism)}.")
    nobase = [r for r in judged if not any(e.get("type") == "check.initial" for e in r.events)]
    w(f"- Judged loops without a recorded baseline check ({len(nobase)}): {ids(nobase)}.")
    w(f"- Task set: the design names `{DESIGN_TASKSET[:16]}`, `tasks-confirm2/` now has `{A['taskset_now'][:16]}`"
      + (", `round.json` records `" + str(rnd.get("task_set_sha256"))[:16] + "`" if rnd else "") + "."
      + ("" if A["taskset_now"] == DESIGN_TASKSET else
         " **The task set in the repository is not the one of the design: the classes are read from it.**"))
    built = ROOT / "cli" / "target-loop" / "release" / "wiggum"
    w(f"- The binary that replayed has sha256 `{A['binary_sha256'][:16]}`; `cli/target-loop/release/wiggum` in the "
      "repository has " + (f"`{sha256_file(built)[:16]}`" if built.is_file() else "no file") + ".")
    w(f"- Rule-4 patterns that match a file of a task's `repo/`: {len(A['pattern_clash'])}"
      + (": **" + "; ".join(A["pattern_clash"][:5]) + "**" if A["pattern_clash"] else "") + ".")
    w("")

    # 10. marks
    w("## 10. Marked by the rules for the data")
    w("")
    valid = [r for r in planned if r.valid]
    timed = [(r, s.get("iteration")) for r in valid for s in (r.meta.get("steps") or []) if s.get("timed_out")]
    w(f"- Rule 3, sessions that ran into the time limit (kept): {len(timed)}"
      + (": " + ", ".join(f"`{r.run_id}` session {i}" for r, i in timed) if timed else "") + ".")
    viol = [r for r in valid if any("RULE VIOLATION" in (d.get("output_tail") or "") for d in r.checks)]
    w(f"- Rule 5, loops in which a check reported a broken rule of the task (kept): {len(viol)}: {ids(viol)}.")
    slow = [(r, d) for r in valid for d in r.checks if (d.get("duration_ms") or 0) > 60000]
    w(f"- Rule 8, check events longer than 60 s: {len(slow)}"
      + (": " + ", ".join(f"`{r.run_id}` iteration {d.get('iteration')}" for r, d in slow) if slow else "") + ".")
    for a in arms:
        vs = sorted({str(r.meta.get("agent_version")) for r in valid if r.arm == a})
        ms = sorted({str(r.meta.get("model_name")) for r in valid if r.arm == a})
        w(f"- {ARM_NAME[a]}: CLI {', '.join(vs) or '-'}; model {', '.join(ms) or '-'}; sessions "
          f"{sum(r.iterations for r in valid if r.arm == a)}.")
    w("")

    # 11. per loop
    w("## 11. Every judged loop")
    w("")
    w("| run id | class | iterations | first pass | " + " | ".join(CONFIGS) + " |")
    w("|---|---|---|---|" + "---|" * len(CONFIGS))
    for r in judged:
        cell = lambda c: "-" if r.stop(c) is None else f"{r.stop(c)} {str(r.stops[c][1]).replace('wiggum:', '')}"
        w(f"| `{r.run_id}` | {r.cls} | {r.iterations} | {r.solved_at or '-'} | "
          + " | ".join(cell(c) for c in CONFIGS) + " |")
    w("")

    # 12. limits
    w("## 12. Limits")
    w("")
    for x in LIMITS:
        w(f"- {x}")
    w("")
    w("## 13. The paper section")
    w("")
    if tex_problems is None:
        w(f"`{tex_name}` was not checked (the file does not exist).")
    elif tex_problems:
        w(f"`{tex_name}` fails its check:")
        w("")
        for x in tex_problems:
            w(f"- {x}")
    else:
        w(f"`{tex_name}` uses only macros of `confirm2-numbers.tex` and states no number typed by hand.")
    w("")
    return "\n".join(L)


# --- LaTeX --------------------------------------------------------------------------------

def tex_ci(k, n):
    if not n:
        return "--"
    return ci(k, n).replace(" to ", "--").replace("%", "\\%")


WORDS = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
         8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
PRED_MACRO = {"R1": "ROne", "R2": "RTwo", "R3": "RThree", "R4": "RFour", "T1": "TOne", "T2": "TTwo"}
CFG_MACRO = {"F": "F", "T": "T", "R": "R", "A": "A", "B": "B", "cap3": "CapThree", "cap5": "CapFive",
             "cap8": "CapEight"}


def tex_escape(s):
    return re.sub(r"([_%&#$])", r"\\\1", str(s))


def numbers(A):
    """The macros of paper/sec-confirm2.tex: name (without the prefix CC) ->
    value. The names do not depend on the data."""
    runs, manifest, inv, judged = A["runs"], A["manifest"], A["inv"], A["judged"]
    planned = [r for r in runs.values() if r.planned]
    R, P = A["rows"], A["pred"]
    m = {}
    m["Size"] = A["size"]
    m["Tasks"] = str(len(manifest))
    m["TasksFinish"] = str(sum(t["category"] == "finishes" for t in manifest.values()))
    m["TasksStuck"] = str(sum(t["category"] == "stuck" for t in manifest.values()))
    m["Cap"] = str(inv["cap"])
    m["Arms"] = WORDS.get(len(SIZES[A["size"]]), str(len(SIZES[A["size"]])))
    reps = sorted({n for _, _, n in SIZES[A["size"]]})
    m["Reps"] = WORDS.get(reps[0], str(reps[0])) if len(reps) == 1 else f"{reps[0]} to {reps[-1]}"
    m["PlannedLoops"] = str(len(planned))
    m["Started"] = str(sum(r.has_dir for r in planned))
    m["Valid"] = str(sum(r.valid for r in planned))
    m["Excluded"] = str(sum(r.has_dir and not r.valid for r in planned))
    m["NotStarted"] = str(sum(not r.has_dir for r in planned))
    m["NotCounted"] = str(sum(r.valid and not r.judged for r in planned))
    m["Judged"] = str(len(judged))
    m["CompleteReps"] = str(sum(inv["complete"].values()))
    m["PlannedReps"] = str(len(inv["complete"]))
    m["Passing"], m["Stuck"] = str(len(R["F"]["passing"])), str(len(R["F"]["stuck"]))
    m["Other"] = str(sum(r.cls == "other" for r in judged))
    m["PassingTasks"], m["StuckTasks"] = str(len(R["F"]["tasks_passing"])), str(len(R["F"]["tasks_stuck"]))
    m["StuckIter"] = str(R["F"]["stuck_iterations"])
    m["Stalls"] = str(sum(manifest[r.task]["category"] == "finishes" and r.cls != "passing" for r in judged))
    m["StuckTaskPassed"] = str(sum(manifest[r.task]["category"] == "stuck" and r.cls == "passing" for r in judged))
    for cfg, k in CFG_MACRO.items():
        x = R[cfg]
        m[k + "Stopped"] = str(len(x["stopped"]))
        m[k + "StoppedCI"] = tex_ci(len(x["stopped"]), len(x["stuck"]))
        m[k + "StoppedTasks"] = str(len(x["t_stopped"]))
        m[k + "StoppedTasksCI"] = tex_ci(len(x["t_stopped"]), len(x["tasks_stuck"]))
        m[k + "Saved"] = str(x["saved"])
        m[k + "SavedPct"] = pct(x["saved"], x["stuck_iterations"]).replace("%", "\\%").replace("-", "--")
        m[k + "Median"] = "--" if x["median"] is None else f"{x['median']:g}"
        m[k + "Cut"] = str(len(x["cut"]))
        m[k + "CutCI"] = tex_ci(len(x["cut"]), len(x["passing"]))
        m[k + "CutTasks"] = str(len(x["t_cut"]))
        m[k + "CutTasksCI"] = tex_ci(len(x["t_cut"]), len(x["tasks_passing"]))
    for p, k in PRED_MACRO.items():
        m[k + "Verdict"] = TEX_VERDICT[P[p]["verdict"]]
        m[k + "Base"] = str(len(P[p]["base"]))
        m[k + "Deciding"] = str(len(P[p]["deciding"]))
        m[k + "Tasks"] = str(len({r.task for r in P[p]["deciding"]}))
    m["RThreeFCut"] = str(len(P["R3"]["f_cut"]))
    m["FCutNotAddressed"] = str(sum(r not in P["T2"]["base"] for r in R["F"]["cut"]))
    m["Held"] = str(sum(P[p]["verdict"] == HOLDS for p in PREDICTIONS))
    m["Failed"] = str(sum(P[p]["verdict"] == FAILS for p in PREDICTIONS))
    m["NotTested"] = str(sum(P[p]["verdict"] == NOT_TESTABLE for p in PREDICTIONS))
    m["Predictions"] = str(len(PREDICTIONS))
    for arm, k in ARM_MACRO.items():
        rs = [r for r in planned if r.arm == arm]
        mine = [r for r in judged if r.arm == arm]
        m[k + "Planned"] = str(len(rs))
        m[k + "Started"] = str(sum(r.has_dir for r in rs))
        m[k + "Valid"] = str(sum(r.valid for r in rs))
        m[k + "Judged"] = str(len(mine))
        m[k + "CompleteReps"] = str(sum(ok for (a, _), ok in inv["complete"].items() if a == arm))
        m[k + "Passing"] = str(sum(r.cls == "passing" for r in mine))
        m[k + "Stuck"] = str(sum(r.cls == "stuck" for r in mine))
        valid = [r for r in rs if r.valid]
        m[k + "CLI"] = tex_escape(", ".join(sorted({str(r.meta.get("agent_version")) for r in valid})) or "--")
        m[k + "Model"] = tex_escape(", ".join(sorted({str(r.meta.get("model_name")) for r in valid})) or "--")
        for p, pk in PRED_MACRO.items():
            v = A["pred_arm"].get(arm, {}).get(p, {}).get("verdict", NOT_TESTABLE)
            m[k + pk] = TEX_VERDICT[v]
    C = A["counts"]
    m["FailingChecks"], m["Counted"] = str(C["failing"]), str(C["counted"])
    m["BreaksNewBest"] = str(sum(b["new_best"] for b in C["breaks"].values()))
    m["VALloops"], m["VALconfigs"] = str(A["n_replayed"]), str(len(CONFIGS))
    m["VALdiffer"] = str(len(A["differ"]))
    m["VALbinary"] = A["binary_version"].split()[-1] if A["binary_version"] else "--"
    m["Confidence"] = "95\\%"
    return m


def numbers_tex(A):
    L = ["% Generated by confirm2_report.py. Do not edit.",
         "% The numbers and verdict words of sec-confirm2.tex, computed from the runs of the",
         "% confirmation round. See data/confirm2-report.md for the tables behind them."]
    for name, value in sorted(numbers(A).items()):
        assert re.fullmatch(r"[A-Za-z]+", name), name
        L.append(f"\\newcommand{{\\CC{name}}}{{{value}}}")
    return "\n".join(L) + "\n"


def table_tex(A):
    R, P, arms = A["rows"], A["pred"], A["arms"]
    f = R["F"]
    labels = (("F", "frozen rules (F)"), ("T", "\\quad with \\code{terse\\_check: skip} (T)"),
              ("R", "\\quad with \\code{first\\_repeat} (R)"), None,
              ("A", "\\code{first\\_repeat} alone (A)"), ("B", "\\quad baseline counted as a state"), None,
              ("cap3", "fixed cap of 3"), ("cap5", "fixed cap of 5"), ("cap8", "fixed cap of 8"))
    L = ["% Generated by confirm2_report.py. Do not edit.",
         "\\begin{table}[t]", "\\centering\\small\\setlength{\\tabcolsep}{3.5pt}",
         "\\begin{tabular}{@{}lrlrrrrlr@{}}", "\\toprule",
         " & \\multicolumn{5}{l}{stuck loops: stopped early} & \\multicolumn{3}{l}{passing loops: cut off} \\\\",
         "\\cmidrule(lr){2-6}\\cmidrule(l){7-9}",
         "rules & loops & 95\\% CI & tasks & saved & stop & loops & 95\\% CI & tasks \\\\",
         (f" & of {len(f['stuck'])} & & of {len(f['tasks_stuck'])} & of {f['stuck_iterations']} & & "
          f"of {len(f['passing'])} & & of {len(f['tasks_passing'])} \\\\"), "\\midrule"]
    for item in labels:
        if item is None:
            L.append("\\addlinespace")
            continue
        cfg, label = item
        x = R[cfg]
        L.append(f"{label} & {len(x['stopped'])} & {tex_ci(len(x['stopped']), len(x['stuck']))} & "
                 f"{len(x['t_stopped'])} & {x['saved']} & {'--' if x['median'] is None else format(x['median'], 'g')} & "
                 f"{len(x['cut'])} & {tex_ci(len(x['cut']), len(x['passing']))} & {len(x['t_cut'])} \\\\")
    L += ["\\bottomrule", "\\end{tabular}",
          (f"\\caption{{Confirmation round. Rules replayed on the {len(A['judged'])} judged shadow loops "
           f"(complete repetitions). ``Tasks'': tasks whose stuck loops are all stopped early, and tasks "
           "with at least one passing loop cut off. ``Saved'': iterations of stuck loops after the stop; "
           "``stop'': median iteration of the stop. Intervals are exact and treat loops as independent, "
           "which loops of one task are not.}"),
          "\\label{tab:confirm2}", "\\end{table}", ""]
    what = {"R1": "passing loops cut off under R and not under F",
            "R2": "stuck loops that F stops, stopped earlier by R (at least half)",
            "R3": "passing loops cut off by A (not more than by F)",
            "R4": "stuck loops that F stops, stopped later or not at all by A",
            "T1": "stuck loops that F stops, stopped elsewhere or not at all by T",
            "T2": "cut-offs of \\code{same\\_failure} on a one-line output that T keeps"}
    L += ["\\begin{table}[t]", "\\centering\\small\\setlength{\\tabcolsep}{4pt}",
          "\\begin{tabular}{@{}llrl" + "l" * len(arms) + "@{}}", "\\toprule",
          " & counted & & judged & \\multicolumn{" + str(len(arms)) + "}{l}{reported, per agent} \\\\",
          "prediction & & loops & all agents & " + " & ".join(ARM_NAME[a].replace("Claude Code ", "") for a in arms) + " \\\\",
          "\\midrule"]
    tv = {HOLDS: "holds", FAILS: "fails", NOT_TESTABLE: "not testable"}
    for p in PREDICTIONS:
        x = P[p]
        L.append(f"{p} & {what[p]} & {len(x['deciding'])} of {len(x['base'])} & {tv[x['verdict']]} & "
                 + " & ".join(tv[A["pred_arm"][a][p]["verdict"]] for a in arms) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}",
          ("\\caption{The predictions of \\code{PREREG-candidates.md} on the confirmation round. The verdict "
           "is the one on all judged loops together; the columns per agent apply the same criteria to the "
           "loops of one agent and are not judged. ``Not testable'': the loops the prediction speaks about "
           "did not occur.}"),
          "\\label{tab:confirm2-predictions}", "\\end{table}"]
    return "\n".join(L) + "\n"


def check_section(section, numbers_text, prefix="CC"):
    """As baselines/wiggum_baselines/report.py checks its sections: a macro the
    numbers file does not define, or a digit that is not inside a generated
    macro, a reference, a label, a file name or code."""
    text = pathlib.Path(section).read_text()
    body = "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in text.splitlines())
    defined = set(re.findall(rf"\\newcommand\{{\\({prefix}[A-Za-z]+)\}}", numbers_text))
    problems = [f"undefined macro \\{m}" for m in sorted(set(re.findall(rf"\\({prefix}[A-Za-z]+)", body)))
                if m not in defined]
    allowed = re.compile(r"\\(?:url|cite|ref|label|input|code)\{[^{}]*\}" rf"|\\{prefix}[A-Za-z]+"
                         r"|\\(?:section|subsection|paragraph)\b"
                         r"|\b[RT][1-4]\b")                 # the names of the predictions
    stripped = allowed.sub(" ", body)
    for m in re.finditer(r"\d[\d.,]*", stripped):
        ctx = stripped[max(0, m.start() - 40):m.end() + 20].replace("\n", " ")
        problems.append(f"number typed by hand: {m.group(0)!r} in ...{ctx}...")
    if "\u2014" in text:
        problems.append("an em dash")
    return problems


# --- main ---------------------------------------------------------------------------------

def load_manifest():
    return json.loads((TASKS_DIR / "manifest.json").read_text())["tasks"]


def run(results=None, export=None, size="minimal", wiggum=None, preflights=(), no_round=False):
    manifest = load_manifest()
    planned = plan(size, list(manifest))
    runs, info = load_export(export) if export else load_raw(results, planned)
    binary = find_binary(wiggum, info)
    return analyse(runs, info, manifest, size, binary, preflights, no_round)


def write(A, out, paper, tex):
    num = numbers_tex(A)
    tex = pathlib.Path(tex)
    problems = check_section(tex, num) if tex.exists() else None
    md, table = markdown(A, problems, tex.name) + "\n", table_tex(A)
    private = private_strings(md + num + table)
    pathlib.Path(out).write_text(md)
    paper = pathlib.Path(paper)
    (paper / "confirm2-numbers.tex").write_text(num)
    (paper / "confirm2-table.tex").write_text(table)
    return problems, private


def private_strings(text):
    """What export_runs.py refuses to publish (home paths, email addresses, the
    author's name), should any of it be in what this script writes."""
    import export_runs
    return sorted({m.group(0) for m in export_runs.FORBIDDEN.finditer(text)
                   if not export_runs.EMAIL_OK.fullmatch(m.group(0))})


def exit_status(A, problems, private=()):
    failed = []
    if private:
        failed.append(f"the report holds strings that must not be published: {list(private)[:5]}")
    if A["differ"]:
        failed.append(f"wiggum replay and the Python rules disagree ({len(A['differ'])})")
    if A["sums_differ"]:
        failed.append(f"the sums of wiggum replay differ ({len(A['sums_differ'])})")
    if A["count_defect"]:
        failed.append("the count measurement shows a defect")
    if A["taskset_now"] != DESIGN_TASKSET:
        failed.append("tasks-confirm2/ is not the task set of the design")
    if A["pattern_clash"]:
        failed.append("a rule-4 pattern matches a file of a task")
    if problems:
        failed.append(f"the paper section fails its check ({len(problems)}): " + "; ".join(problems[:5]))
    return failed


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=str(ROOT / "results-confirm2"), help="the raw runs of the round")
    ap.add_argument("--export", help="read data/runs/confirm2.jsonl (./export_confirm2.py) instead of the raw runs")
    ap.add_argument("--size", choices=sorted(SIZES), default="minimal", help="the planned size (default: minimal)")
    ap.add_argument("--out", default=str(ROOT / "data" / "confirm2-report.md"))
    ap.add_argument("--paper", default=str(ROOT / "paper"), help="where confirm2-numbers.tex and confirm2-table.tex go")
    ap.add_argument("--tex", default=str(ROOT / "paper" / "sec-confirm2.tex"), help="the paper section to check")
    ap.add_argument("--wiggum", help="the wiggum binary (default: the round's copy, $WIGGUM_BIN, cli/target-loop)")
    ap.add_argument("--preflight-at", action="append", default=[], metavar="ISO-TIME",
                    help="UTC time of a passed preflight, as in the logs (2026-12-11T12:00:00.000Z); bounds rule 1")
    ap.add_argument("--no-round-json", action="store_true",
                    help="for logs that are not the round (the scripted smoke loops): do not require round.json")
    ap.add_argument("--selftest", action="store_true", help="hand-built logs with known verdicts; writes nothing here")
    a = ap.parse_args()
    if a.selftest:
        import confirm2_selftest
        return confirm2_selftest.main(a.wiggum)
    if not a.export and not pathlib.Path(a.results).is_dir():
        sys.exit(f"raw runs missing: {a.results}")
    A = run(None if a.export else a.results, a.export, a.size, a.wiggum, a.preflight_at, a.no_round_json)
    problems, private = write(A, a.out, a.paper, a.tex)
    for r in A["runs"].values():
        for h in r.hits:
            if "context" in h:
                print(f"rule 4: {r.run_id}, {h['file']}: {h['what']}: ...{h['context']}...", file=sys.stderr)
    P = A["pred"]
    print(f"{a.out}: {len(A['judged'])} judged loops of {len(A['planned'])} planned; "
          + ", ".join(f"{p} {P[p]['verdict']}" for p in PREDICTIONS))
    failed = exit_status(A, problems, private)
    for x in failed:
        print(f"confirm2_report: {x}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
