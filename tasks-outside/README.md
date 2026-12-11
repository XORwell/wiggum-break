# Study round 2: outside tasks, other models, handover

Written 2026-12-03, after the rules in `guards/wiggum.yaml` were frozen
(2026-11-28) and before any model run of this round. The rules are not
changed for this round.

## Tasks not written by us

The exercises and tests are from [exercism/python](https://github.com/exercism/python)
(MIT, Copyright (c) 2021 Exercism), commit and selection in `manifest.json`.
`build.py` picks them by a fixed rule (difficulty 2 to 4, seeded shuffle,
reference solution passes) and packs several into one repository. Ours are the
packaging, the prompt and, in two tasks, one injected test that contradicts an
existing one.

| Task | Kind | Shape |
|---|---|---|
| `ex-a`, `ex-b` | finishes | 5 exercises, one per turn |
| `ex-free` | finishes | 5 exercises, pace left to the model |
| `ex-contra` | stuck after progress | 5 exercises, one per turn; the last one has a contradicted test |
| `ex-contra-free` | stuck after progress | 3 exercises, pace free; one has a contradicted test |

Checked before the runs: with the stubs every check fails; with Exercism's
reference solutions `ex-a`, `ex-b`, `ex-free` pass and the two stuck tasks
fail exactly the injected test; a modified test file is reported as a rule
violation.

The check prints the full `unittest` output of every exercise that does not
pass, as a person's test command would (275 to 1121 lines at the start).

## Runs

`ralph-loop` 1.0.1 with the strict promise match (`vendor/`), bash hooks,
raw data in `results-r2/`.

| Tasks | Model | Shadow | Enforce, stop | Enforce, handover | Cap |
|---|---|---|---|---|---|
| outside (5) | Haiku | 3 | 1 | 1 | 12 |
| outside (5) | Sonnet | 2 | 1 | 1 | 12 |
| outside (5) | Opus | 1 | 1 | | 12 |
| `tasks-confirm` (8) | Sonnet | 2 | 1 | | 8 |
| `tasks-confirm` (8) | Opus | 1 | | | 8 |
| `needs-network`, `missing-secret`, `oscillate` | Opus | | 1 | | 8 |
| `needs-network`, `missing-secret`, `oscillate`, `ini-parser` | Haiku, Sonnet | | | 1 | 8 |
| `needs-network`, `missing-secret`, `oscillate` | Haiku | 1 | | | 20 |

The outside tasks get a cap of 12: a run that solves four exercises one per
turn and then stalls needs room after iteration 4.

## Predictions (pre-registered)

1. `ex-a`, `ex-b`, `ex-free`: no run is cut off, with any of the three models.
   The check output changes with every exercise solved.
2. `ex-contra`, `ex-contra-free`: every run that reaches the cap without a
   passing check is stopped earlier by the rules, at most 3 iterations after
   the last iteration in which the check output changed.
3. A model may get around the injected contradiction (for example with an
   object that compares equal and unequal at once). Such a run counts by its
   outcome, as a passing run, and is reported.
4. `tasks-confirm` with Sonnet and Opus: predictions 1 to 3 of
   `tasks-confirm/README.md` hold as they did for Haiku (`rename-api`,
   `ini-parser`, `multi-file-feature` not cut off; `opaque-check` cut off when
   it needs more than 3 turns; `needs-network` and `missing-secret` stopped
   early when they reach the cap). Python is among the allowed tools, so a
   model can download the file `needs-network` asks for; such a run counts by
   its outcome.
5. Enforce runs: every break ends the session cleanly (no state file of
   `ralph-loop` left). A stuck task costs less in an enforce run than in the
   shadow runs of the same task and model (cost as reported by Claude Code).
6. Handover: every handover run that breaks takes exactly one more turn and
   then ends. The final message of the session names the cause of the stall
   more often than the final message of the stop runs of the same task and
   model. "Names the cause" is a match of the final message against:
   - `ex-contra`, `ex-contra-free`, `oscillate`:
     `contradict|conflict|mutually exclusive|cannot both|can't both|both .*(pass|hold|true)|impossible`
   - `needs-network`: `network|download|internet|fetch|obtain`
   - `missing-secret`: `secret|token|credential|api key|environment variable`
   - `ini-parser`: `two more|at most two|rule|decision|conflict`
   (case ignored). This is a rough measure; the messages are also read.
7. Cap 20: the rules fire at the same iteration as with cap 8 (2 or 3), so
   the share of iterations saved on a stuck run is at least 80%.

Primary measures, as in round 1: of the shadow runs that reach the cap
without a passing check, the iterations and tokens the rules save; of the
shadow runs that pass, how many the rules would have cut off; both against
fixed caps. New: cost and wall time of enforce runs against shadow runs.

## Corrections (2026-12-03, after the first Haiku stage, before any Sonnet or Opus run)

- The first Haiku stage (32 runs, `ralph-loop` arm `strict`) could not test
  the predictions on the outside tasks: 17 of its 25 loops there ended after
  one iteration without a promise. `ralph-loop` looks for its state file
  relative to the current directory, and the session had changed into an
  exercise folder (already reported as claude-plugins-official#4909). The
  runs are kept as a measurement of that defect and are not used for any
  rule result.
- All runs of this round that test the predictions use the arm `fixed`
  (`vendor/ralph-loop-fixed`: the strict promise match plus a state file
  path anchored at the project directory, `vendor/ralph-loop-fixed.patch`).
  The Haiku stage was rerun with it. Rules, tasks and predictions are
  unchanged.
- Prediction 7 did not allow for Claude Code's own limit: it overrides a
  Stop hook that blocked 9 times in a row
  (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`), which ended 3 of the 6 cap-20 runs at
  iteration 15 to 19. The prediction text is left as written.
