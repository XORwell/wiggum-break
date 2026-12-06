---
disable-model-invocation: true
description: "Check the project before a loop: configuration and the check command"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" doctor 2>&1
```

Report the output above to the user as it is. Lines starting with `fail`
mean Wiggum cannot work as configured; lines starting with `warn` name
something that weakens it. If the output says the `wiggum` binary is needed,
say that the doctor is part of the binary (`cargo install --path cli` in the
Wiggum Break repository) and that the hooks work without it.
