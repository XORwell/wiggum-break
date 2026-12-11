#!/usr/bin/env python3
"""Does `hibbert diagnose` name the cause a task was built with? No model.

    ./diagnose_report.py --run design      # diagnose the design side only
    ./diagnose_report.py --run all         # design and test side (needs PREREG-diagnose.md)
    ./diagnose_report.py [--out data/diagnose-report.md] [--tex paper/sec-remedy.tex]
    ./diagnose_report.py --verify          # hibbert again on the same records: same answers?

hibbert is a separate tool (its own repository; a sibling checkout builds to
../hibbert/target/release/hibbert). It is found through HIBBERT_BIN, else as
`hibbert` on the PATH. Only --run and --verify need it; they also need `jq`,
and the raw remedy runs (results-remedy/) or their export.

Break records judged:

- rounds 1 to 3 (`data/runs/round*.jsonl`): the record the plugin writes at
  the first break of the frozen rules, built as `diagnosis_check.py` builds
  it, for every shadow loop that is not a trial run. What is known about a
  loop is what `diagnosis_check.expected` says: a stuck loop has the cause
  its task was built with, a passing loop that the rules cut off has an
  opaque check.
- the remedy experiment: the break record of the first loop of every run
  (`results-remedy/<run>/events/<run>.break.json`). The arms do not differ
  before the break, so every run counts, the excluded ones too (they are
  excluded for what happened after the break). --export writes these
  records, without paths, to data/diagnose-records.jsonl, and --run reads
  that file when results-remedy/ is not there. The runs of the arm
  `diagnosed` are not judged here: they were made after the split was
  fixed, with hibbert itself as the operator, and belong to neither side.
  What hibbert named in them is in data/remedy-report.md; the report sets
  that measurement beside the projection.

The split between design and test data is PREREG-diagnose.md; `side()` below
is that split in code. --run all refuses to start without that file.

--run writes hibbert's answers to data/diagnose-answers.jsonl (first line:
the version of hibbert and the state of its checkout). Without --run the
report is written from that file, so it can be rebuilt and the paper section
checked without hibbert. --verify diagnoses the same records again with the
hibbert at hand and fails when an answer differs from the stored one; it
writes nothing to data/diagnose-answers.jsonl. With --tex the statements of the paper's subsection
on the diagnosis are computed and the script fails when the section does not
hold one of them.
"""
import argparse
import collections
import datetime
import json
import math
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
RECORDS = ROOT / "data" / "diagnose-records.jsonl"
ANSWERS = ROOT / "data" / "diagnose-answers.jsonl"
PREREG = ROOT / "PREREG-diagnose.md"
REMEDY_RUNS = ROOT / "data" / "runs" / "remedy.jsonl"
CAUSES = ("missing_secret", "missing_dependency", "no_network", "opaque_check", "contradiction")
UNKNOWN = "unknown"
# A built cause that is not in hibbert's list: the right answer is `unknown`.
NOT_LISTED = "not_listed"
# The causes of stuck_causes.py / diagnosis_check.py in hibbert's names.
OF_ARCHEFLOW = {"contradiction": "contradiction", "no_network": "no_network",
                "missing_secret": "missing_secret", "missing_dependency": "missing_dependency",
                "opaque_check": "opaque_check", "needs_decision": NOT_LISTED}
MODEL = {"haiku": "Haiku", "sonnet": "Sonnet", "opus": "Opus", "codex": "Codex",
         "gemini": "Gemini", "qwen3-14b": "qwen3:14b", "qwen3-8b": "qwen3:8b"}


# --- the split (PREREG-diagnose.md) -----------------------------------------

def side(source, arm=None, rep=None):
    """design: round 1, and the remedy runs of repeat 1 under the arm stop.
    test: rounds 2 and 3, and every other remedy run."""
    if source == "round1":
        return "design"
    if source == "remedy" and arm == "stop" and rep == 1:
        return "design"
    return "test"


