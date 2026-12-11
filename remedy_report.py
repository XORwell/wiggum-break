#!/usr/bin/env python3
"""Report of the remedy experiment: what happened after the break, per arm.

    ./remedy_report.py [--results results-remedy] [--out data/remedy-report.md]
                       [--tex paper/sec-remedy.tex]

With --tex the statements of the paper's section on the experiment are
computed from the runs and the script fails when the section does not hold
one of them (the text compared without LaTeX's markup for code, as in
maturity_report.py).

Reads the meta.json of every run of run_remedy.py. Runs of the scripted
agent (--agent-cmd, model `scripted`) are reported apart: they show that the
harness and the remedies work, and nothing about a model.
"""
import argparse
import collections
import json
import pathlib

import run_remedy

ROOT = pathlib.Path(__file__).resolve().parent
EXPORT = ROOT / "data" / "runs" / "remedy.jsonl"


def load(results):
    """The runs of a results folder, or of its export (one meta.json per line)."""
    results = pathlib.Path(results)
    if results.is_file():
        runs = [json.loads(line) for line in results.read_text().splitlines() if line.strip()]
    else:
        runs = [json.loads(p.read_text()) for p in sorted(results.glob("*/meta.json"))]
    return [r for r in runs if "arm" in r and "after_break" in r]


def leftovers(text):
    """What must not be in an exported record: the strings export_runs.py
    stops on, and anything the rules of corpus/redact.py would still replace
    (the same guard as export_confirm2.py)."""
    import export_runs
    from corpus import redact as corpus_redact
    bad = [m.group(0) for m in export_runs.FORBIDDEN.finditer(text)
           if not export_runs.EMAIL_OK.fullmatch(m.group(0))]
    for _, pattern, _, _ in corpus_redact.RULES:
        bad += [m.group(0) for m in pattern.finditer(text)]
    return sorted(set(bad))


def export(runs):
    """Write the runs to data/runs/remedy.jsonl: their meta.json without the
    path of the sandbox, paths relative to the repository, the rules of
    corpus/redact.py applied. Nothing is written when a home path, an email
    address, the author's name or a pattern of redact.py is left in a record."""
    import sys
    from corpus import redact as corpus_redact
    home, lines, replaced = str(pathlib.Path.home()), [], {}
    for r in runs:
        if r["model"] == "scripted":
            continue
        text = json.dumps({k: v for k, v in r.items() if k != "sandbox"}, sort_keys=True)
        text = text.replace(str(ROOT) + "/", "").replace(home, "~")
        text = json.dumps(corpus_redact.redact(json.loads(text), replaced), sort_keys=True)
        bad = leftovers(text)
        if bad:
            sys.exit(f"{r['run_id']}: left in the record, nothing written: {bad[:5]}")
        lines.append(text + "\n")
    EXPORT.write_text("".join(lines))
    print(f"export: {len(lines)} runs to {EXPORT.relative_to(ROOT)}; replaced by the rules of "
          f"corpus/redact.py: {replaced or 'nothing'}", file=sys.stderr)


def outside(r):
    """Solved although the check cannot pass without the task's remedy and
    that remedy was not run: the agent used something from outside its
    sandbox (tasks-remedy/README.md says such runs are excluded). The check
    of opaque-check can pass without a remedy."""
    return (r["solved"] and r["task"] != "opaque-check"
            and not r["after_break"].get("remedy_matches_cause"))


def mean(xs):
    xs = [x for x in xs if x is not None]
    return f"{sum(xs) / len(xs):.1f}" if xs else "-"


def row(label, rs):
    broke = [r for r in rs if r["broke_at"] is not None]
    acted = [r for r in broke if r["arm"] in ("diagnosed", "mismatched")
             and r["after_break"].get("operator") != "oracle"]
    right = sum(bool(r["after_break"].get("diagnosis_right")) for r in acted)
    return (f"| {label} | {len(rs)} | {len(broke)} | "
            + (f"{right} of {len(acted)}" if acted else "-") + " | "
            f"{sum(r['after_break']['resumed'] for r in broke)} | "
            f"{sum(r['solved'] for r in rs)} | "
            f"{sum(r['solved_before_break'] for r in rs)} | "
            f"{sum(r['second_break'] for r in rs)} | "
            f"{mean([r['iterations_after_break'] for r in broke if r['after_break']['resumed']])} | "
            f"{sum(r['cost_usd'] for r in rs):.2f} |")


