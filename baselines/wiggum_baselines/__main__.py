"""Regenerates the comparison: `python -m wiggum_baselines [--root DIR]`.

Writes baselines/results/summary.json and per-loop.jsonl, data/baselines-report.md,
paper/baselines-numbers.tex and paper/baselines-table.tex, then checks that
paper/sec-baselines.tex states no number that was typed by hand. The same for
the candidate rules (design data): baselines/results/candidates.json and
candidates-per-loop.jsonl, data/candidates-report.md,
paper/candidates-numbers.tex, paper/candidates-table.tex and
paper/sec-candidates.tex. Exit status 1 when the harness and `wiggum replay`
disagree or a section fails the check.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import analysis, candidates_report, report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]),
                    help="the wiggum-break repository (default: the one this file is in)")
    a = ap.parse_args()
    root = Path(a.root).resolve()

    results, per_loop, cand, cand_per_loop = analysis.run(root)
    out = root / "baselines" / "results"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")
    (out / "per-loop.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in per_loop))
    (root / "data" / "baselines-report.md").write_text(report.markdown(results))
    numbers = root / "paper" / "baselines-numbers.tex"
    numbers.write_text(report.numbers_tex(results))
    (root / "paper" / "baselines-table.tex").write_text(report.table_tex(results))

    (out / "candidates.json").write_text(json.dumps(cand, indent=1, sort_keys=True) + "\n")
    (out / "candidates-per-loop.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in cand_per_loop))
    (root / "data" / "candidates-report.md").write_text(candidates_report.markdown(cand))
    cand_numbers = root / "paper" / "candidates-numbers.tex"
    cand_numbers.write_text(candidates_report.numbers_tex(cand))
    (root / "paper" / "candidates-table.tex").write_text(candidates_report.table_tex(cand))

    v = results["validation"]
    status = 0
    print(f"wiggum replay against the harness: {v['loops_compared']} loops compared, "
          f"{len(v['loops_differ'])} differ; {v['sums_compared']} sums compared, "
          f"{len(v['sums_differ'])} differ")
    if v["loops_differ"] or v["sums_differ"]:
        print(json.dumps({"loops": v["loops_differ"][:5], "sums": v["sums_differ"]}, indent=1),
              file=sys.stderr)
        status = 1
    if results["codex"].get("stored"):
        print("note: results-remedy/ is not here; the Codex part is the stored one "
              "(data/baselines-codex.json), not computed again", file=sys.stderr)
    if not results["codex"]["available"]:
        print("note: results-remedy/ is not here; the Codex part was not computed and the "
              "section's \\BLCX macros are undefined", file=sys.stderr)
    section = root / "paper" / "sec-baselines.tex"
    if section.exists():
        problems = report.check_section(section, numbers)
        for p in problems:
            print(f"paper/sec-baselines.tex: {p}", file=sys.stderr)
        print(f"paper/sec-baselines.tex: {len(problems)} problems")
        status = status or (1 if problems else 0)
    else:
        print("paper/sec-baselines.tex is not there; nothing to check", file=sys.stderr)
    cv = cand["validation"]
    differ = sum(len(x["loops_differ"]) for x in cv.values())
    print(f"candidate rules, wiggum replay against the harness: {len(cv)} configurations, "
          f"{sum(x['loops_compared'] for x in cv.values())} loops compared, {differ} differ")
    if differ:
        print(json.dumps({k: x["loops_differ"][:3] for k, x in cv.items() if x["loops_differ"]},
                         indent=1), file=sys.stderr)
        status = 1
    dl = cand["first_repeat"]["deloop_differ_in_effect"]
    print(f"first_repeat against the DeLoop port: {cand['first_repeat']['deloop_loops_compared']} "
          f"loops compared, the effect of the stop differs in {dl}")
    status = status or (1 if dl else 0)
    section = root / "paper" / "sec-candidates.tex"
    if section.exists():
        problems = report.check_section(section, cand_numbers, prefix="CD")
        for p in problems:
            print(f"paper/sec-candidates.tex: {p}", file=sys.stderr)
        print(f"paper/sec-candidates.tex: {len(problems)} problems")
        status = status or (1 if problems else 0)
    else:
        print("paper/sec-candidates.tex is not there; nothing to check", file=sys.stderr)
    readme = root / "README.md"
    if readme.exists():
        missing = candidates_report.missing_in_readme(cand, readme.read_text())
        for m in missing:
            print(f"README.md does not state: {m}", file=sys.stderr)
        print(f"README.md: {len(missing)} statements about first_repeat missing")
        status = status or (1 if missing else 0)
    for f in ("data/candidates-report.md", "paper/candidates-numbers.tex",
              "paper/candidates-table.tex", "baselines/results/candidates.json",
              "baselines/results/candidates-per-loop.jsonl"):
        print(f"wrote {f}")
    for f in ("data/baselines-report.md", "paper/baselines-numbers.tex",
              "paper/baselines-table.tex", "baselines/results/summary.json",
              "baselines/results/per-loop.jsonl"):
        print(f"wrote {f}")
    return status


if __name__ == "__main__":
    sys.exit(main())
