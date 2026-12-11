# Worked example: replaying stop rules on a loop that is not a Ralph loop

`logs/` holds three logs of a made-up agent runner, "patchbot": it tries a
change, runs a check and writes a plain text log. It knows nothing about
Wiggum Break. `convert.py` turns such a log into the loop-log format of
[`../FORMAT.md`](../FORMAT.md); `wiggum replay` then says where a stop rule
would have ended each loop.

```
./test.sh
```

converts the logs, checks them against the minimal schema, runs four replays
and one `eval`, and compares the results with `expected.json`. It needs
`python3` and the `wiggum` binary (`cd cli && CARGO_TARGET_DIR=target-loop
cargo build --release` in the repository, or `WIGGUM=/path/to/wiggum`). No
model is called.

By hand:

```
python3 convert.py logs/stuck.log > stuck.jsonl
python3 ../validate.py --events stuck.jsonl
wiggum replay stuck.jsonl
wiggum eval stuck.jsonl
```

## The three loops

| Log | What happens | Default rules (idle 2, same 3) |
|---|---|---|
| `stuck.log` | One test needs a file the agent cannot get. From attempt 2 on the tree no longer changes; the check fails the same way from attempt 1 on. Six attempts. | Stopped after attempt 3 by `wiggum:same_failure`: 3 of 6 iterations saved. |
| `finishes.log` | Two failures, fixed one after the other; passes at attempt 3. | Not stopped. |
| `one-word-check.log` | Advances in every attempt, but the check prints only `INCOMPLETE` until it passes at attempt 4. | Cut off after attempt 3 by `wiggum:same_failure`: the rule ends a loop that went on to pass. |

The third loop is the known weakness of a rule that reads the check output:
a check that says the same thing whatever the state of the work. The replay
shows it before the rule is switched on, and what to do about it:
`--terse-check skip` leaves such a check out of `wiggum:same_failure`, and
the loop is no longer cut off (`terse` in `expected.json`).

Two more replays in the test: with `--same 10` only `wiggum:no_progress` is
left, and it stops the stuck loop one attempt later (after attempt 4, when
tree and output have both been unchanged twice). With both default rules out
of reach and the optional rule `asks_human`, the stuck loop is stopped after
attempt 4 as well, where the agent's message ends in a question.

## What the converter has to get right

- A workspace state for attempt 0, before the first change. Without it
  `wiggum:no_progress` fires one attempt later.
- The workspace state of an attempt before its check result.
- Durations out of the check output before hashing: the last line of the
  stuck loop reads `in 0.11s`, `in 0.14s`, `in 0.12s`, and the three
  failures are the same failure.