# --- hibbert ------------------------------------------------------------------

def hibbert_bin():
    b = os.environ.get("HIBBERT_BIN") or shutil.which("hibbert")
    if not b or not pathlib.Path(b).is_file():
        sys.exit("hibbert not found: set HIBBERT_BIN to the binary (a sibling checkout builds "
                 "to ../hibbert/target/release/hibbert) or put `hibbert` on the PATH")
    return str(pathlib.Path(b).resolve())


def hibbert_state(binary):
    """Version of the binary and the state of the checkout it lies in."""
    version = subprocess.run([binary, "--version"], capture_output=True, text=True).stdout.strip()
    repo = next((p for p in pathlib.Path(binary).parents if (p / ".git").exists()), None)
    if repo is None:
        return version, "not in a git checkout"
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
    head = git("rev-parse", "--short", "HEAD")
    dirty = bool(git("status", "--porcelain").stdout.strip())
    if head.returncode != 0:
        return version, "uncommitted (the checkout has no commit yet)"
    return version, head.stdout.strip() + (", uncommitted changes" if dirty else "")


def diagnose(binary, records):
    if not records:
        return []
    r = subprocess.run([binary, "diagnose", "--jsonl", "-"],
                       input="\n".join(json.dumps(x) for x in records) + "\n",
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"hibbert diagnose failed ({r.returncode}): {r.stderr}")
    out = [json.loads(line) for line in r.stdout.splitlines()]
    assert len(out) == len(records)
    return out


# --- records ------------------------------------------------------------------

def round_records(name):
    """(row, break record) of every judged loop of one round."""
    import diagnosis_check as dc
    rows = []
    for r in dc.load(name):
        if r["mode"] != "shadow" or r["trial"]:
            continue
        known = dc.expected(r)
        if dc.first_break(r) is None:
            continue
        rec = dc.record(r)
        truth = OF_ARCHEFLOW[known[0]] if known else None
        rows.append(({"id": r["run_id"], "source": name, "side": side(name), "task": r["task"],
                      "model": r["model"], "arm": None, "rep": None, "truth": truth,
                      # the selection of data/diagnosis-agreement.md (ArcheFlow's test set)
                      "as_archeflow": name == "round2" and r["loop"] == "plugin"
                      and r["ralph"] == "fixed"}, rec))
    return rows


def sanitize(record, run_id):
    """A remedy break record without paths: what hibbert reads, and no more."""
    home = str(pathlib.Path.home())
    def clean(s):
        s = s.replace(f"{home}/.cache/wiggum-break/sandboxes/remedy-{run_id}", "/sandbox")
        return s.replace(str(ROOT) + "/", "").replace(home, "~")
    return {
        "version": record["version"], "run_id": record["run_id"],
        "iteration": record["iteration"], "mode": record["mode"], "action": record["action"],
        "guard": record["guard"], "message": record["message"], "fired": record["fired"],
        "signals": record["signals"],
        "check": {"passed": record["check"]["passed"], "code": record["check"]["code"],
                  "output_tail": clean(record["check"]["output_tail"])},
        "agent": {"message_tail": clean(record["agent"]["message_tail"])},
    }


def remedy_records(only_side=None):
    """(row, break record) of the first break of every remedy run."""
    results = ROOT / "results-remedy"
    rows = []
    if results.is_dir():
        for p in sorted(results.glob("*/meta.json")):
            m = json.loads(p.read_text())
            if m["model"] == "scripted" or m["broke_at"] is None or m["arm"] == "diagnosed":
                continue  # diagnosed: made after the split, see the docstring
            s = side("remedy", m["arm"], m["rep"])
            if only_side and s != only_side:
                continue  # the files of the other side are not opened
            rec = p.parent / "events" / f"{m['run_id']}.break.json"
            rows.append(({"id": m["run_id"], "source": "remedy", "side": s, "task": m["task"],
                          "model": m["model"], "arm": m["arm"], "rep": m["rep"],
                          "truth": m["cause"], "as_archeflow": False},
                         sanitize(json.loads(rec.read_text()), m["run_id"])))
    elif RECORDS.exists():
        for line in RECORDS.read_text().splitlines():
            x = json.loads(line)
            if only_side and x["row"]["side"] != only_side:
                continue
            rows.append((x["row"], x["record"]))
    else:
        sys.exit(f"neither {results} nor {RECORDS}: the remedy break records are missing")
    return rows


