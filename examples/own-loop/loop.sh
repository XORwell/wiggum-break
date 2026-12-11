#!/bin/bash
# Your own agent loop with Wiggum Break and ArcheFlow, in bash.
#
#   export WIGGUM_CHECK='python3 -m pytest -q'        # the loop is done when this passes
#   loop.sh [--max N] [--guards FILE]... [--remedies FILE] -- AGENT [ARGS...]
#
# Runs AGENT until the check passes. After every iteration `wiggum step`
# looks at the working tree and the check output and stops a loop that makes
# no progress. Your own stop rules (guard files: the project's
# .archeflow/guards/ and --guards FILE) are evaluated by ArcheFlow on the log
# Wiggum writes; the most severe one that fires stops the loop the same way.
# A hard rule of yours stops the loop even when the check passes, so a rule
# like "the tests were not changed" cannot be passed by changing the tests.
# Then `archeflow break act` says why the loop was stopped and, if you wrote
# a remedy for that cause, runs it; the loop goes on once, and AGENT finds a
# note about what happened in the file $LOOP_NOTE_FILE. The remedies are read
# once, before AGENT runs: what the agent writes into a remedy file during
# the loop is not run.
#
# AGENT is one iteration of your loop: any command. What it prints is taken
# as the agent's last message. Run this in the git working tree the agent
# works on.
#
# Exit status: 0 the check passes, 1 --max iterations without a pass,
# 3 stopped (stuck, and nothing more to do about it here), 2 usage.
set -u
WIGGUM="${WIGGUM_BIN:-wiggum}"
ARCHEFLOW="${ARCHEFLOW_BIN:-archeflow}"
max=20
guards=()
remedies=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --max) max=${2:?--max needs a number}; shift 2 ;;
    --guards) guards+=(--guards "${2:?--guards needs a file}"); shift 2 ;;
    --remedies) remedies=(--remedies "${2:?--remedies needs a file}"); shift 2 ;;
    --) shift; break ;;
    *) echo "usage: loop.sh [--max N] [--guards FILE]... [--remedies FILE] -- AGENT [ARGS...]" >&2; exit 2 ;;
  esac
done
[[ $# -gt 0 ]] || { echo "loop.sh: no agent command after --" >&2; exit 2; }
command -v jq >/dev/null || { echo "loop.sh: needs jq" >&2; exit 2; }
command -v "$WIGGUM" >/dev/null || { echo "loop.sh: wiggum not found (WIGGUM_BIN)" >&2; exit 2; }

# Wiggum works on the directory in CLAUDE_PROJECT_DIR; here that is this one.
step() { CLAUDE_PROJECT_DIR="$PWD" "$WIGGUM" step "$@"; }
passed() { [[ "$(jq -r .passed <<<"$1")" == true ]]; }
# Are there stop rules besides Wiggum's two?
own_rules() {
  command -v "$ARCHEFLOW" >/dev/null || return 1
  [[ ${#guards[@]} -gt 0 ]] || compgen -G ".archeflow/guards/*" >/dev/null
}

message=$(mktemp)
frozen=$(mktemp) # the remedies as they are now, outside the tree the agent works in
trap 'rm -f "$message" "$frozen"' EXIT
if command -v "$ARCHEFLOW" >/dev/null; then
  "$ARCHEFLOW" break remedies "${remedies[@]}" --freeze "$frozen" >/dev/null ||
    { echo "loop.sh: the remedies could not be read" >&2; exit 2; }
fi

out=$(step --start) || { echo "loop.sh: wiggum step --start failed" >&2; exit 2; }
if passed "$out"; then echo "the check passes already"; exit 0; fi

unset LOOP_NOTE_FILE
for ((i = 1; i <= max; i++)); do
  "$@" >"$message" # one iteration of your agent
  out=$(step --message-file "$message"); code=$?
  passes=false; passed "$out" && passes=true
  if [[ $code -ne 3 ]] && own_rules; then
    # The same log, your rules: exit status 1 when one of them stops the loop.
    log=$(jq -r .log <<<"$out")
    verdict=$("$ARCHEFLOW" guards check "$(basename "$log" .jsonl)" --events-dir "$(dirname "$log")" \
      --defaults none "${guards[@]}" --format json)
    case $? in
      0) ;;
      1) # A passing check is overridden by a hard rule only. Wiggum records
        # the break of your rule as it records its own.
        if [[ $passes == false || "$(jq -r .decision.severity <<<"$verdict")" == hard ]]; then
          out=$(step --break "$(jq -r .decision.guard <<<"$verdict")" --reason "$(jq -r .decision.message <<<"$verdict")")
          code=$?; passes=false
        fi ;;
      *) echo "loop.sh: the stop rules could not be evaluated" >&2; exit 2 ;;
    esac
  fi
  if [[ $passes == true ]]; then echo "the check passes after $i iterations"; exit 0; fi
  [[ $code -eq 3 ]] || continue # 3: the loop is broken

  record=$(jq -r .record <<<"$out")
  echo "stopped after iteration $i by $(jq -r .guard <<<"$out"): $(jq -r .message <<<"$out")" >&2
  if ! command -v "$ARCHEFLOW" >/dev/null; then
    echo "break record: $record" >&2
    exit 3
  fi
  # Why was it stopped? If there is a remedy for that cause, run it.
  act=$("$ARCHEFLOW" break act "$record" --frozen-remedies "$frozen" --format json)
  if [[ $? -ne 0 ]]; then # no cause named, no remedy for it, or the remedy failed
    "$ARCHEFLOW" break diagnose "$record" >&2
    exit 3
  fi
  echo "cause: $(jq -r .cause <<<"$act"). remedy applied: $(jq -r .remedy.description <<<"$act")" >&2
  # Go on, once per loop: Wiggum refuses a second resume.
  out=$(step --start --resume) || { echo "$(jq -r .message <<<"$out")" >&2; exit 3; }
  if passed "$out"; then echo "the check passes after the remedy"; exit 0; fi
  # .claude/ is not part of the tree Wiggum watches.
  jq -r .note <<<"$act" >.claude/wiggum/resume-note.md
  export LOOP_NOTE_FILE="$PWD/.claude/wiggum/resume-note.md"
done
echo "no pass after $max iterations" >&2
exit 1
