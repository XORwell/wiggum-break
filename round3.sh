#!/bin/bash
# Study round 3 (ROUND3.md): plain loops with other agents. Prints one
# run_plain.py line per run of an agent, or runs them.
#   ./round3.sh AGENT [PAR]      AGENT: codex | agy | claude
#   ./round3.sh AGENT list
# Repetition by repetition, so that an account limit leaves whole repetitions.
set -euo pipefail
cd "$(dirname "$0")"
AGENT="${1:?agent}"; PAR="${2:-3}"
OUTSIDE="ex-a ex-b ex-free ex-contra ex-contra-free"
CONFIRM="ini-parser missing-secret multi-file-feature needs-network opaque-check oscillate perf-wall rename-api"
ENFORCE="needs-network missing-secret"
case "$AGENT" in codex|agy) REPS=3 ;; claude) REPS=1 ;; *) echo "unknown agent: $AGENT" >&2; exit 1 ;; esac
lines() {
  for r in $(seq 1 "$REPS"); do
    for t in $CONFIRM; do echo "$t --agent $AGENT --tasks-dir tasks-confirm --mode shadow --cap 8 --rep $r"; done
    for t in $OUTSIDE; do echo "$t --agent $AGENT --tasks-dir tasks-outside --mode shadow --cap 12 --timeout 1800 --rep $r"; done
  done
  for t in $ENFORCE; do echo "$t --agent $AGENT --tasks-dir tasks-confirm --mode enforce --cap 8 --rep 1"; done
}
# A run that is already complete is not repeated; one that ended in an agent
# error is.
todo() {
  while read -r line; do
    set -- $line
    id=$(./run_plain.py "$@" --print-run-id)
    f="results-r3/$id/meta.json"
    if [[ -f "$f" ]] && ! grep -q '"ended_by": "agent_error"' "$f"; then continue; fi
    echo "$line"
  done
}
if [[ "$PAR" == list ]]; then lines; else lines | todo | xargs -P "$PAR" -L 1 ./run_plain.py || true; fi