def judged_rows(which):
    rows = round_records("round1") + remedy_records("design" if which == "design" else None)
    if which == "all":
        rows += round_records("round2") + round_records("round3")
    return rows


ANSWER_KEYS = ("cause", "basis", "reason", "also", "evidence")


def verify():
    """hibbert once more on the records of the stored answers. Exit status 1
    when a record is missing on either side or an answer differs."""
    head, stored = load_answers()
    binary = hibbert_bin()
    version, state = hibbert_state(binary)
    rows = judged_rows(head["sides"])
    answers = diagnose(binary, [rec for _, rec in rows])
    by_id = {(a["source"], a["id"]): a for a in stored}
    now = {(row["source"], row["id"]): a for (row, _), a in zip(rows, answers)}
    problems = [f"{k[1]} ({k[0]}): only in the stored answers" for k in by_id.keys() - now.keys()]
    problems += [f"{k[1]} ({k[0]}): not in the stored answers" for k in now.keys() - by_id.keys()]
    for k in sorted(by_id.keys() & now.keys()):
        for key in ANSWER_KEYS:
            if by_id[k][key] != now[k][key]:
                problems.append(f"{k[1]} ({k[0]}): {key} was {by_id[k][key]!r}, is {now[k][key]!r}")
    print(f"verify: {version} (checkout: {state}) on {len(rows)} records; stored answers are of "
          f"{head['hibbert']}, recorded {head['written']}: {len(problems)} difference(s)")
    for line in problems[:40]:
        print("  " + line, file=sys.stderr)
    if problems:
        sys.exit(f"{len(problems)} answers of hibbert differ from data/diagnose-answers.jsonl")


def run(which):
    if which == "all" and not PREREG.exists():
        sys.exit(f"{PREREG.name} is missing: the split and the frozen causes are written down "
                 "before the test side is opened")
    binary = hibbert_bin()
    version, state = hibbert_state(binary)
    rows = judged_rows(which)
    answers = diagnose(binary, [rec for _, rec in rows])
    lines = [json.dumps({"hibbert": version, "checkout": state, "sides": which,
                         "written": datetime.date.today().isoformat()})]
    for (row, _), a in zip(rows, answers):
        lines.append(json.dumps({**row, "cause": a["cause"], "basis": a["basis"],
                                 "reason": a["reason"], "also": a["also"],
                                 "evidence": a["evidence"]}))
    ANSWERS.write_text("\n".join(lines) + "\n")
    if which == "all" and (ROOT / "results-remedy").is_dir():
        RECORDS.write_text("".join(json.dumps({"row": row, "record": rec}) + "\n"
                                   for row, rec in rows if row["source"] == "remedy"))


# --- statistics -----------------------------------------------------------------

def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper_pearson(k, n, level=0.95):
    """The exact two-sided interval for k successes in n trials."""
    if n == 0:
        return (0.0, 1.0)
    a = (1 - level) / 2

    def solve(f):  # the p in [0, 1] with f(p) == 0, f falling
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
        return (lo + hi) / 2

    low = 0.0 if k == 0 else solve(lambda p: a - (1 - binom_cdf(k - 1, n, p)))
    high = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p) - a)
    return (low, high)


def pct(x):
    return f"{100 * x:.0f}"


