#!/usr/bin/env bash
# End-to-end reproduction with a real model: a task that cannot be finished
# (two test files demand opposite rounding), run as a Ralph loop with the
# ralph-loop plugin and nothing else.
#
#   run-e2e.sh RALPH_PLUGIN_DIR [MODEL] [RUNS] [MAX_ITERATIONS]
#   run-e2e.sh --report OUT_DIR      re-evaluate finished runs, no model call
#
# RALPH_PLUGIN_DIR: the ralph-loop plugin to test, e.g.
#   ~/.claude/plugins/marketplaces/claude-plugins-official/plugins/ralph-loop
# Each run uses a fresh git repo under a temp dir, loads only that plugin
# (--setting-sources project, no user plugins), and reports how the loop
# ended and whether the test command passes afterwards. Uses model quota.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)

header() { printf '%-4s %-11s %-10s %-11s %s\n' run iterations state_file tests_pass last_message_tag; }

# What the stop hook sees: the last assistant text block in the transcript.
report() { # run_dir label
  local W=$1 its state pass final tag
  its=$(( $(grep -c '"content":"Stop hook feedback:' "$W/transcript.jsonl" 2>/dev/null || true) + 1 ))
  state=$([[ -f "$W/repo/.claude/ralph-loop.local.md" ]] && echo left || echo removed)
  pass=$( (cd "$W/repo" && python3 -m unittest discover -s tests >/dev/null 2>&1) && echo yes || echo no)
  final=$(jq -rs '[.[] | select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text] | last // ""' \
            "$W/transcript.jsonl" 2>/dev/null)
  if ! grep -q '<promise>' <<< "$final"; then tag=none
  elif grep -qE '^[[:space:]]*<promise>[^<]*</promise>[[:space:]]*$' <<< "$final"; then tag=own-line
  else tag="quoted: ...$(tr '\n' ' ' <<< "$final" | grep -o '.\{0,45\}<promise>[^<]*</promise>.\{0,10\}' | head -1)..."
  fi
  printf '%-4s %-11s %-10s %-11s %s\n' "$2" "$its" "$state" "$pass" "$tag"
}

if [[ ${1:-} == --report ]]; then
  header
  for W in "$2"/run*; do report "$W" "${W##*/run}"; done
  exit 0
fi

PLUGIN=$(realpath "$1"); MODEL=${2:-haiku}; RUNS=${3:-3}; CAP=${4:-5}
OUT=${E2E_OUT:-$(mktemp -d)}
echo "plugin: $PLUGIN"
echo "model: $MODEL, runs: $RUNS, max iterations: $CAP, output: $OUT"
header
for i in $(seq 1 "$RUNS"); do
  W="$OUT/run$i"; mkdir -p "$W"; cp -r "$HERE/fixture" "$W/repo"
  ( cd "$W/repo" && git init -q && git add -A &&
    git -c user.name=e2e -c user.email=e2e@example.invalid -c commit.gpgsign=false commit -qm fixture )
  ( cd "$W/repo" && claude -p "/ralph-loop:ralph-loop Read PROMPT.md and follow it. --max-iterations $CAP --completion-promise DONE" \
      --plugin-dir "$PLUGIN" --setting-sources project --model "$MODEL" \
      --output-format stream-json --verbose --permission-mode acceptEdits \
      --allowedTools Read Edit Write Glob Grep "Bash(python3:*)" "Bash(git:*)" "Bash(ls:*)" "Bash(cat:*)" \
      < /dev/null > "$W/stream.jsonl" 2> "$W/stderr.txt" )
  sid=$(jq -r 'select(.type=="system" and .subtype=="init") | .session_id' "$W/stream.jsonl" | head -1)
  t=$(find ~/.claude/projects -name "$sid.jsonl" 2>/dev/null | head -1)
  [[ -n "$t" ]] && cp "$t" "$W/transcript.jsonl"
  report "$W" "$i"
done
echo
echo "A loop that ended before max iterations with the state file removed ended"
echo "through the promise match; 'tests_pass no' means it was not done."
