---
disable-model-invocation: true
description: "Set a command Wiggum runs when it breaks a Ralph loop (empty: none)"
argument-hint: "COMMAND (for example: ./scripts/stuck.sh)"
allowed-tools: ["Bash(${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh:*)"]
---

```!
"${CLAUDE_PLUGIN_ROOT}/scripts/wiggum.sh" config --on-break "$ARGUMENTS"
```

Tell the user the command is saved in `.claude/wiggum.json` (or removed, if
it was empty). It runs once per break, with the break record on stdin and
WIGGUM_BREAK_GUARD, WIGGUM_BREAK_MESSAGE, WIGGUM_BREAK_ITERATION,
WIGGUM_BREAK_MODE, WIGGUM_BREAK_RECORD and WIGGUM_LOG set; its result shows
in `/wiggum-break:status`.
If the command contains quotes or `$`, tell the user to put it into
`.claude/wiggum.json` (key `on_break`) instead: this command line passes it
through the shell once.
