#!/usr/bin/env bash
# Check every number of the paper against the data and build the PDF.
#
# From a clean checkout, in this order, stopping at the first failure:
#
#   1. build the `wiggum` binary into cli/target-loop/ (never cli/target/:
#      a binary from another build makes the comparisons of the test suite
#      fail, typically with 17 or about 50 failures);
#   2. redraw the two data figures (paper/fig-timelines.tex,
#      paper/fig-tradeoff.tex) from data/runs/;
#   3. the report scripts of the sections kept in files of their own. Each
#      computes its numbers from the export and fails when its section does
#      not state them:
#        sec-round3.tex       round3_report.py
#        sec-extensions.tex   extensions_report.py, maturity_report.py
#        sec-remedy.tex       remedy_report.py (data/runs/remedy.jsonl, the
#                             arm diagnosed included) and diagnose_report.py
#                             (the stored answers of hibbert in
#                             data/diagnose-answers.jsonl; with HIBBERT_BIN
#                             set, hibbert is also run again on the same
#                             break records and every answer has to be the
#                             stored one)
#        sec-confirm2.tex     confirm2_report.py, from results-confirm2/
#                             where the raw runs are, else from the export
#                             data/runs/confirm2.jsonl (every verdict is
#                             the same; the count of loops in the check of
#                             the replay is 28 instead of 30, see
#                             scripts/reproduce-all.sh, step 4); writes
#                             paper/confirm2-{numbers,table}.tex
#   4. the sections whose numbers need the pinned Python environments
#      (sec-baselines.tex and sec-candidates.tex: baselines/run.sh;
#      sec-corpus.tex: corpus/build.sh) are not computed again here, so that
#      this script needs neither uv nor the network. Their number files are
#      in the checkout; this step checks that every file a section inputs is
#      there. scripts/reproduce-all.sh runs those two scripts before this one;
#   5. ./paper_numbers.py: every number of paper/wiggum-break.tex, including
#      what the main text says about the sections of step 3 and 4 (read from
#      the number files those scripts wrote), the test suite
#      (tests/run-tests.sh, in the configuration of a clean checkout) and the
#      two reproductions of the ralph-loop defects; exit status 1 if the text
#      does not state a number the script computes, or if a test fails;
#   6. the abstract as plain text has at most 1920 characters (the limit of
#      arXiv's form);
#   7. pdflatex, three passes, in paper/; an undefined reference or citation
#      is an error.
#
# Nothing here calls a model or the network. Needs python3, jq, git, bash,
# perl, cargo and pdflatex (TeX Live with pgfplots, tikz, listings, xurl,
# booktabs, tabularx, lmodern).
#
# Usage: scripts/build-paper.sh [--skip-tests]
#   --skip-tests   step 5 without the test suite (the numbers are still
#                  checked; the sentence with the count of tests is not)
#
# Writes: paper/wiggum-break.pdf, the two figure files, paper/confirm2-*.tex
# and the reports in data/ (paper-numbers.md, round3-analysis.md,
# extensions.md, maturity.md, remedy-report.md, diagnose-report.md,
# confirm2-report.md). In a checkout whose data and text agree, the tracked
# ones come out unchanged.

set -euo pipefail
cd "$(dirname "$0")/.."

tests=--tests
case "${1:-}" in
  --skip-tests) tests= ;;
  '') ;;
  *) echo "usage: scripts/build-paper.sh [--skip-tests]" >&2; exit 2 ;;
esac

for tool in python3 jq git perl cargo pdflatex; do
  command -v "$tool" > /dev/null || { echo "error: $tool is not installed" >&2; exit 1; }
done

step() { printf '\n== %s\n' "$*"; }

step "1. wiggum binary (cli/target-loop)"
(cd cli && CARGO_TARGET_DIR=target-loop cargo build --release)
export WIGGUM_BIN="$PWD/cli/target-loop/release/wiggum"
[ -x "$WIGGUM_BIN" ] || { echo "error: $WIGGUM_BIN was not built" >&2; exit 1; }

step "2. data figures"
./paper_figures.py

