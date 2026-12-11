#!/usr/bin/env bash
# Regenerates the comparison of Wiggum's two frozen rules with published
# stuck/loop detectors, from the recorded loops, and the replay of the
# candidate rules (terse_check, first_repeat, a count in the check output) on
# the same loops, which is design data. No model is called.
#
# Reads:   data/runs/*.jsonl (the study export)
#          results-remedy/ (raw Codex sessions; not in git; when the directory
#          is not there the Codex part is taken from data/baselines-codex.json,
#          the counts stored at the last run that had it)
#          cli/target-loop/release/wiggum (for the cross-check with
#          `wiggum replay`)
# Writes:  data/baselines-report.md
#          data/baselines-codex.json (only with results-remedy/)
#          paper/baselines-numbers.tex, paper/baselines-table.tex
#          baselines/results/summary.json, baselines/results/per-loop.jsonl
#          data/candidates-report.md
#          paper/candidates-numbers.tex, paper/candidates-table.tex
#          baselines/results/candidates.json, candidates-per-loop.jsonl
#          baselines/out/ (LaTeX check, not in git)
# Steps:   1. install the pinned environment (uv, from baselines/uv.lock;
#             needs network the first time, for the Python packages only)
#          2. run the tests (the upstream code is the pinned code; the
#             adapters behave as upstream does; the port of the rules agrees
#             with `wiggum replay`)
#          3. replay every detector and every candidate rule, write the
#             reports and the numbers, and check that paper/sec-baselines.tex
#             and paper/sec-candidates.tex state no number by hand
#          4. compile the two sections in a small document (if pdflatex is
#             there)
# Exit status 1 when a test fails, the harness and `wiggum replay` disagree
# (for the frozen rules or for a candidate configuration), first_repeat and
# the DeLoop port differ in the effect of a stop, or a section does not pass
# its checks.
#
# Usage: baselines/run.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"

if [ ! -x "$root/cli/target-loop/release/wiggum" ]; then
  echo "missing cli/target-loop/release/wiggum; build it with:" >&2
  echo "  (cd cli && CARGO_TARGET_DIR=target-loop cargo build --release)" >&2
  exit 1
fi

cd "$here"
uv sync --frozen --quiet
uv run --frozen pytest -q
uv run --frozen python -m wiggum_baselines --root "$root"
"$here/texcheck.sh"
