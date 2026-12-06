---
disable-model-invocation: true
description: "End the Ralph loop when the check passes: on or off (default off)"
argument-hint: "on|off"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --stop-on-pass "$ARGUMENTS"
```

Report the saved configuration to the user. With `on`, the check is the
completion condition: when it passes after an iteration, Wiggum ends the
Ralph loop as done (in mode `shadow` it only records the pass). Without it
the loop goes on until the agent gives its completion promise or the
iteration limit is reached.
