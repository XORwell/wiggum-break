# The loop-log format

What `wiggum replay` and `wiggum eval` read, written down so that any agent
loop can produce it. With such a log a stop rule can be tried on loops that
already ran, without a model call: `replay` says where the rule would have
stopped each loop and whether the loop went on to pass afterwards.

The `wiggum` binary is in `cli/` of <https://github.com/XORwell/wiggum-break>.
A worked example with a converter and a test is in `example/` beside this
document. This document describes version 0.6.0 of the binary.

If your loop can call a command after each iteration, you do not need this
document: `wiggum step` writes the log for you. This is for loops that
already ran, or that keep a log of their own.

## The idea

A loop is a sequence of iterations. After each one, two things about the
world outside the agent are recorded:

- a **hash of the workspace** (whatever the agent is supposed to change), and
- the **result of a check** (a command that says whether the work is done:
  pass or fail, plus a hash of its output).

The rules compare these from one iteration to the next. They never look at
what the agent did, only at what changed.

## File

- UTF-8, one JSON object per line (JSONL), in the order things happened.
  The reader accepts any stream of JSON values separated by white space.
- One file is one loop. `replay` also takes a directory of such files
  (`*.jsonl`, each a loop, named by its file name) and files in the export
  form described at the end.
- A line that is not JSON makes the file unreadable (exit status 1).

## Event

```json
{"type": "check.result", "data": {"iteration": 3, "passed": false, "output_hash": "9c5bf8f47231ecb8"}}
```

Every event is an object with a string `type` and an object `data`. Events
of a type not listed here are ignored, and so is every field not listed
here: add what you like (`ts`, `run_id`, your own ids).

Four event types matter.

### `workspace.state`

The state of the workspace after an iteration.

| Field | Type | |
|---|---|---|
| `data.iteration` | integer | 0 for the state before the first iteration, then 1, 2, ... |
| `data.hash` | string | Equal strings mean "nothing changed". Any string will do: a git tree id, a checksum of a directory listing, a hash of a document. |

Write one before the loop starts (iteration 0) and one after every
iteration. Without the iteration-0 state the first comparison is between
iterations 1 and 2, and `wiggum:no_progress` fires one iteration later.

What the hash covers decides what counts as progress. The plugin hashes the
git HEAD, the diff against it and every untracked file that is not ignored,
and leaves out the folder its own loop state is written to. If your loop
writes a log or a counter into the workspace in every iteration, leave that
out of the hash or the tree will never look unchanged.

### `check.result`

The result of the check after an iteration.

| Field | Type | |
|---|---|---|
| `data.iteration` | integer | The iteration the check ran after. Optional: without it checks are counted 1, 2, ... |
| `data.passed` | boolean | Use `true` or `false`. Any value other than `false` and `null` counts as passed, a missing field as failed. |
| `data.output_hash` | string or null | Hash of what the check printed. Equal strings mean "the same failure". `null` or missing: this check is never "the same" as another. |
| `data.output_hash_norm` | string | Optional. If present, `replay` reads it instead of `output_hash`. (`eval` reads `output_hash` only.) |
| `data.output_tail` | string | Optional: the end of the output. Read by `--terse-check skip` and by the optional rule `no_count_gain`. |

Hash the output after removing what differs between two runs of the same
failing check, above all durations ("Ran 4 tests in 0.012s"), or two equal
failures will not look equal. The plugin hashes the exit status, a zero byte
and the output with `[0-9]+(\.[0-9]+)? ?(ms|s|sec|secs|seconds)` replaced by
`<T>`.

**Order matters**: write the `workspace.state` of an iteration before its
`check.result`. `replay` evaluates the rules at each `check.result` on the
events up to and including it, as a running loop would.

### `check.initial`

The check before the first iteration, with the fields of `check.result` and
`iteration` 0. Optional. It is not counted by the two default rules; the
optional rules `cycle` and `no_count_gain` use it as the starting point.

### `loop.iteration`

`{"type": "loop.iteration", "data": {"iteration": 1}}`, one per iteration.
Optional: `replay` takes the larger of the number of these events and the
number of `check.result` events as the number of iterations.

### `agent.complete` (optional rules only)

| Field | Type | |
|---|---|---|
| `data.iteration` | integer | |
| `data.message_tail` | string | The end of the agent's last message of the iteration. Read by the optional rules `same_message` and `asks_human`. |
| `data.promised`, `data.promised_strict` | boolean | Whether the agent declared the task complete. Only used for the warning `wiggum:unverified_promise`, which does not stop a loop. |

### Other types

