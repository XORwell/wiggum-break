---
disable-model-invocation: true
description: "Show what Wiggum recorded for the current or last Ralph loop"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" status
```

Report the output above to the user as it is. If it says there is no check,
explain that Wiggum needs a check command (`/wiggum-break:check <command>`) to
judge progress.
