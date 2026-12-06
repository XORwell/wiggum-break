---
disable-model-invocation: true
description: "Set the check command Wiggum runs after every Ralph iteration (exit 0 = done)"
argument-hint: "COMMAND (for example: npm test)"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --check "$ARGUMENTS"
```

Tell the user the check is saved in `.claude/wiggum.json` and applies to the
next `/ralph-loop`. The check runs after every iteration; it should exit 0
exactly when the task is done, and it should not take long.
