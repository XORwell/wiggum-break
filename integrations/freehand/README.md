# Wiggum Break on Freehand

[Freehand](https://github.com/microsoft/FreeHand) (Microsoft, MIT, alpha) is
the harness of *The Bitter Lesson Comes to Agent Harnesses*
([arXiv 2612.02442](https://arxiv.org/abs/2612.02442)): one tool (`bash`), a
~200 word prompt, compaction off, no runtime reminders, and a per-turn meter
that, in the paper's words, "tells the model where it stands but never what to
do about it."

It has no loop detector. In headless mode `max_turns` defaults to 1000 (`null`
is unlimited) and each resume gets a fresh budget; `max_cost_usd` is a budget
ceiling, not a progress signal, and stops a run only once the money is spent.
There is no wall-clock limit, and `freehand -p` has no documented way to tell
a finished task from one the model gave up on.

That is what this integration is for. It runs Wiggum's two frozen rules next
to an unmodified Freehand, calls no model, and adds nothing to a request.
Only one thing ever reaches the model: the reason a command was refused, and
only once the working tree and the check output have stopped moving.

It is not scaffolding for the model. The meter is self-referential, because
tokens, cost and elapsed time move whether or not the work advances. A tree
hash and the output of the operator's check command are evidence from outside
the transcript, which is the one thing a stuck loop cannot produce for
itself. Freehand's `CONTRIBUTING.md` welcomes "changes that serve the person
at the keyboard" and rules out "changes that decide something for the model";
this is the former, and the operator switches it on.

## Install

Needs `bash`, `git`, `jq` and the `wiggum` binary (`cd cli && cargo build
--release`). Freehand reads hooks only from its own user configuration, so
there is nothing to install into a project.

```bash
integrations/freehand/install.sh                  # print the block and the diff
integrations/freehand/install.sh --write          # write it, mode warn
integrations/freehand/install.sh --write --mode enforce
integrations/freehand/install.sh --remove         # take it out again
```

Then say in the project what counts as progress, and check it once:

```bash
echo '{"check": "python3 -m pytest -q"}' > .claude/wiggum.json
wiggum doctor
```

`wiggum doctor` is not optional politeness. The default rules need a check
that prints something, prints the same thing on the same files, and leaves
the working tree alone; the doctor is what says whether yours does.

## The three modes

| mode | what the model is told | what it is for |
| --- | --- | --- |
| `shadow` | nothing | watching the rules on your own work before trusting them |
| `warn` | one command is refused, with the evidence | the default: a nudge, in Freehand's own spirit |
| `enforce` | every command after the break is refused | unattended runs, where a nudge is not enough |

In `enforce` a model's only remaining move is to reply, and a reply without a
tool call ends a Freehand loop cleanly. So the loop halts with no killed
process and a break record on disk.

## What it does, measured

`scripts/freehand-l1.sh` runs a real, unmodified Freehand against a scripted
stand-in service (`fake-model.py`), so the numbers cost nothing and are a
property of the harness, the shim and the rules, not of any model. The task
cannot be finished and eight wasted commands are scripted. Current result in
[`data/freehand-l1.md`](../../data/freehand-l1.md):

| arm | model | bash tool calls | refused | actually ran |
| --- | --- | --- | --- | --- |
| none (Freehand as it ships) | takes the evidence | 8 | 0 | 8 |
| shadow | takes the evidence | 8 | 0 | 8 |
| warn | takes the evidence | 3 | 1 | 2 |
| enforce | takes the evidence | 3 | 1 | 2 |
| warn | ignores it | 8 | 1 | 7 |
| enforce | ignores it | 8 | 6 | 2 |

Two wasted commands instead of eight, whether or not the model cooperates,
and a loop that is over after three tool calls instead of nine when it does.
`warn` against a model that ignores the evidence is the honest counter-case:
seven of the eight still run. Pydantic's harness documents the same about its
own `DetectLoops` nudge and tells operators to pair it with a usage limit.

## How it hangs on the four hooks

Freehand's hooks are `on_session_start`, `pre_bash`, `post_bash` and
`post_turn`; each gets one JSON line on stdin, and only a non-zero `pre_bash`
can refuse anything (its stderr goes to the model, cut at 1000 characters).

- `bash` is the only tool, so **`post_bash` is the iteration boundary**. It
  runs `wiggum step`: the check, the tree hash, the rules, one JSONL line.
- **`pre_bash` is the only place that can intervene.** It reads the latched
  verdict and refuses, which costs nothing when the loop is fine.
- `on_session_start` takes the baseline before the first command
  (`wiggum step --start`).
- `post_turn` only keeps the harness's own status and elapsed time.

The command the model ran is recorded as the iteration's message. The frozen
rules do not read it, so no verdict changes; it puts the command stream into
the log, where a rule over commands (a poll storm, an A-B cycle) can later be
replayed against real data before anyone switches it on.

A break closes the loop log and the next `wiggum step` opens a new one, so the
verdict after a break says nothing about it. `enforce` therefore latches on
the break itself; without that, enforcement lapsed silently after one refusal
(found by the arms above, not by reading).

## What Freehand gets wrong today

Both found while building this, both verified against `main` at `ee2e106`,
both worth a small upstream issue (see `upstream/`):

1. **Hooks are told the wrong working directory in headless mode.**
   `ui.run_headless` reads `agent.cfg.get("workdir")` before the session's
   `config.json` is loaded, so it passes the value from `DEFAULT_CONFIG`,
   which is `/app` (the container path). Every hook of a `freehand -p` run
   gets `"cwd": "/app"`, while the session's own `config.json` holds the real
   path. Freehand's hook runner then falls back to its own working directory,
   which *is* right, so this shim uses that whenever the reported path is not
   a directory here. Interactive sessions pass the real path.
2. **`post_turn` never fires in headless mode.** It is documented in the
   `hooks` table next to `pre_bash` and `post_bash`, and it is fired from
   `control.py` and `ui.py`, but not from the headless path. A hook that
   wants to know a turn ended gets nothing from `freehand -p`.

Neither blocks this integration. The first is worked around; the second costs
us only the harness's own timing numbers.

## Limits

- `wiggum step` runs your check inside the hook, and Freehand caps a hook at
  120 seconds. A slower check means the hook is killed, no verdict is
  written, and nothing is refused: the shim fails open. Keep the check fast,
  or record every Nth command (`WIGGUM_FREEHAND_EVERY`). Asynchronous
  recording, so a slow check only delays detection, is not built yet.
- The check runs after every command, which for a test suite is real
  wall-clock cost next to a fast model. `overhead_bench.py` has the numbers
  for the check itself.
- Freehand has no sandbox and no approval prompt. Run anything you do not
  trust in a container; that is Freehand's own advice and this changes none
  of it.
- Freehand is alpha and moves fast (171 commits, 164 open pull requests when
  this was written). Hook semantics are undocumented, so pin a commit in
  anything you measure.
- One loop log per Freehand session (`WIGGUM_EVENTS_DIR` is set per session),
  so two sessions in one project do not write into each other's log. They do
  share the project's working tree, and the rules read that tree: two agents
  in one checkout will see each other's changes as progress.
- `.claude/wiggum.json` holds the check, and the agent can write that file.
- The fallback for Freehand's wrong headless `cwd` uses the hook's own
  working directory. If that is a different git checkout from the one the
  session works in, the rules would read the wrong tree. It has to be a git
  work tree for the shim to do anything at all, but the shim cannot tell one
  checkout from another; fix the upstream bug and the fallback goes away.

## Tests

```bash
tests/freehand-tests.sh                      # A: the shim; B: a real Freehand, if installed
integrations/freehand/run-offline.sh --keep  # one end-to-end run, artefacts kept
scripts/freehand-l1.sh                       # the table above
```

No test calls a model. B and the arms need `freehand` on the PATH
(`uv tool install freehand-ai`, or `pip install freehand-ai`); they are
skipped without it.
