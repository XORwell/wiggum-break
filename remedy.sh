#!/bin/bash
# The remedy experiment: every task of tasks-remedy/ under every arm.
#
#   ./remedy.sh AGENT MODEL [REPEATS=3] [TASK...]
#   ./remedy.sh --pilot AGENT MODEL   # 2 tasks x the arms x 1, to see whether
#                                     # breaks and remedies work as built
#
# AGENT is claude, codex or local (run_remedy.py). Who acts after the break is
# REMEDY_OPERATOR: hibbert (a separate tool, HIBBERT_BIN; it names the cause
# from the break record without a model and runs the task's remedy for it),
# archeflow (the default; needs an ArcheFlow with `break act`) or oracle (the
# cause is taken from the task, nothing is diagnosed). Arms: REMEDY_ARMS,
# default "stop plain diagnosed mismatched"; with the oracle "stop plain
# matched mismatched". The run id does not name the operator, so
#
#   REMEDY_OPERATOR=hibbert ./remedy.sh claude haiku 2
#
# on a results folder that holds the oracle series runs only what is missing
# there: the arm diagnosed, 5 tasks x 2.
#
# Without a model: REMEDY_DRY=1 prints the runs that would be started and
# starts none; REMEDY_AGENT_CMD=CMD runs them with a scripted agent in place
# of the model (run_remedy.py --agent-cmd; the run ids then say `scripted`).
#
# 5 tasks x 4 arms x REPEATS runs (60 with the default). Every run is a real
# model loop; nothing here starts without being called. Claude runs use the
# CLI's login, not the API key. A run that is done (meta.json) is skipped, so
# the script can be started again after a stop. Report: ./remedy_report.py
set -u
cd "$(dirname "$0")" || exit 1
pilot=0; [[ "${1:-}" == --pilot ]] && { pilot=1; shift; }
agent=${1:?usage: ./remedy.sh [--pilot] AGENT MODEL [REPEATS] [TASK...]}
model=${2:?usage: ./remedy.sh [--pilot] AGENT MODEL [REPEATS] [TASK...]}
operator=${REMEDY_OPERATOR:-archeflow}
if [[ $operator == oracle ]]; then arms=${REMEDY_ARMS:-stop plain matched mismatched}
else arms=${REMEDY_ARMS:-stop plain diagnosed mismatched}; fi
results=${REMEDY_RESULTS:-results-remedy}
if [[ $pilot == 1 ]]; then
  reps=1; tasks=(missing-secret opaque-check)
else
  reps=${3:-3}; shift 2; shift 2>/dev/null
  tasks=("$@"); [[ ${#tasks[@]} -gt 0 ]] || tasks=(missing-secret needs-data missing-sdk opaque-check contradiction)
fi
for rep in $(seq 1 "$reps"); do
  for task in "${tasks[@]}"; do
    for arm in $arms; do
      [[ -f "$results/STOP-$agent" ]] && { echo "stopped: $results/STOP-$agent" >&2; exit 1; }
      args=("$task" --arm "$arm" --agent "$agent" --model "$model" --rep "$rep" --operator "$operator" --results "$results")
      [[ -n "${REMEDY_AGENT_CMD:-}" ]] && args+=(--agent-cmd "$REMEDY_AGENT_CMD")
      [[ $arm == diagnosed && $operator == oracle ]] && continue
      id=$(./run_remedy.py "${args[@]}" --print-run-id) || exit 1
      [[ -f "$results/$id/meta.json" ]] && continue # done already
      [[ -n "${REMEDY_DRY:-}" ]] && { echo "would run: ./run_remedy.py ${args[*]}"; continue; }
      ./run_remedy.py "${args[@]}" || echo "FAILED: $id" >&2
    done
  done
done
