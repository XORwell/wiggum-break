---
disable-model-invocation: true
description: "Set the Wiggum mode: enforce (end stuck loops), shadow (record only) or off"
argument-hint: "enforce|shadow|off"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --mode "$ARGUMENTS"
```

Report the saved configuration to the user.