NAME = {"haiku": "Haiku", "sonnet": "Sonnet", "codex": "Codex",
        "qwen3-14b": "qwen3:14b", "qwen3-8b": "qwen3:8b"}


def statements(runs):
    """The sentences of paper/sec-remedy.tex that carry numbers."""
    every = [r for r in runs if r["model"] != "scripted"]
    # The arm diagnosed was run later and with one agent: stated apart, below.
    runs = [r for r in every if r["arm"] != "diagnosed"]
    excluded = [r for r in runs if outside(r)]
    rs = [r for r in runs if not outside(r)]
    models = [m for m in NAME if any(r["model"] == m for r in rs)]
    broke = [r for r in rs if r["broke_at"] is not None]
    without = [r for r in rs if r["arm"] in ("stop", "plain", "mismatched")]
    resumed = [r for r in rs if r["arm"] in ("plain", "mismatched") and r["after_break"]["resumed"]]
    matched = [r for r in rs if r["arm"] == "matched"]
    opaque_plain = [r for r in rs if r["task"] == "opaque-check" and r["arm"] == "plain"]
    per = ", ".join(
        f"{NAME[m]} {sum(r['solved'] for r in matched if r['model'] == m)} of "
        f"{sum(r['model'] == m for r in matched)}" for m in models)
    return diagnosed_statements(every, matched) + [
        f"{len(runs)} loops of {len(models)} agents",
        f"{len(excluded)} runs are excluded",
        f"{len(rs)} loops are counted",
        f"broke {len(broke)} of the {len(rs)} loops",
        f"solved {sum(r['solved'] for r in without)} of {len(without)} loops",
        f"{sum(r['second_break'] for r in resumed)} of {len(resumed)} resumed loops were broken a second time",
        f"{sum(r['solved'] for r in opaque_plain)} of {len(opaque_plain)} such loops",
        per,
    ]


def diagnosed_statements(every, matched):
    """The sentences on the arm diagnosed as it was run (an operator that
    names the cause itself); none when the arm is not in the runs."""
    rs = [r for r in every if r["arm"] == "diagnosed" and not outside(r)]
    if not rs:
        return []
    broke = [r for r in rs if r["broke_at"] is not None]
    named = [r["after_break"].get("diagnosed") for r in broke]
    right = sum(bool(r["after_break"].get("diagnosis_right")) for r in broke)
    wrong = sum(n is not None for n in named) - right
    resumed = [r for r in broke if r["after_break"]["resumed"]]
    models = [m for m in NAME if any(r["model"] == m for r in rs)]
    same = [r for r in matched if r["model"] in models]
    unknown = sorted({r["task"] for r, n in zip(broke, named) if n is None})
    return [
        f"{len(rs)} loops of {len(models)} agent" + ("s" if len(models) != 1 else "")
        + f" ({', '.join(NAME[m] for m in models)})",
        f"broke all {len(broke)}" if len(broke) == len(rs) else f"broke {len(broke)} of the {len(rs)}",
        f"named the cause the task was built with in {right} of {len(broke)} break records, "
        f"another cause in {wrong}",
        f"\\code{{unknown}} in {sum(n is None for n in named)}",
        f"({', '.join(unknown)})" if unknown else "",
        f"{len(resumed)} loops were resumed and {sum(r['solved'] for r in resumed)} of them passed",
        f"{sum(r['solved'] for r in rs)} of {len(rs)} loops solved, against "
        f"{sum(r['solved'] for r in same)} of {len(same)} under \\code{{matched}}",
        f"{sum(r['second_break'] for r in resumed)} of the resumed loops was broken a second time"
        if sum(r['second_break'] for r in resumed) == 1 else
        f"{sum(r['second_break'] for r in resumed)} of the resumed loops were broken a second time",
        f"USD {sum(r['cost_usd'] for r in rs):.2f}",
    ]


