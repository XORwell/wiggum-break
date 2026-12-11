#!/usr/bin/env bash
# Reproduce everything the paper states, from the recorded loops to the PDF.
#
# Runs, in this order, and stops at the first failure:
#    1. the `wiggum` binary       cli/target-loop/release/wiggum
#    2. scripts/redact-runs.py --check
#                                 data/runs/ holds nothing the redaction
#                                 rules of corpus/redact.py would replace
#    3. baselines/run.sh          other frameworks' detectors and the
#                                 candidate rules replayed on data/runs/ ->
#                                 data/baselines-report.md,
#                                 data/candidates-report.md,
#                                 paper/baselines-*.tex, paper/candidates-*.tex
#    4. confirmation round        ./confirm2_report.py --selftest (the
#                                 analysis on logs with known verdicts); where
#                                 the raw runs are (results-confirm2/, not in
#                                 git), ./export_confirm2.py writes
#                                 data/runs/confirm2.jsonl again and the two
#                                 sources are compared: the report from the
#                                 export has to be the report from the raw
#                                 runs, but for the line that names the
#                                 source and the count of loops replayed in
#                                 the validation (the export keeps no events
#                                 of the two loops that ended in an agent
#                                 error). The report itself is written by
#                                 step 8
#    5. corpus/build.sh           the releasable corpus, schema check and
#                                 privacy scan -> corpus/dist/,
#                                 paper/corpus-numbers.tex
#    6. corpus/example/test.sh    the replay format on a non-Ralph loop
#    7. integrations/inspect/run-tests.sh   the Inspect AI port on a mock model
#    8. scripts/build-paper.sh    every section against the data (round 3,
#                                 extensions, remedy and diagnosis, confirm2),
#                                 the main text, the test suite, the PDF
#    9. scripts/build-arxiv-bundle.sh   self-contained arXiv source, test-built
#   10. optional checks with the sibling tools, each only when its variable
#       is set (they are separate repositories and are not changed):
#         HIBBERT_BIN    the test suite once more with hibbert, so that the
#                        checks that hand a break to it run (step 8 already
#                        ran `diagnose_report.py --verify` with it)
#         ARCHEFLOW_BIN  the test suite with ArcheFlow, as above
#         FRINK_DIR      frink's scripts/check-against-study.sh on this
#                        checkout; the number of values compared has to be
#                        the one the paper's appendix states
#
# Needs: bash, git, jq, perl, python3, uv, cargo, pdflatex. Network only for
# `uv sync` on the first run (pinned lock files). No model is called and
# nothing is uploaded, committed or pushed.
#
# The corpus is built with the licence the author chose for the loop data,
# CC BY 4.0 (docs/publication-plan.md); CORPUS_LICENSE overrides it. The
# licence is written into corpus/dist/ only, which is not in git.
#
# Two runs in a row leave the same files: every generated file depends on the
# inputs only.
#
# Usage: scripts/reproduce-all.sh
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

step() { printf '\n######## %s\n' "$*"; }

step "1/10 wiggum binary (cli/target-loop)"
(cd cli && CARGO_TARGET_DIR=target-loop cargo build --release)
export WIGGUM_BIN="$root/cli/target-loop/release/wiggum"

step "2/10 scripts/redact-runs.py --check"
scripts/redact-runs.py --check

step "3/10 baselines/run.sh"
baselines/run.sh

