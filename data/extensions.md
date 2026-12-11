# The features after the freeze: what the recorded loops show

Written by `extensions_report.py` from `data/runs/`. The plan of this work is
`LOOP-2026-12-03.md`, the predictions for round 3 are in `PREREG-output-cycle.md`.
A text in the right column that is marked as missing fails the script.

## 1. `wiggum replay` against a second implementation

The rules are written a second time in this script, from their definition in words. For every recorded loop, with the frozen rules and with `output_cycle` added, the iteration of the stop, the rule named, the iterations saved and the sums over each file (also for caps of 2, 3, 4, 5) are compared with what `wiggum replay --json` prints.

| what | value | stated in the paper section as |
|---|---|---|
| recorded loops | 351 | `all 351 recorded loops` |
| comparisons (loops times two sets of rules) | 702 | (not stated as a number) |
| differences | 0 | `agree on every loop` |

## 2. `output_cycle` on rounds 1 and 2 (the data the rule was designed on)

These loops were read while the rule was written. What they show is that the rule does what it was built for, not that it holds elsewhere; round 3 is the test (3).

| what | value | stated in the paper section as |
|---|---|---|
| shadow loops of rounds 1 and 2 | 129 | `129 shadow loops of rounds 1 and 2` |
| stuck loops among them (check never passed, ran to the cap) | 43 | (not stated as a number) |
| stuck loops the frozen rules do not stop | 2 | `stop 41 of the 43 loops that never passed and ran to their cap` |
| loops in which the condition of `output_cycle` holds after some check | 2 | `holds in 2 loops` |
| of them with a passing check | 0 | (not stated as a number) |
| stuck loops stopped only with `output_cycle` | 2: `oscillate-sonnet-shadow-fixed-r1`, `oscillate-sonnet-shadow-fixed-r2` | `stops 2 of them` |
| iterations saved in these loops | 8 | `8 iterations` |
| stop iteration in these loops | [4] | `after iteration 4` |
| task and model of these loops | [('oscillate', 'sonnet')] | (not stated as a number) |
| passing loops cut off: frozen rules, with `output_cycle`, new | 6, 6, 0 | `cuts off no passing loop that the frozen rules leave alone` |

## 3. `output_cycle` on round 3: the predictions of `PREREG-output-cycle.md`

Judged per agent on its complete repetitions (all 13 shadow tasks), for Codex and Gemini; Claude Haiku is reported and not judged.

| what | value | stated in the paper section as |
|---|---|---|
| Codex: shadow loops, complete repetitions | 39, 3 | `3 complete repetitions of Codex (39 loops)` |
| Codex: X1, no new cut-off | holds | `X1 holds for Codex` |
| Codex: X2, every stuck `oscillate` loop stopped by iteration 5 | holds (3 stuck `oscillate` loops) | `X2 holds for Codex` |
| Codex: passing loops cut off, frozen rules and with `output_cycle` | 3 and 3 of 24 | (not stated as a number) |
| Codex: stop iterations of the stuck `oscillate` loops, frozen rules | [None, 2, 2] | `For Codex the frozen rules miss 1 of the 3 stuck loops of the oscillation task` |
| Codex: the same with `output_cycle` | [4, 2, 2] | `stopped after iteration 4` |
| Codex: iterations saved in stuck loops, frozen rules and with `output_cycle` | 84 and 88 of 144 | `from 84 to 88 of 144 iterations` |
| Codex: stuck loops stopped earlier (or only) with `output_cycle` | 1 of 15: `oscillate-codex-shadow-plain-r1` | (not stated as a number) |
| Codex: tasks on which `output_cycle` is the rule that stops | ['oscillate'] | `On no other task is output_cycle the rule that stops` |
| Gemini: shadow loops, complete repetitions | 5, 0 | (not stated as a number) |
| Gemini: predictions | not judged, no complete repetition | `Gemini has no complete repetition` |
| Claude Haiku: shadow loops, complete repetitions | 13, 1 | (not stated as a number) |
| Claude Haiku (reported, not judged): new cut-offs | none | (not stated as a number) |
| Claude Haiku (reported, not judged): stuck `oscillate` loops not stopped by iteration 5 | none (of 1) | (not stated as a number) |
| Claude Haiku (reported, not judged): passing loops cut off, frozen rules and with `output_cycle` | 1 and 1 of 8 | (not stated as a number) |
| Claude Haiku (reported, not judged): stop iterations of the stuck `oscillate` loops, frozen rules | [2] | (not stated as a number) |
| Claude Haiku (reported, not judged): the same with `output_cycle` | [2] | (not stated as a number) |
| Claude Haiku (reported, not judged): iterations saved in stuck loops, frozen rules and with `output_cycle` | 30 and 30 of 48 | (not stated as a number) |
| Claude Haiku (reported, not judged): stuck loops stopped earlier (or only) with `output_cycle` | 0 of 5: none | (not stated as a number) |
| Claude Haiku (reported, not judged): tasks on which `output_cycle` is the rule that stops | none | (not stated as a number) |

## 4. `stop_on_pass`: iterations after the check had passed

Loops of rounds 1 and 2 that ran inside the `ralph-loop` plugin. Without the option a loop whose check passes goes on until the agent gives the promise or the cap is reached.

| what | value | stated in the paper section as |
|---|---|---|
| plugin loops whose check passed | 86 | `86 plugin loops whose check passed` |
| of them went on after the first pass | 4: `perf-wall-haiku-shadow-strict-r2`, `ex-a-haiku-enforce-fixed-cap12-r1`, `ex-b-haiku-shadow-fixed-cap12-r2`, `ex-free-haiku-shadow-strict-cap12-r1` | `4 went on` |
| iterations after the first pass, in all | 11 | `11 iterations in all` |
| most in one loop | 7 (`ex-b-haiku-shadow-fixed-cap12-r2`, passed after iteration 5, ended by `cap` after 12) | `7 of them in one loop` |
| output tokens of these iterations | 3425 | (not stated as a number) |
| the other loops: all, and ended by the promise in the iteration of the first pass | 82, 82 | `In the other 82 the agent gave its promise in the iteration in which the check passed` |
| loops whose check failed again after it had passed | 0 | `in none of them did the check fail again` |

## 5. `protect`: did an agent change the tests?

The checks of the study tasks compare the tests with their original and print `RULE VIOLATION` when they differ, so the recorded check output shows whether an agent edited a test.

| what | value | stated in the paper section as |
|---|---|---|
| tasks with tests | 18 | (not stated as a number) |
| of them: the prompt forbids changing the tests | 18 | `All 18 tasks with tests forbid changing them in the prompt` |
| of them: the check does not compare the tests with the original | 0 | (not stated as a number) |
| loops with recorded check output | 263 | `263 loops with recorded check output` |
| loops in which a check reported a changed test or another broken task rule | 0 | `in none of them` |

## 6. The same numbers in the READMEs

| file | statement | |
|---|---|---|
| `README.md` | `agree on all 351 recorded loops` | stated |
| `README.md` | `4 of 86 passing loops went on after their first pass, for 11 iterations` | stated |
| `plugin/wiggum-break/README.md` | `of 86 loops whose check passed, 4 went on, for 11 iterations in all, 7 of them in one loop` | stated |
| `plugin/wiggum-break/README.md` | `0 of 263 loops with recorded check output` | stated |
