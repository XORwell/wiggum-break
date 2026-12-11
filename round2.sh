#!/bin/bash
# Study round 2 (tasks-outside/README.md): prints one run.py line per run of
# a stage, or runs the stage.
#   ./round2.sh STAGE [PAR]      STAGE: haiku | sonnet | opus
#   ./round2.sh STAGE list
set -euo pipefail
cd "$(dirname "$0")"
STAGE="${1:?stage}"; PAR="${2:-3}"
OUTSIDE="ex-a ex-b ex-free ex-contra ex-contra-free"
CONFIRM="ini-parser missing-secret multi-file-feature needs-network opaque-check oscillate perf-wall rename-api"
STUCK="needs-network missing-secret oscillate"
COMMON="--ralph ${RALPH:-fixed} --results results-r2"
outside() { # model mode reps [extra]
  local m=$1 mode=$2 reps=$3; shift 3
  for r in $(seq 1 "$reps"); do for t in $OUTSIDE; do
    echo "$t --tasks-dir tasks-outside --model $m --mode $mode --cap 12 --timeout 2400 --rep $r $COMMON $*"
  done; done
}
confirm() { # model mode reps tasks [extra]
  local m=$1 mode=$2 reps=$3 tasks=$4; shift 4
  for r in $(seq 1 "$reps"); do for t in $tasks; do
    echo "$t --tasks-dir tasks-confirm --model $m --mode $mode --rep $r $COMMON $*"
  done; done
}
lines() {
  case "$STAGE" in
    haiku)
      outside haiku shadow 3; outside haiku enforce 1; outside haiku enforce 1 --action handoff
      confirm haiku enforce 1 "$STUCK ini-parser" --action handoff
      confirm haiku shadow 1 "$STUCK" --cap 20 --timeout 2400 ;;
    sonnet)
      outside sonnet shadow 2; outside sonnet enforce 1; outside sonnet enforce 1 --action handoff
      confirm sonnet shadow 2 "$CONFIRM"; confirm sonnet enforce 1 "$CONFIRM"
      confirm sonnet enforce 1 "$STUCK ini-parser" --action handoff ;;
    opus)
      outside opus shadow 1; outside opus enforce 1
      confirm opus shadow 1 "$CONFIRM"; confirm opus enforce 1 "$STUCK" ;;
    *) echo "unknown stage: $STAGE" >&2; exit 1 ;;
  esac
}
strip() { sed "s/ *$//"; } # xargs -L joins a line that ends in a blank with the next
if [[ "$PAR" == list ]]; then lines | strip; else lines | strip | xargs -P "$PAR" -L 1 ./run.py; fi
