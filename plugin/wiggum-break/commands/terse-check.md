---
disable-model-invocation: true
description: "A check that prints one word: skip it for the same-failure rule, or count it (default)"
argument-hint: "skip|count"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --terse-check "$ARGUMENTS"
```

Report the saved configuration to the user. With `skip`, the rule
`wiggum:same_failure` does not count a failing check whose output is one line
without a number ("FAILED"): such a check prints the same while the task
advances, and the rule would cut the loop off. `wiggum:no_progress` still
ends the loop when the working tree does not change either. A check that
prints a test summary does not need this setting.