step "4/10 confirmation round: self-test, export"
./confirm2_report.py --selftest
if [ -d results-confirm2 ]; then
  ./export_confirm2.py
  tmp=$(mktemp -d "${TMPDIR:-/tmp}/wiggum-confirm2.XXXXXX")
  trap 'rm -rf "$tmp"' EXIT
  mkdir "$tmp/raw" "$tmp/export"
  ./confirm2_report.py --out "$tmp/raw/report.md" --paper "$tmp/raw" > /dev/null 2>&1
  ./confirm2_report.py --export data/runs/confirm2.jsonl --out "$tmp/export/report.md" \
    --paper "$tmp/export" > /dev/null 2>&1
  # Two differences are expected and are taken out before the comparison:
  # the report names its source, and the validation of the replay counts the
  # loops with an event log, which the export does not keep for the two
  # loops that ended in an agent error (30 from the raw runs, 28 from the
  # export; neither loop is judged). Everything else has to be the same.
  for d in raw export; do
    sed -i -E '3s/^Written by `confirm2_report.py` from `[^`]+`/Written by `confirm2_report.py` from SOURCE/;
               s/: [0-9]+ loops with a recorded check, /: N loops with a recorded check, /' "$tmp/$d/report.md"
    sed -i -E 's/^(\\newcommand\{\\CCVALloops\})\{[0-9]+\}/\1{N}/' "$tmp/$d/confirm2-numbers.tex"
  done
  diff -r "$tmp/raw" "$tmp/export" > /dev/null || {
    echo "error: the confirm2 report from the export differs from the one from results-confirm2/:" >&2
    diff -r "$tmp/raw" "$tmp/export" | head -n 20 >&2
    exit 1
  }
  echo "confirm2: exported; the report from the export is the report from the raw runs (but for its source line and the count of replayed loops)"
else
  [ -f data/runs/confirm2.jsonl ] || { echo "error: data/runs/confirm2.jsonl is missing" >&2; exit 1; }
  echo "confirm2: results-confirm2/ is not here; the export data/runs/confirm2.jsonl is used as it is"
fi

step "5/10 corpus/build.sh"
CORPUS_LICENSE="${CORPUS_LICENSE:-cc-by-4.0}" corpus/build.sh

step "6/10 corpus/example/test.sh"
corpus/example/test.sh

step "7/10 integrations/inspect/run-tests.sh"
integrations/inspect/run-tests.sh

step "8/10 scripts/build-paper.sh"
scripts/build-paper.sh

step "9/10 scripts/build-arxiv-bundle.sh"
scripts/build-arxiv-bundle.sh

step "10/10 optional checks with the sibling tools"
suite() {  # $1: what is checked; the environment decides which binaries the suite sees
  local out
  out=$(bash tests/run-tests.sh 2>&1) || { echo "$out" | tail -n 30 >&2; echo "error: the test suite failed ($1)" >&2; exit 1; }
  echo "$out" | grep -E '^passed [0-9]+, failed 0$' > /dev/null || {
    echo "$out" | tail -n 30 >&2; echo "error: the test suite reports a failure ($1)" >&2; exit 1; }
  echo "test suite, $1: $(echo "$out" | grep -E '^passed ')"
}
if [ -n "${HIBBERT_BIN:-}" ] || [ -n "${ARCHEFLOW_BIN:-}" ]; then
  [ -z "${HIBBERT_BIN:-}" ] || [ -x "$HIBBERT_BIN" ] || { echo "error: HIBBERT_BIN=$HIBBERT_BIN is not a program" >&2; exit 1; }
  [ -z "${ARCHEFLOW_BIN:-}" ] || [ -x "$ARCHEFLOW_BIN" ] || { echo "error: ARCHEFLOW_BIN=$ARCHEFLOW_BIN is not a program" >&2; exit 1; }
  suite "with${HIBBERT_BIN:+ hibbert}${ARCHEFLOW_BIN:+ archeflow}"
else
  echo "HIBBERT_BIN and ARCHEFLOW_BIN are not set: the checks of the test suite that need them were skipped"
fi
if [ -n "${FRINK_DIR:-}" ]; then
  out=$(STUDY_DIR="$root" "$FRINK_DIR/scripts/check-against-study.sh" 2>&1) || {
    echo "$out" | tail -n 40 >&2; echo "error: frink differs from the study" >&2; exit 1; }
  values=$(echo "$out" | sed -nE 's/^([0-9]+) values compared.*/\1/p')
  echo "$out" | grep -q '^AGREEMENT' || { echo "$out" | tail -n 20 >&2; echo "error: frink reports no agreement" >&2; exit 1; }
  stated=$(printf '%s' "$values" | sed -E ':a;s/^([0-9]+)([0-9]{3})/\1,\2/;ta')
  grep -q "loop, for the rules that both implement: $stated values compared, no" paper/wiggum-break.tex || {
    echo "error: frink compared $values values; the appendix of the paper states another number" >&2; exit 1; }
  echo "frink: $values values compared, every one the same; the appendix states that number"
else
  echo "FRINK_DIR is not set: frink was not run against this checkout"
fi

printf '\nall ten steps passed\n'
