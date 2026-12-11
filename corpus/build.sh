#!/usr/bin/env bash
# Build the releasable corpus of the recorded loops: corpus/dist/.
#
#   corpus/build.sh                           # all six sets
#   CORPUS_LICENSE=cc-by-4.0 corpus/build.sh  # with the licence the author chose
#   CORPUS_SETS=round1,round2,round3 corpus/build.sh   # a subset (no paper numbers written)
#
# Steps, each of which stops the build when it fails:
#   1. scan data/runs/ and print what the export let through (report only)
#   2. build.py build: redact, write data files, tasks.jsonl, card, copies
#   3. scan.py on the result: any hit fails the build
#   4. build.py seal: manifest.json, and paper/corpus-numbers.tex (full build only)
#   5. validate.py: schemas, invariants, checksums
#   6. scan.py again, now over the sealed directory (manifest included)
#   7. scan self-test: planted leaks must be found (tests/scan-selftest.py)
#   8. wiggum replay gives the same result on data/runs/ and on the build,
#      with the default rules and with all optional rules
#   9. the worked example of the loop-log format runs (example/test.sh)
#      (8 and 9 are skipped with a note when the binary is not built)
#
# Nothing is uploaded, committed or sent anywhere. No model is called.
set -euo pipefail
cd "$(dirname "$0")"
ROOT=$(cd .. && pwd)
OUT=${CORPUS_OUT:-$PWD/dist}
SETS=${CORPUS_SETS:-round1,round1-invalid,round2,round3,confirm2,remedy}
ALL=round1,round1-invalid,round2,round3,confirm2,remedy
WIGGUM=${WIGGUM:-$ROOT/cli/target-loop/release/wiggum}
PY=${PYTHON:-python3}

step() { printf '\n== %s\n' "$*"; }

step "1/9 scan of the export (data/runs/), report only"
"$PY" scan.py "$ROOT/data/runs" --no-fail | grep -E 'HIT in|hit\(s\)' || true

step "2/9 build"
"$PY" build.py build --out "$OUT" --sets "$SETS"

step "3/9 scan of the result (fails on any hit)"
"$PY" scan.py "$OUT" --report "$OUT/scan-report.json"

step "4/9 seal"
if [ "$SETS" = "$ALL" ] && [ -z "${CORPUS_OUT:-}" ]; then
  "$PY" build.py seal --out "$OUT" --sets "$SETS" --numbers "$ROOT/paper/corpus-numbers.tex"
else
  "$PY" build.py seal --out "$OUT" --sets "$SETS"
fi

step "5/9 validate"
"$PY" "$OUT/validate.py" "$OUT"

step "6/9 scan of the sealed directory"
"$PY" scan.py "$OUT" --quiet
echo "no hits"

step "7/9 scan self-test"
"$PY" tests/scan-selftest.py

step "8/9 replay: same sums before and after redaction"
if [ -x "$WIGGUM" ]; then
  RULES='{"asks_human":{"turns":2},"same_message":{"turns":2},"cycle":{"turns":2},"no_count_gain":{"turns":3}}'
  for f in "$OUT"/data/*.jsonl; do
    name=$(basename "$f")
    [ "$name" = remedy.jsonl ] && continue
    for rules in null "$RULES"; do
      a=$("$WIGGUM" replay --json --rules "$rules" "$ROOT/data/runs/$name")
      b=$("$WIGGUM" replay --json --rules "$rules" "$f")
      [ "$a" = "$b" ] || { echo "replay differs on $name with rules $rules" >&2; exit 1; }
    done
    echo "$name: identical"
  done
else
  echo "skipped: $WIGGUM is not built (cd cli && CARGO_TARGET_DIR=target-loop cargo build --release)"
fi

step "9/9 worked example (corpus/example/test.sh)"
if [ -x "$WIGGUM" ]; then
  WIGGUM="$WIGGUM" bash example/test.sh | tail -n 1
else
  echo "skipped: $WIGGUM is not built"
fi

echo
echo "built $OUT"