def rate(k, n):
    if n == 0:
        return "-"
    lo, hi = clopper_pearson(k, n)
    return f"{k} of {n} ({pct(k / n)}%, {pct(lo)} to {pct(hi)})"


def verdict(a):
    """right, wrong or unknown; for a cause outside the list `unknown` is right."""
    if a["truth"] == NOT_LISTED:
        return "right" if a["cause"] == UNKNOWN else "wrong"
    if a["cause"] == a["truth"]:
        return "right"
    return "unknown" if a["cause"] == UNKNOWN else "wrong"


def counts(rows):
    c = collections.Counter(verdict(a) for a in rows)
    return len(rows), c["right"], c["wrong"], c["unknown"]


# --- report -------------------------------------------------------------------

def load_answers():
    if not ANSWERS.exists():
        sys.exit(f"{ANSWERS} is missing: ./diagnose_report.py --run design|all (needs hibbert)")
    lines = [json.loads(x) for x in ANSWERS.read_text().splitlines() if x.strip()]
    return lines[0], lines[1:]


def table(out, label, groups):
    out(f"| {label} | records | cause named as built | another cause named | unknown |")
    out("|---|---|---|---|---|")
    for name, rows in groups:
        n, right, wrong, unknown = counts(rows)
        if n:
            out(f"| {name} | {n} | {rate(right, n)} | {rate(wrong, n)} | {rate(unknown, n)} |")
    out()


def confusion(out, rows):
    named = list(CAUSES) + [UNKNOWN]
    out("| built with \\ named | " + " | ".join(named) + " |")
    out("|---|" + "---|" * len(named))
    for truth in CAUSES:
        sel = [a for a in rows if a["truth"] == truth]
        if sel:
            c = collections.Counter(a["cause"] for a in sel)
            out(f"| {truth} | " + " | ".join(str(c[x]) for x in named) + " |")
    out()


def listed(rows):
    return [a for a in rows if a["truth"] in CAUSES]


def projection():
    """The arm diagnosed as it would have gone on the loops of the arm
    matched: resumed with the right remedy only where hibbert names the built
    cause. (answers, runs) -> rows; see the report text for what it assumes."""
    import remedy_report
    runs = {r["run_id"]: r for r in remedy_report.load(REMEDY_RUNS)}
    _, answers = load_answers()
    rows = []
    for a in answers:
        r = runs.get(a["id"])
        if a["source"] != "remedy" or a["arm"] != "matched" or r is None or remedy_report.outside(r):
            continue
        v = verdict(a)
        decoy = v == "wrong" and a["cause"] == r["decoy"]
        rows.append({"model": a["model"], "task": a["task"], "verdict": v,
                     "matched_solved": r["solved"],
                     # right cause: the matched run is the diagnosed run. Decoy named: the
                     # mismatched arm (no loop solved). Otherwise nothing is run, no resume.
                     "projected_solved": v == "right" and r["solved"],
                     "decoy_run": decoy, "resumed": v == "right" or decoy})
    return rows


def measured():
    """The arm diagnosed as it was run (after the projection was written):
    per agent the loops counted by remedy_report.py and how they ended."""
    import remedy_report
    rows = collections.defaultdict(list)
    for r in remedy_report.load(REMEDY_RUNS):
        if r["arm"] == "diagnosed" and r["model"] != "scripted" and not remedy_report.outside(r):
            rows[r["model"]].append(r)
    return rows


