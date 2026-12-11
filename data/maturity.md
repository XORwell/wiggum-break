# `terse_check` and the doctor's terse test: what the recorded loops show

Written by `maturity_report.py` from `data/runs/` (rounds 1 to 3; the invalid first batch is left out).
These loops are the data the option was designed on: the cut-offs were known before it was written.
The numbers show that it does what it was built for, not that it holds on new tasks.
A text in the right column has to be in one of `README.md`, `plugin/wiggum-break/README.md`, and (without the markup for code) in `paper/sec-extensions.tex`.

| what | value | stated as |
|---|---|---|
| recorded loops (rounds 1 to 3) | 263 | (not stated) |
| loops whose check passed / never passed | 127 / 136 | (not stated) |
| frozen rules: passing loops cut off | 11 of 127 | "cut off 11 of 127 passing loops" |
| rule that cut them off | wiggum:same_failure | (not stated) |
| task of these loops | opaque-check | "all on the task `opaque-check`" |
| of them stopped on a terse output / on an output the log did not record / other | 8 / 3 / 0 | (not stated) |
| with `terse_check: skip`: passing loops cut off | 3 of 127 | "`terse_check: skip` removes 8 of the 11 cut-offs" |
| the cut-offs left | 3, the check output not recorded in the log (logs before 2026-11-30) | "the other 3 are in logs that did not record the check output" |
| never-passing loops stopped early: frozen / with skip | 67 / 67 of 136 | "67 of 136" |
| iterations saved in them: frozen / with skip | 457 / 457 of 878 | (not stated) |
| never-passing loops whose stop changes with skip (enforce loops that Wiggum ended at that stop: their check could not pass any more) | 1: opaque-check-sonnet-enforce-fixed-r1 (after iteration 3 by `wiggum:same_failure`, with skip not at all, 3 iterations) | (not stated) |
| tasks with a recorded failing output | 14 | (not stated) |
| tasks the doctor's terse test flags | 1: opaque-check | "flags 1 of the 14 tasks" |

`wiggum replay --terse-check skip` and the second computation in this script agree on the 263 loops: 9 change, each one stopped by `wiggum:same_failure` on a terse output.
