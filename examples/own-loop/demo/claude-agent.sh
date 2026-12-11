#!/bin/bash
# One iteration of a real agent for the demo: Claude Code, headless, on the
# task in PROMPT.md. Every call uses your Claude quota. DEMO_MODEL chooses
# the model (default haiku). No network tools, no package manager.
prompt=$(cat PROMPT.md)
note="${LOOP_NOTE_FILE:-${ARCHEFLOW_RESUME_NOTE_FILE:-}}"
if [ -n "$note" ] && [ -f "$note" ]; then
  prompt="$prompt"$'\n\n'"$(cat "$note")"
fi
exec claude -p "$prompt" --model "${DEMO_MODEL:-haiku}" --setting-sources project \
  --permission-mode acceptEdits --max-budget-usd "${DEMO_BUDGET_USD:-0.50}" \
  --allowedTools Read Edit Write Glob Grep 'Bash(python3:*)' 'Bash(bash check.sh)' \
  'Bash(git status:*)' 'Bash(git diff:*)' 'Bash(ls:*)' 'Bash(cat:*)' 'Bash(grep:*)' </dev/null
