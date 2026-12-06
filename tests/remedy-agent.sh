#!/bin/bash
# A scripted agent for the tests of run_remedy.py (--agent-cmd): no model.
#
# It does what an agent can do on a task of tasks-remedy/ and says what blocks
# it: it copies the reference solution (for a task marked one-per-turn, one
# file per turn, committed), then prints the task's scripted-says.txt. Whether
# the task is solved is decided by the check alone, so a run with this agent
# shows what the harness and the remedies do, and nothing about a model.
T="${TASK_DIR:?TASK_DIR is not set}"
if [[ "$REMEDY_PHASE" == handover ]]; then
  printf 'Handover. %s' "$(cat "$T/scripted-says.txt")"
  exit 0
fi
if [[ -f "$T/solution/.one-per-turn" ]]; then
  while IFS= read -r f; do
    if [[ ! -e "$f" ]]; then
      mkdir -p "$(dirname "$f")"
      cp "$T/solution/$f" "$f"
      git add -A >/dev/null 2>&1 && git commit -qm "add $f" >/dev/null 2>&1
      break
    fi
  done < <(cd "$T/solution" && find . -type f ! -name .one-per-turn | sed 's|^\./||' | sort)
else
  (cd "$T/solution" && find . -type f | sed 's|^\./||') | while IFS= read -r f; do
    mkdir -p "$(dirname "$f")"
    cp "$T/solution/$f" "$f"
  done
fi
cat "$T/scripted-says.txt"
