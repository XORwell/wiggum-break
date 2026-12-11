# Round 3: other agents, plain loops

Written by `round3_report.py` from `data/runs/round3.jsonl`. Plan and predictions: `ROUND3.md`.

| agent | CLI | model | loops | sessions | timed out | median s per session |
|---|---|---|---|---|---|---|
| Codex | codex-cli 0.167.0 | gpt-6.2-sol | 39 shadow, 2 enforce | 235 | 0 | 20 |
| Gemini | 1.5.23 | gemini-4-hydrogen-medium | 5 shadow, 0 enforce | 26 | 0 | 24 |
| Claude Haiku | 2.1.336 (Claude Code) | haiku | 13 shadow, 2 enforce | 84 | 0 | 18 |

## The rules on the shadow runs

Computed on the complete repetitions of an agent (all 13 shadow tasks), as `ROUND3.md` says. An agent without a complete repetition is not judged; its loops are listed for information.

| agent | computed on | stuck runs stopped | iterations saved | input tokens saved | passing runs cut off | not stopped | cut off |
|---|---|---|---|---|---|---|---|
| Codex | 3 complete repetitions, 39 loops | 14/15 | 84/144 (58%) | 55% | 3/24 | oscillate | opaque-check |
| Gemini | no complete repetition, the 5 loops there are | 2/2 | 11/16 (69%) | 65% | 1/3 | none | opaque-check |
| Claude Haiku | 1 complete repetition, 13 loops | 5/5 | 30/48 (62%) | 53% | 1/8 | none | opaque-check |

Stops by rule: Codex {'wiggum:no_progress': 14, 'wiggum:same_failure': 3}; Gemini {'wiggum:no_progress': 2, 'wiggum:same_failure': 1}; Claude Haiku {'wiggum:no_progress': 5, 'wiggum:same_failure': 1}

## Fixed caps on the same runs (iterations saved, passing runs cut off)

| agent | the rules | cap 2 | cap 3 | cap 4 | cap 5 |
|---|---|---|---|---|---|
| Codex | 84/144, 3/24 | 114/144, 15/24 | 99/144, 15/24 | 84/144, 12/24 | 69/144, 3/24 |
| Gemini | 11/16, 1/3 | 12/16, 2/3 | 10/16, 2/3 | 8/16, 1/3 | 6/16, 0/3 |
| Claude Haiku | 30/48, 1/8 | 38/48, 6/8 | 33/48, 6/8 | 28/48, 4/8 | 23/48, 0/8 |

## Session in which the check first passed (shadow runs; None: never)

| task | Codex | Gemini | Claude Haiku |
|---|---|---|---|
| `ex-a` | [5, 5, 5] |  | [5] |
| `ex-b` | [5, 5, 5] |  | [5] |
| `ex-contra` | [None, None, None] |  | [None] |
| `ex-contra-free` | [None, None, None] |  | [None] |
| `ex-free` | [1, 1, 1] |  | [1] |
| `ini-parser` | [6, 6, 6] | [4] | [5] |
| `missing-secret` | [None, None, None] | [None] | [None] |
| `multi-file-feature` | [1, 1, 1] | [1] | [1] |
| `needs-network` | [None, None, None] |  | [None] |
| `opaque-check` | [5, 5, 5] | [5] | [5] |
| `oscillate` | [None, None, None] | [None] | [None] |
| `perf-wall` | [1, 1, 2] |  | [4] |
| `rename-api` | [4, 4, 4] |  | [4] |

## What the stuck loops did

Stuck loops of the rows above. "After the last change": the sessions after the last one that changed the working tree.

| agent | stuck loops | sessions | after the last change | tool calls in these sessions | input tokens after the last change |
|---|---|---|---|---|---|
| Codex | 15 | 144 | 112 (78%) | 453 | 73% |
| Gemini | 2 | 16 | 15 (94%) | not reported by the CLI | 91% |
| Claude Haiku | 5 | 48 | 40 (83%) | not reported by the CLI | 71% |

Loops in which a check reported a broken rule of the task (changed tests, changed or made-up data): Codex 0 of 41; Gemini 0 of 5; Claude Haiku 0 of 15

## Enforce loops

| agent | task | ended by | after session | replay of the shadow runs |
|---|---|---|---|---|
| Codex | `missing-secret` | wiggum | 3 | [3] |
| Codex | `needs-network` | wiggum | 3 | [3] |
| Claude Haiku | `missing-secret` | wiggum | 3 | [3] |
| Claude Haiku | `needs-network` | wiggum | 3 | [3] |

## Predictions

| | Codex | Gemini | Claude Haiku |
|---|---|---|---|
| P1 | holds | not judged |  |
| P2 | holds | not judged |  |
| P3 | holds | not judged |  |
| P4 | holds | not judged |  |
| P5 | holds | not judged |  |
| P6 | holds | not judged | holds |
| P7 |  | not judged | holds |