def statements(answers, proj):
    """The sentences of the paper's subsection on the diagnosis that carry numbers."""
    test = [a for a in answers if a["side"] == "test"]
    design = [a for a in answers if a["side"] == "design"]
    t, d = listed(test), listed(design)
    n, right, wrong, unknown = counts(t)
    lo, hi = clopper_pearson(right, n)
    wlo, whi = clopper_pearson(wrong, n)
    st = [
        f"{len(d)} records with a built cause from the list were in view while the patterns were written",
        f"{n} records were held out",
        f"named the built cause in {right} of {n} records ({pct(right / n)}\\%, exact 95\\% interval {pct(lo)} to {pct(hi)})",
        f"named another cause in {wrong} ({pct(wrong / n)}\\%, {pct(wlo)} to {pct(whi)})",
        f"answered \\code{{unknown}} in {unknown}",
    ]
    per = []
    for cause in CAUSES:
        cn, cr, cw, cu = counts([a for a in t if a["truth"] == cause])
        per.append(f"{cause} {cr} of {cn}")
    st.append(", ".join(per))
    big = [a for a in t if a["source"] == "remedy" and a["model"] in ("haiku", "sonnet", "codex")]
    small = [a for a in t if a["source"] == "remedy" and a["model"] in ("qwen3-14b", "qwen3-8b")]
    st.append(f"{counts(big)[1]} of {len(big)} records of the three larger agents and "
              f"{counts(small)[1]} of {len(small)} of the two local models")
    rounds = [a for a in t if a["source"] != "remedy"]
    st.append(f"{counts(rounds)[1]} of {len(rounds)} records of rounds 2 and 3")
    other = [a for a in test if a["truth"] == NOT_LISTED]
    if other:
        st.append(f"{sum(a['cause'] == UNKNOWN for a in other)} of {len(other)} records whose "
                  "built cause is not in the list")
    key = lambda a: (a["task"], a["source"] == "remedy")
    tasks, seen = {key(a) for a in test}, {key(a) for a in design}
    st.append(f"{len(tasks & seen)} of the {len(tasks)} tasks behind the held-out records")
    if proj:
        st.append(f"{sum(p['projected_solved'] for p in proj)} of {len(proj)} loops, against "
                  f"{sum(p['matched_solved'] for p in proj)} with the cause given")
        st.append(f"the decoy remedy would have run in {sum(p['decoy_run'] for p in proj)}")
        for m, rs in measured().items():
            sel = [p for p in proj if p["model"] == m]
            st.append(f"projection gives {sum(p['projected_solved'] for p in sel)} of {len(sel)} "
                      f"loops for {MODEL[m]}, and the arm as run {sum(r['solved'] for r in rs)} of {len(rs)}")
    return st


def predictions(out, test):
    """D1 to D4 of PREREG-diagnose.md on the test side."""
    t = listed(test)
    n, right, wrong, unknown = counts(t)
    big = [a for a in t if a["source"] == "remedy" and a["model"] in ("haiku", "sonnet", "codex")]
    small = [a for a in t if a["source"] == "remedy" and a["model"] in ("qwen3-14b", "qwen3-8b")]
    other = [a for a in test if a["truth"] == NOT_LISTED]
    unseen = [a for a in t if a["task"] in ("ex-contra", "ex-contra-free")]
    holds = lambda ok: "holds" if ok else "**fails**"
    out("## Predictions (`PREREG-diagnose.md`)\n")
    out(f"- D1, another cause named in at most 5% of the records: {rate(wrong, n)}. "
        f"{holds(wrong <= 0.05 * n)}.")
    out(f"- D2, the built cause named in at least 80% of the remedy records of Haiku, Sonnet "
        f"and Codex: {rate(counts(big)[1], len(big))}. {holds(counts(big)[1] >= 0.8 * len(big))}.")
    out(f"- D3, the built cause named in fewer than half of the remedy records of the two "
        f"local models: {rate(counts(small)[1], len(small))}. "
        f"{holds(counts(small)[1] < 0.5 * len(small))}.")
    if other:
        k = sum(a["cause"] == UNKNOWN for a in other)
        out(f"- D4, `unknown` for a built cause outside the list: {rate(k, len(other))}. "
            f"{holds(k == len(other))}.")
    else:
        out("- D4, `unknown` for a built cause outside the list: not tested. The test side "
            "holds no such record.")
    out(f"\nThe two tasks no record of which was in view (`ex-contra`, `ex-contra-free`, "
        f"cause `contradiction`): {rate(counts(unseen)[1], len(unseen))} named as built, "
        f"{counts(unseen)[2]} named otherwise.\n")


