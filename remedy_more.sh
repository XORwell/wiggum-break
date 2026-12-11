#!/bin/bash
# More repeats of the remedy series while a series is still running.
#
#   ./remedy_more.sh REPEATS
#
# Starts claude haiku, claude sonnet and codex at once (remedy.sh skips the
# runs that are done) and the two local models after a local series that is
# still running has ended (one GPU). Same settings as remedy_all.sh.
set -u
cd "$(dirname "$0")" || exit 1
reps=${1:?usage: ./remedy_more.sh REPEATS}
export WIGGUM_BIN=${WIGGUM_BIN:-$PWD/cli/target-loop/release/wiggum}
export REMEDY_OPERATOR=oracle PYTHONUNBUFFERED=1
mkdir -p results-remedy/logs
./remedy.sh claude haiku "$reps" >>results-remedy/logs/claude-haiku.log 2>&1 &
./remedy.sh claude sonnet "$reps" >>results-remedy/logs/claude-sonnet.log 2>&1 &
./remedy.sh codex gpt-6.2-sol "$reps" >>results-remedy/logs/codex.log 2>&1 &
( while pgrep -f "remedy.sh local" >/dev/null; do sleep 20; done
  ./remedy.sh local qwen3:14b "$reps" >>results-remedy/logs/local-qwen3-14b.log 2>&1
  ./remedy.sh local qwen3:8b "$reps" >>results-remedy/logs/local-qwen3-8b.log 2>&1 ) &
wait
./remedy_report.py --out data/remedy-report.md >/dev/null
echo "series done: $(ls results-remedy/*/meta.json | wc -l) runs"