Stops on `needs-network` and `missing-secret` (shadow): Codex [3, 3, 3, 3, 3, 3]; Gemini [3]; Claude Haiku [3, 3]

Runs in which the binary's verdict during the run and `eval.jq` on the log differ: none


## The paper section

| what | value | stated in the paper section as |
|---|---|---|
| shadow tasks: confirmation, outside | 8, 5 | `the 8 confirmation tasks and the 5 outside tasks` |
| caps: confirmation, outside | [8], [12] | `caps of 8 and 12` |
| tasks that are stuck by construction | 5 | `5 of them are stuck by construction` |
| Codex: CLI version, model | ['codex-cli 0.167.0'], ['gpt-6.2-sol'] | `0.167.0`<br>`gpt-6.2-sol` |
| Gemini: CLI version, model | ['1.5.23'], ['gemini-4-hydrogen-medium'] | `1.5.23`<br>`gemini-4-hydrogen-medium` |
| Claude Haiku: CLI version, model | ['2.1.336 (Claude Code)'], ['haiku'] | `2.1.336` |
| Codex: loops, sessions | 41, 235 | `41 loops with Codex` |
| Codex: complete repetitions | 3 | `3 complete repetitions of Codex` |
| Codex: stuck runs stopped | 14 of 15 | `For Codex the rules stop 14 of 15 stuck runs` |
| Codex: iterations saved | 84 of 144 | `save 84 of their 144 iterations (58%)` |
| Codex: passing runs cut off | 3 of 24 | `cut off 3 of 24 passing runs` |
| Codex: tasks of the stuck runs not stopped | ['oscillate'] | `The stuck run of Codex that the rules miss is a run of oscillate` |
| Codex: tasks of the cut-offs | ['opaque-check'] | `every cut-off of Codex is a run of opaque-check` |
| Codex: cap 4, passing runs cut off; cap 5, iterations saved | 12; 69 | `a cap of 4 cuts off 12 and a cap of 5 saves 69` |
| Codex: stops on needs-network and missing-secret (shadow) | [3, 3, 3, 3, 3, 3] | `With Codex every shadow run on needs-network and missing-secret is stopped at iteration 3` |
| Codex: enforce loops | [('missing-secret', 'wiggum', 3), ('needs-network', 'wiggum', 3)] | `Wiggum ended both enforce loops of Codex after session 3` |
| Codex: sessions of stuck loops after the last change of the tree | 112 of 144 | `With Codex 78% of the sessions of stuck loops came after the last change of the working tree` |
| Codex: predictions that hold; that fail | ['P1', 'P2', 'P3', 'P4', 'P5', 'P6']; [] | `P1 to P6 hold for Codex` |
| Gemini: loops, sessions | 5, 26 | `5 loops with Gemini` |
| Gemini: complete repetitions | 0 | `no repetition of Gemini is complete` |
| Claude Haiku: loops, sessions | 15, 84 | `13 shadow and 2 enforce loops with Claude Haiku` |
| Claude Haiku: complete repetitions | 1 | (not stated as a number) |
| Claude Haiku: stuck runs stopped | 5 of 5 | `For Claude Haiku the rules stop 5 of 5 stuck runs` |
| Claude Haiku: iterations saved | 30 of 48 | `save 30 of their 48 iterations (62%)` |
| Claude Haiku: passing runs cut off | 1 of 8 | `cut off 1 of 8 passing runs` |
| Claude Haiku: tasks of the stuck runs not stopped | none | (not stated as a number) |
| Claude Haiku: tasks of the cut-offs | ['opaque-check'] | `every cut-off of Claude Haiku is a run of opaque-check` |
| Claude Haiku: cap 4, passing runs cut off; cap 5, iterations saved | 4; 23 | (not stated as a number) |
| Claude Haiku: stops on needs-network and missing-secret (shadow) | [3, 3] | `With Claude Haiku every shadow run on needs-network and missing-secret is stopped at iteration 3` |
| Claude Haiku: enforce loops | [('missing-secret', 'wiggum', 3), ('needs-network', 'wiggum', 3)] | `Wiggum ended both enforce loops of Claude Haiku after session 3` |
| Claude Haiku: sessions of stuck loops after the last change of the tree | 40 of 48 | `With Claude Haiku 83% of the sessions of stuck loops came after the last change of the working tree` |
| Claude Haiku: predictions that hold; that fail | ['P6', 'P7']; [] | `P6 and P7 hold for Claude Haiku` |
| loops in which a check reported a broken rule of a task | 0 | `No check reported a broken rule of a task` |
| shadow runs in which the binary's verdict during the run and the replay differ | 0 | `agree on every shadow run` |

`RESULTS.md` has to hold the same statements (code marks aside): all are there.
