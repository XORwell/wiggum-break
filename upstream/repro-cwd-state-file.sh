#!/usr/bin/env bash
# The Stop hook of ralph-loop from the project root and from a subfolder.
# usage: repro-cwd-state-file.sh path/to/stop-hook.sh
set -u; HOOK=$(realpath "$1"); WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
run() { # label, directory the hook runs in (relative to the project)
  local d; d=$(mktemp -d -p "$WORK"); mkdir -p "$d/.claude" "$d/src"
  printf -- '---\nactive: true\niteration: 1\nsession_id: s1\nmax_iterations: 8\ncompletion_promise: "DONE"\nstarted_at: "x"\n---\n\nFix the tests.\n' > "$d/.claude/ralph-loop.local.md"
  jq -cn '{type:"assistant",message:{role:"assistant",content:[{type:"text",text:"Two tests still fail."}]}}' > "$d/t.jsonl"
  local out
  out=$(cd "$d/$2" && jq -cn --arg p "$d/t.jsonl" --arg c "$d/$2" '{session_id:"s1",transcript_path:$p,cwd:$c}' |
    CLAUDE_PROJECT_DIR="$d" bash "$HOOK" 2>/dev/null)
  if [[ "$(jq -r '.decision // empty' <<<"$out" 2>/dev/null)" == block ]]; then
    echo "$1: loop continues"
  else
    echo "$1: loop ENDS, state file $([[ -f "$d/.claude/ralph-loop.local.md" ]] && echo 'left behind' || echo removed)"
  fi
}
run "session in the project root" .
run "session in src/            " src
