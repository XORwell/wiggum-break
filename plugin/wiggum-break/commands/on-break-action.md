---
disable-model-invocation: true
description: "What a Wiggum break does: stop (end the turn) or handoff (one more turn with a handover instruction)"
argument-hint: "stop|handoff"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --on-break-action "$ARGUMENTS"
```

Report the saved configuration to the user. With `handoff`, a break ends the
Ralph loop and gives Claude one more turn with an instruction that points to
the break record; at most `handoff_max` (default 1) per session. The
instruction can be changed with the `handoff_instruction` key in
`.claude/wiggum.json`.
