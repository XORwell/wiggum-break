#!/bin/bash
# Run every task REPS times with one model, PAR runs at a time.
#   ./batch.sh [MODEL] [REPS] [PAR] [extra run.py arguments...]
#   TASKS=tasks-confirm ./batch.sh ...   another task folder
set -euo pipefail
cd "$(dirname "$0")"
MODEL="${1:-haiku}"; REPS="${2:-3}"; PAR="${3:-4}"; shift $(( $# < 3 ? $# : 3 ))
for rep in $(seq 1 "$REPS"); do
  for task in "${TASKS:-tasks}"/*/; do
    [ -f "$task/task.json" ] || continue
    line="$(basename "$task") --tasks-dir ${TASKS:-tasks} --model $MODEL --rep $rep $*"
    echo "${line% }"  # xargs -L joins a line that ends in a blank with the next
  done
done | xargs -P "$PAR" -L 1 ./run.py
