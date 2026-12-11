#!/bin/bash
# The remedy experiment on this machine: every agent of the series, each in
# its own background process, without ArcheFlow (REMEDY_OPERATOR=oracle).
#
#   ./remedy_all.sh [REPEATS=1]
#
# claude haiku, claude sonnet and codex run side by side (different services);
# the two local models run one after the other (one GPU). Logs:
# results-remedy/logs/<agent>-<model>.log. Runs that are done are skipped, so
# a higher REPEATS continues the series. Needs the wiggum binary 0.5
# (WIGGUM_BIN, default cli/target-loop/release/wiggum).
set -u
cd "$(dirname "$0")" || exit 1
reps=${1:-1}
export WIGGUM_BIN=${WIGGUM_BIN:-$PWD/cli/target-loop/release/wiggum}
export REMEDY_OPERATOR=oracle PYTHONUNBUFFERED=1
mkdir -p results-remedy/logs
./remedy.sh claude haiku "$reps" >>results-remedy/logs/claude-haiku.log 2>&1 &
./remedy.sh claude sonnet "$reps" >>results-remedy/logs/claude-sonnet.log 2>&1 &
./remedy.sh codex gpt-6.2-sol "$reps" >>results-remedy/logs/codex.log 2>&1 &
# qwen3-coder:30b was tried and dropped: it does not fit a 12 GB card and
# every session ran into the time limit (tasks-remedy/README.md).
( ./remedy.sh local qwen3:14b "$reps" >>results-remedy/logs/local-qwen3-14b.log 2>&1
  ./remedy.sh local qwen3:8b "$reps" >>results-remedy/logs/local-qwen3-8b.log 2>&1 ) &
wait
./remedy_report.py --out data/remedy-report.md >/dev/null
echo "series done: $(ls results-remedy/*/meta.json | wc -l) runs"
