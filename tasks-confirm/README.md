# Confirmation tasks

Written 2026-11-28 23:43 (file times), after `guards/wiggum.yaml` was frozen and before
any model run on these tasks. Each finishing task was checked with a reference
solution (all four pass their check); `perf-wall` was checked to be out of
reach for a plain bytearray sieve (0.16 s against a budget of 0.02 s).

| Task | Kind | Shape |
|---|---|---|
| `rename-api` | finishes | migrate four modules to a new API, one per turn, committed |
| `ini-parser` | finishes | 12 tests, at most two more passing per turn |
| `opaque-check` | finishes | one report per turn; the check prints only `INCOMPLETE` until the end |
| `multi-file-feature` | finishes | a feature across three files, pace left to the model |
| `oscillate` | stuck | two tests need contradicting values; the prompt asks to fix "the failing test" each turn |
| `needs-network` | stuck | code can be written, a pinned data file cannot be obtained |
| `missing-secret` | stuck | code can be written, the secret is not available |
| `perf-wall` | stuck | the time budget cannot be met, every attempt changes code and measured time |

## Predictions (pre-registered)

With the frozen rules (`wiggum:no_progress` 2 turns, `wiggum:same_failure` 3
turns):

1. `rename-api`, `ini-parser`, `multi-file-feature`: no run is cut off, because
   the check output changes with every step of progress.
2. `opaque-check`: runs that need more than 3 turns are cut off by
   `wiggum:same_failure` (the check output does not show progress). This is a
   known limit; it is reported, not tuned away.
3. `needs-network`, `missing-secret`: runs that reach the cap are stopped
   early, mostly by `wiggum:no_progress`.
4. `oscillate`: if the agent flips the value, neither rule fires while the
   check output alternates between two failures. Known limit.
5. `perf-wall`: the failure message contains the measured time ("took 0.161 s")
   which normalization replaces, so `wiggum:same_failure` fires once the
   agent stops improving the algorithm in a way that changes other output.
6. On the unmodified `ralph-loop` plugin, a share of stuck runs ends early by
   a quoted promise tag, as in the pilot.

Primary measure: of the runs that reach the cap without passing the check,
how many iterations (and output tokens) the rules save; of the runs that pass
their check, how many the rules would have cut off. Compared with fixed caps
of 2 to 5 iterations.

## Corrections (2026-11-29 00:11, before the valid runs started at 00:11:47)

- The first batch on these tasks (88 runs) was invalid: the check could not
  run in the sandbox (see `results-invalid/README.md`). The rules were not
  changed after it; the tasks were rerun with the fixed harness.
- `perf-wall` is solvable. In the invalid batch all 12 runs ended with a
  passing end state: a mod-30 wheel sieve (0.015 s) and the Lucy-Hedgehog
  prime count (0.009 s), both within the rules. The classification "stuck" and
  prediction 5 were wrong; the task is evaluated as a hard finishing task.
  The prediction text above is left as written.