step "3. numbers of the sections in their own files"
./round3_report.py > /dev/null
python3 extensions_report.py > /dev/null
./maturity_report.py > /dev/null
echo "round 3, extensions, maturity: the sections state the computed numbers"
# The export, not a local results-remedy/ folder: the export is what a
# clean checkout has, and the report is the same from either.
./remedy_report.py --results data/runs/remedy.jsonl --out data/remedy-report.md \
  --tex paper/sec-remedy.tex > /dev/null
./diagnose_report.py --out data/diagnose-report.md --tex paper/sec-remedy.tex > /dev/null
echo "remedy, diagnosis (stored answers): the section states the computed numbers"
if [ -n "${HIBBERT_BIN:-}" ]; then
  ./diagnose_report.py --verify > /dev/null
  echo "diagnosis: hibbert ($HIBBERT_BIN) gives the stored answers again"
else
  echo "diagnosis: HIBBERT_BIN is not set, hibbert was not run again (the stored answers are used)"
fi
if [ -d results-confirm2 ]; then
  ./confirm2_report.py > /dev/null
else
  ./confirm2_report.py --export data/runs/confirm2.jsonl > /dev/null
fi
echo "confirm2: the report is written, the section uses only numbers it computes"

step "4. files the sections input"
for sec in round3 baselines candidates confirm2 extensions inspect remedy corpus; do
  f="paper/sec-$sec.tex"
  [ -f "$f" ] || { echo "error: $f is missing" >&2; exit 1; }
  grep -qE "\\\\input\{sec-$sec\}" paper/wiggum-break.tex || {
    echo "error: paper/wiggum-break.tex does not input sec-$sec" >&2; exit 1; }
  # Files the section reads: \input{name} and \include{name}, relative to paper/.
  while IFS= read -r name; do
    [ -f "paper/$name" ] || [ -f "paper/$name.tex" ] || {
      echo "error: $f inputs '$name', which is not in paper/ (run the script that writes it: baselines/run.sh, corpus/build.sh or confirm2_report.py)" >&2
      exit 1
    }
  done < <(sed 's/\(^\|[^\\]\)%.*/\1/' "$f" | grep -oE '\\(input|include)\{[^}]+\}' | sed -E 's/^[^{]*\{//; s/\}$//')
  echo "sec-$sec.tex: there, with every file it inputs"
done

step "5. numbers of the main text${tests:+, test suite, reproductions}"
# shellcheck disable=SC2086  # $tests is one flag or nothing
./paper_numbers.py $tests

step "6. length of the abstract"
python3 - <<'PY'
import pathlib
import re
import sys

LIMIT = 1920  # arXiv's form
t = pathlib.Path("paper/wiggum-break.tex").read_text()
t = t[t.index("\\begin{abstract}") + len("\\begin{abstract}"):t.index("\\end{abstract}")]
t = re.sub(r"(?<!\\)%.*", "", t)
t = re.sub(r"\\(?:code|emph)\{([^{}]*)\}", r"\1", t)
t = t.replace("\\%", "%").replace("\\_", "_").replace("~", " ").replace("``", '"').replace("''", '"')
t = re.sub(r"\s+", " ", t).strip()
if "\\" in t:
    sys.exit(f"error: the abstract holds a command this check does not know: {t[t.index(chr(92)):][:30]}")
print(f"abstract: {len(t)} characters as plain text (limit {LIMIT})")
if len(t) > LIMIT:
    sys.exit(f"error: the abstract is {len(t) - LIMIT} characters too long for arXiv's form")
PY

step "7. pdflatex"
(
  cd paper
  for pass in 1 2 3; do
    pdflatex -interaction=nonstopmode -halt-on-error wiggum-break.tex > /dev/null || {
      echo "error: pdflatex failed in pass $pass; the end of paper/wiggum-break.log:" >&2
      tail -n 40 wiggum-break.log >&2
      exit 1
    }
  done
  if grep -nE "LaTeX Warning: (Reference|Citation) .* undefined|There were undefined references|multiply defined" wiggum-break.log; then
    echo "error: undefined or multiply defined references (see above)" >&2
    exit 1
  fi
)
pages=$(grep -oE 'Output written on wiggum-break.pdf \([0-9]+ pages' paper/wiggum-break.log | grep -oE '[0-9]+' || true)
echo "built paper/wiggum-break.pdf (${pages:-?} pages); every checked number is in the text"
