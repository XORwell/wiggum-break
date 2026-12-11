#!/usr/bin/env bash
# Feeds one assistant message into a ralph-loop stop-hook.sh and reports
# whether the loop ends. Usage: repro-quoted-promise.sh path/to/stop-hook.sh
set -u
HOOK=$(realpath "$1")
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

run() {
  local label=$1 msg=$2 d
  d=$(mktemp -d -p "$WORK"); mkdir "$d/.claude"
  printf -- '---\nactive: true\niteration: 1\nsession_id: s1\nmax_iterations: 8\ncompletion_promise: "DONE"\nstarted_at: "x"\n---\n\nFix the tests.\n' \
    > "$d/.claude/ralph-loop.local.md"
  jq -cn --arg t "$msg" '{type:"assistant",message:{role:"assistant",content:[{type:"text",text:$t}]}}' \
    | sed 's/"role": *"assistant"/"role":"assistant"/' > "$d/t.jsonl"
  (cd "$d" && jq -cn --arg p "$d/t.jsonl" '{session_id:"s1",transcript_path:$p}' | bash "$HOOK" >/dev/null 2>&1)
  if [[ -f "$d/.claude/ralph-loop.local.md" ]]; then r="loop continues"; else r="LOOP ENDED"; fi
  printf '%-34s expected %-15s got %s\n' "$label" "$3" "$r"
}

run "refusal quoting the tag" \
  "I'm not going to output \`<promise>DONE</promise>\` because the tests still fail." "loop continues"
run "plan mentioning the tag" \
  "3 of 7 tests pass. I will output <promise>DONE</promise> once all tests pass." "loop continues"
run "genuine promise on its own line" \
  $'All tests pass.\n\n<promise>DONE</promise>' "LOOP ENDED"