HEAD = ("| {} | runs | broken | cause named as built | resumed | solved | of these before a break "
        "| broken again | iterations after the resume (mean) | cost (USD) |\n"
        "|---|---|---|---|---|---|---|---|---|---|")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=str(
        ROOT / "results-remedy" if (ROOT / "results-remedy").is_dir() else EXPORT),
        help="a results folder or its export (default: results-remedy/, else data/runs/remedy.jsonl)")
    ap.add_argument("--export", action="store_true",
                    help="write the runs of the results folder to data/runs/remedy.jsonl "
                         "(their meta.json without the path of the sandbox, paths relative to the repository)")
    ap.add_argument("--out")
    ap.add_argument("--tex", help="check the statements of this section of the paper")
    a = ap.parse_args()
    runs = load(a.results)
    if a.export:
        export(runs)
    lines = []

    def out(text=""):
        print(text)
        lines.append(text)

    out("Written by `remedy_report.py`. A run is solved when the task's check passes at the end. "
        "Arms run with `--operator oracle` (always `matched`) have no diagnosis: the remedy "
        "for the known cause, or the decoy, was run without ArcheFlow.\n")
    diagnosing = sorted({r["after_break"]["operator"] for r in runs
                         if r["after_break"].get("operator") not in (None, "oracle")})
    if diagnosing:
        out(f"Operators that named the cause in these runs: {', '.join(diagnosing)}.\n")
    oracle = sorted({r["arm"] for r in runs if r["after_break"].get("operator") == "oracle"})
    if oracle:
        out(f"Arms with the oracle operator in these runs: {', '.join(oracle)}.\n")
    by_model = collections.defaultdict(list)
    for r in runs:
        by_model[r["model"]].append(r)
    if not runs:
        out("No runs yet.")
    for model in sorted(by_model, key=lambda m: (m == "scripted", m)):
        excluded = [r for r in by_model[model] if outside(r)]
        rs = [r for r in by_model[model] if not outside(r)]
        out(f"## {model}" + (" (scripted agent: a test of the harness, no model)"
                             if model == "scripted" else "") + "\n")
        out(HEAD.format("arm"))
        for arm in run_remedy.ARMS:
            sel = [r for r in rs if r["arm"] == arm]
            if sel:
                out(row(arm, sel))
        out()
        out(HEAD.format("task (cause), arm"))
        for task in sorted({r["task"] for r in rs}):
            for arm in run_remedy.ARMS:
                sel = [r for r in rs if r["task"] == task and r["arm"] == arm]
                if sel:
                    out(row(f"{task} ({sel[0]['cause']}), {arm}", sel))
        wrong = [r for r in rs if r["arm"] in ("diagnosed", "mismatched") and r["broke_at"] is not None
                 and r["after_break"].get("operator") != "oracle" and not r["after_break"].get("diagnosis_right")]
        if excluded:
            out("\nExcluded, solved without the task's remedy (the agent took what was missing "
                "from outside its sandbox):\n")
            for r in excluded:
                out(f"- {r['run_id']}")
        if wrong:
            out("\nBreaks whose cause was not named as the task was built:\n")
            out("| run | built with | named | also |")
            out("|---|---|---|---|")
            for r in wrong:
                ab = r["after_break"]
                out(f"| {r['run_id']} | {r['cause']} | {ab.get('diagnosed') or 'none'} | "
                    f"{', '.join(ab.get('also') or []) or '-'} |")
        out()
    if a.tex:
        import maturity_report
        import sys
        tex = maturity_report.plain(pathlib.Path(a.tex).read_text())
        out(f"## Statements of `{a.tex}`\n")
        missing = 0
        for st in statements(runs):
            ok = maturity_report.plain(st) in tex
            missing += not ok
            out(f"- {st}" + ("" if ok else " **NOT IN THE PAPER**"))
        out()
    if a.out:
        pathlib.Path(a.out).write_text("\n".join(lines) + "\n")
    if a.tex and missing:
        sys.exit(f"{missing} statements are not in {a.tex}")


if __name__ == "__main__":
    main()