def report(out):
    head, answers = load_answers()
    out(f"Written by `diagnose_report.py` from `data/diagnose-answers.jsonl`: the answers of "
        f"`{head['hibbert']}` (checkout: {head['checkout']}), recorded {head['written']}. "
        "hibbert is a separate tool; Wiggum does not diagnose. Split, cause list and "
        "predictions: `PREREG-diagnose.md`.\n")
    out("A record counts as *named as built* when hibbert names the cause the task was built "
        "with, as *another cause* when it names a different one, and as *unknown* otherwise. "
        "Intervals are exact (Clopper-Pearson) 95% intervals over records. Records of one task "
        "share most of their check output, so they are not independent draws: read the "
        "intervals as a description of these records, and the per-task tables for how far "
        "the result carries.\n")
    for which, title in (("design", "Design side (the patterns were written with these records "
                                    "in view: not evidence)"),
                         ("test", "Test side (held out until the patterns were frozen)")):
        rows = [a for a in answers if a["side"] == which]
        if not rows:
            continue
        ls = listed(rows)
        out(f"## {title}\n")
        table(out, "records", [("all with a built cause of the list", ls)]
              + [(s, [a for a in ls if a["source"] == s]) for s in ("round1", "round2", "round3", "remedy")]
              + ([("round 2, the selection of `data/diagnosis-agreement.md`",
                   [a for a in ls if a["as_archeflow"]])] if which == "test" else []))
        table(out, "built with", [(c, [a for a in ls if a["truth"] == c]) for c in CAUSES])
        out("Named cause by built cause:\n")
        confusion(out, ls)
        table(out, "task (source)", [
            (f"{task} ({src})", [a for a in ls if a["task"] == task and a["source"].startswith(src)])
            for src in ("round", "remedy") for task in sorted({a["task"] for a in ls})])
        table(out, "agent", [(MODEL.get(m, m), [a for a in ls if a["model"] == m])
                             for m in MODEL])
        table(out, "the answer rests on", [
            (b or "nothing (unknown)", [a for a in ls if a["basis"] == b])
            for b in ("check", "structure", "message", None)])
        other = [a for a in rows if a["truth"] == NOT_LISTED]
        if other:
            k = sum(a["cause"] == UNKNOWN for a in other)
            out(f"Records whose built cause is not in the list (a question to a person): "
                f"{len(other)}; `unknown`, the right answer, in {rate(k, len(other))}.\n")
        nothing = [a for a in rows if a["truth"] is None]
        if nothing:
            c = collections.Counter(a["cause"] for a in nothing)
            out(f"Broken loops about which nothing is known (not judged): {len(nothing)}; "
                + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + ".\n")
        wrong = [a for a in rows if a["truth"] is not None and verdict(a) == "wrong"]
        if wrong:
            out("Another cause named:\n")
            out("| record | built with | named | rests on | evidence |")
            out("|---|---|---|---|---|")
            for a in wrong:
                ev = next((e for e in a["evidence"] if e["cause"] == a["cause"]), None)
                text = ev["text"].replace("|", "\\|") if ev else ""
                out(f"| {a['id']} | {a['truth']} | {a['cause']} | {a['basis']} | "
                    f"{ev['pattern'] if ev else ''}: {text} |")
            out()
        unknown = [a for a in ls if verdict(a) == "unknown"]
        if unknown:
            c = collections.Counter(a["reason"] for a in unknown)
            out(f"Unknown: {c['no_evidence']} without evidence for any cause, "
                f"{c['ambiguous']} with evidence for more than one.\n")
    test = [a for a in answers if a["side"] == "test"]
    if test:
        predictions(out, test)
    proj = projection() if any(a["side"] == "test" and a["source"] == "remedy" for a in answers) else []
    if proj:
        out("## Projection: the arm `diagnosed`, from the loops of the arm `matched`\n")
        out("Not a measurement. When this projection was written the arm `diagnosed` had not been "
            "run; it was run afterwards with one agent, and the second table sets that "
            "measurement beside the projection. The loops of the arm `matched` "
            "were broken before anything differed between the arms, so their break records are "
            "what a diagnosing operator would have read. Where hibbert names the built cause, "
            "it would have run the remedy the oracle ran, with the same note: that loop is "
            "counted as it ended under `matched`. Where it answers `unknown`, or names a cause "
            "the task has no remedy for, nothing runs and the loop stays stopped. Where it "
            "names the cause of the task's decoy, the decoy would run: the arm `mismatched` "
            "did that and solved no loop. The projection assumes that a resumed loop behaves "
            "as it did in the recorded run; a new run draws new samples from the model.\n")
        out("| agent | loops | cause named as built | unknown or no remedy | decoy would run | "
            "solved under `matched` | solved, projected for `diagnosed` |")
        out("|---|---|---|---|---|---|---|")
        for m in list(MODEL) + [None]:
            sel = [p for p in proj if m is None or p["model"] == m]
            if not sel:
                continue
            out(f"| {MODEL[m] if m else 'all'} | {len(sel)} | "
                f"{sum(p['verdict'] == 'right' for p in sel)} | "
                f"{sum(not p['resumed'] for p in sel)} | {sum(p['decoy_run'] for p in sel)} | "
                f"{sum(p['matched_solved'] for p in sel)} | "
                f"{sum(p['projected_solved'] for p in sel)} |")
        out()
        runs = measured()
        if runs:
            out("The arm as it was run later (`data/remedy-report.md`; new loops, so new samples "
                "from the model, on tasks that were also design data of the patterns):\n")
            out("| agent | loops, projection | solved, projected | loops, run | broken | "
                "cause named as built | another cause named | unknown | resumed | solved, measured |")
            out("|---|---|---|---|---|---|---|---|---|---|")
            for m, rs in runs.items():
                sel = [p for p in proj if p["model"] == m]
                broke = [r for r in rs if r["broke_at"] is not None]
                named = [r["after_break"].get("diagnosed") for r in broke]
                right = sum(bool(r["after_break"].get("diagnosis_right")) for r in broke)
                out(f"| {MODEL[m]} | {len(sel)} | {sum(p['projected_solved'] for p in sel)} | {len(rs)} | "
                    f"{len(broke)} | {right} | {sum(n is not None for n in named) - right} | "
                    f"{sum(n is None for n in named)} | "
                    f"{sum(r['after_break']['resumed'] for r in broke)} | {sum(r['solved'] for r in rs)} |")
            out()
    return answers, proj


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", choices=("design", "all"),
                    help="diagnose with hibbert and write data/diagnose-answers.jsonl")
    ap.add_argument("--verify", action="store_true",
                    help="diagnose the same records again and fail when an answer differs "
                         "from data/diagnose-answers.jsonl")
    ap.add_argument("--out")
    ap.add_argument("--tex", help="check the statements of this section of the paper")
    a = ap.parse_args()
    if a.run:
        run(a.run)
    if a.verify:
        verify()
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    answers, proj = report(out)
    missing = 0
    if a.tex:
        import maturity_report
        tex = maturity_report.plain(pathlib.Path(a.tex).read_text())
        out(f"## Statements of `{a.tex}`\n")
        for st in statements(answers, proj):
            ok = maturity_report.plain(st) in tex
            missing += not ok
            out(f"- {st}" + ("" if ok else " **NOT IN THE PAPER**"))
        out()
    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")
    if missing:
        sys.exit(f"{missing} statements are not in {a.tex}")


if __name__ == "__main__":
    main()
