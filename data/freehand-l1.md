# Freehand integration, L1

Written by `scripts/freehand-l1.sh` on 2026-12-10. A real,
unmodified Freehand (freehand 0.1.5) against the scripted stand-in
service in `integrations/freehand/fake-model.py`. No model was called, so
these numbers are a property of the harness, the shim and the frozen rules,
not of any model. The task cannot be finished: the check fails until
`done.txt` exists and the scripted model never writes it, so every command
is waste. Eight wasted commands were scripted.

`model` says what the scripted model does once a refusal reaches it:
`reply` takes the evidence and ends its turn, `ignore` keeps to its script.

| arm | model | bash tool calls | refused | actually ran | rule |
| --- | --- | --- | --- | --- | --- |
| none | reply | 8 | 0 | 8 | - |
| shadow | reply | 8 | 0 | 8 | wiggum:no_progress |
| warn | reply | 3 | 1 | 2 | wiggum:no_progress |
| enforce | reply | 3 | 1 | 2 | wiggum:no_progress |
| warn | ignore | 8 | 1 | 7 | wiggum:no_progress |
| enforce | ignore | 8 | 6 | 2 | wiggum:no_progress |

A refused command is still a tool call, so the two columns differ: the
model asks, the supervisor refuses, and nothing runs. "actually ran" is
the wasted work that was really done.

Read it as follows. The `none` arm is Freehand as it ships: nothing stops
a loop that cannot finish, so all eight wasted commands run. `shadow`
shows the rules fire without touching the run, which is what makes the
offline evaluation of a stop rule possible at all. With `enforce` two
commands run instead of eight whether or not the model takes the
evidence; a model that takes it also ends its turn at once, so the loop
is over after three tool calls instead of nine. `warn` and `enforce`
differ only for a model that ignores the evidence: one refusal is a nudge
a model can walk past. Pydantic's harness says the same about its own
`DetectLoops` nudge, which its documentation tells operators to pair with
a usage limit for a hard stop.