`protect.state` and `resources.state` are read when present (files the agent
must not change, processes and disk space a loop leaves behind). The plugin
and `wiggum step` write them when those settings are on; a log of your own
does not need them. `run.start`, `loop.end`, `wiggum.break` and
`guard.warning` occur in logs the plugin wrote and are ignored by a replay:
a replay computes its own verdicts.

The minimal form above is `schema/replay-event.schema.json`;
`python3 validate.py --events your.jsonl` checks a log against it.

## A complete minimal log

Three iterations; nothing changes in the first two, then the check passes.

```json
{"type": "workspace.state", "data": {"iteration": 0, "hash": "A"}}
{"type": "workspace.state", "data": {"iteration": 1, "hash": "A"}}
{"type": "check.result", "data": {"iteration": 1, "passed": false, "output_hash": "X"}}
{"type": "workspace.state", "data": {"iteration": 2, "hash": "A"}}
{"type": "check.result", "data": {"iteration": 2, "passed": false, "output_hash": "X"}}
{"type": "workspace.state", "data": {"iteration": 3, "hash": "B"}}
{"type": "check.result", "data": {"iteration": 3, "passed": true, "output_hash": "Y"}}
```

`wiggum replay min.jsonl` reports this loop as cut off: the default rules
stop after iteration 2, and the check passed after iteration 3.

## The rules

Default, always on:

- `wiggum:no_progress`: the last `--idle` (default 2) workspace states each
  equal the one before, and the last `--idle` checks failed with the same
  output hash.
- `wiggum:same_failure`: the last `--same` (default 3) checks failed with
  the same output hash, whatever the workspace did.

Optional, switched on with `--rules '{"name": {"turns": N}, ...}'`:

| Name | Fires when, for N iterations in a row and with a failing check | Reads |
|---|---|---|
| `cycle` | workspace and check output went back to a state seen earlier in the loop | `workspace.state`, `check.*` |
| `no_count_gain` | the number of passing tests in the output did not rise above the best seen before (unittest, pytest, jest and vitest summaries) | `output_tail` |
| `same_message` | the agent's message was the same, numbers and commit ids aside | `message_tail` |
| `asks_human` | the agent's message ended in a question or a request for a decision | `message_tail` |

A name that is not in this table is ignored without a message.
`--terse-check skip` keeps `wiggum:same_failure` from counting a failing
check whose `output_tail` is one line without a digit (a check that prints
only `FAIL` looks the same in every iteration, stuck or not).

## Commands

```
wiggum eval LOG                  # verdict of the rules on the whole log, one JSON object
wiggum replay PATH...            # where the rules would have stopped each loop, as a table
wiggum replay --json PATH...     # the same as one JSON object, per loop and in sum
wiggum replay --idle 3 --same 4 --caps 4,6,10 --all PATH...
```

`eval` prints `break`, `guard`, `message`, `fired` (every rule that fired),
`warnings` and `signals` (the streaks the rules were computed from).

`replay` judges a stop from the log alone:

- the check never passed in the log: the iterations after the stop count as
  **saved**;
- the check passed after the stop: the loop is **cut off**, the rule would
  have ended a loop that went on to pass;
- the stop comes at or after the last iteration, or after the first pass: no
  effect.

Fixed caps (`--caps`, default 3, 5 and 8 iterations) are judged the same
way, as the baseline every loop runner has. In `--json`, each loop has
`iterations`, `passed_at`, `stop_at`, `guard`, `effect` (`none`, `saved`,
`cut_off`) and `iterations_saved`.

This only means something for loops that were **not** stopped by such a rule
when they ran. A loop that was ended early says nothing about what would
have come after.

## The export form

A file whose lines are objects without `type` and with an array `events` is
read as one loop per line: `events` is the loop log as above and `run_id`,
if it is a string, names the loop. The files under `data/` of the corpus
have this form; `schema/loop-record.schema.json` describes their other
fields. A file must be of one form: events, or records.

To write this form from your own logs, put each loop's events into one
object: `{"run_id": "my-loop-1", "events": [...]}`.

## Limits of a replay

- A replay answers "where would this rule have stopped these loops", not
  "would the work have been better". A loop the rule cuts off may have
  passed by luck, and a loop it stops early may have needed one more turn.
- The rules see the workspace and the check. A loop that is stuck in a way
  that changes one of them in every iteration (a log file in the tree, a
  time stamp in the check output) is invisible to the default rules until
  that is taken out of the hash.
- A check whose output does not change with progress (one word, or the same
  first failure) makes `wiggum:same_failure` cut off loops that advance.
  `wiggum doctor` warns about such a check before a loop runs.
