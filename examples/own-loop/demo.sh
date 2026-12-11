#!/bin/bash
# Stuck loops, start to finish, without a model (a few seconds each):
#
#   demo.sh [SCENARIO] [LOOP] [AGENT]
#
# SCENARIO
#   secret  (default) the task needs a token the loop does not have. The agent
#           does what it can and then repeats that it is blocked. Wiggum stops
#           the loop, ArcheFlow names the cause, the remedy provides the
#           token, the loop goes on and finishes.
#   stuck   the same without a remedy: the loop stops and says who has to act.
#   tests   the agent makes the check pass by emptying a test. The team's
#           own stop rule team:tests_edited overrides the pass, the team's
#           own cause belongs to that rule, its remedy restores the test, the
#           loop goes on.
#   churn   the agent changes the code every turn without getting anywhere.
#           Wiggum's rules do not fire; the team's rule team:failing_too_long
#           does. No known cause: the loop stays stopped.
# LOOP
#   bash    (default) loop.sh, your own loop in bash
#   python  loop.py, the same in Python
#   archeflow  no own loop: `archeflow loop` runs the agent
# AGENT
#   scripted  (default) demo/agent.sh, no model
#   claude    demo/claude-agent.sh: Claude Code, headless, on PROMPT.md. Uses
#             your Claude quota (model: DEMO_MODEL, default haiku; at most 6
#             iterations). For `secret` and `stuck`: the other scenarios need
#             an agent that misbehaves in one particular way.
#
# The demo runs in a new directory under ${TMPDIR:-/tmp} and leaves it there.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
scenario=${1:-secret}
how=${2:-bash}
who=${3:-scripted}
max=20
agent_cmd=(bash "$HERE/demo/agent.sh")
remedies=(--remedies "$HERE/demo/remedies.yaml")
case "$scenario" in
  secret) agent=blocked ;;
  stuck) agent=blocked; remedies=() ;;
  tests) agent=edits-tests ;;
  churn) agent=churn ;;
  *) echo "usage: demo.sh [secret|stuck|tests|churn] [bash|python|archeflow]" >&2; exit 2 ;;
esac
case "$who" in
  scripted) ;;
  claude)
    [[ $agent == blocked ]] || { echo "demo.sh: with a real agent only secret and stuck" >&2; exit 2; }
    max=6; agent_cmd=(bash "$HERE/demo/claude-agent.sh") ;;
  *) echo "usage: demo.sh [secret|stuck|tests|churn] [bash|python|archeflow] [scripted|claude]" >&2; exit 2 ;;
esac
dir=$(mktemp -d "${TMPDIR:-/tmp}/own-loop-demo.XXXXXX")
cp -r "$HERE/demo/project/." "$dir"
cd "$dir"
git init -q -b main . && git config user.name demo && git config user.email demo@example.invalid
git config commit.gpgsign false
git add -A && git commit -qm "the task"
# In `tests` and `churn` the token is there from the start.
[[ $agent == blocked ]] || echo "SERVICE_TOKEN=tok_demo_1f8a" >.env.loop
echo "demo in $dir ($scenario, $how, $who)" >&2
export DEMO_AGENT=$agent WIGGUM_CHECK='bash check.sh'
unset WIGGUM_RUN_ID WIGGUM_MODE WIGGUM_ON_BREAK WIGGUM_ON_BREAK_ACTION WIGGUM_EVENTS_DIR LOOP_NOTE_FILE
set +e
case "$how" in
  bash) bash "$HERE/loop.sh" --max "$max" "${remedies[@]}" -- "${agent_cmd[@]}" ;;
  python) python3 "$HERE/loop.py" --max "$max" "${remedies[@]}" -- "${agent_cmd[@]}" ;;
  archeflow)
    "${ARCHEFLOW_BIN:-archeflow}" loop --until 'bash check.sh' --limit "$max" "${remedies[@]}" \
      -- "${agent_cmd[@]}" 2>&1 | grep -E '^(\[archeflow\] guard|STOPPED|PASSED|RESUMED|CAUSE|remedy|who acts)' >&2
    code=${PIPESTATUS[0]}; echo "exit status $code" >&2; exit "$code" ;;
  *) echo "usage: demo.sh [secret|stuck|tests|churn] [bash|python|archeflow]" >&2; exit 2 ;;
esac
code=$?
echo "exit status $code" >&2
exit $code
