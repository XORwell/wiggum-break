---
disable-model-invocation: true
description: "Name files the agent must not change in a loop (a git pathspec, for example tests/); empty: none"
argument-hint: "PATHSPEC"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --protect "$ARGUMENTS"
```

Report the saved configuration to the user. The files the pathspec names are
hashed before the first iteration and after each one. A changed, added or
removed file breaks the loop with `wiggum:protected_changed`, also when the
check passes. The command saves one pathspec; several go into the `protect`
list of `.claude/wiggum.json`, for example `["tests/", "check.sh"]`.
