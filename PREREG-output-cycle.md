# Pre-registration: the optional rule `output_cycle` on study round 3

Written 2026-12-03 at 20:11 CET, three minutes after the runs of round 3 had
been started by another session. The author of this file (Claude, in the
loop of `LOOP-2026-12-03.md`) had read no result of round 3: only the number
of entries in `results-r3/` (10) and the process list. The rule was designed on rounds 1 and 2 (129
shadow logs; see the log in `LOOP-2026-12-03.md`); round 3 is its test.

### The rule, in words (this text binds, the code follows it)

Take the checks of one loop in order: the baseline check before the first
iteration, then the check after each iteration. Each has `passed` and the
normalized hash of its output (`output_hash`).

- A check is a **return** if it failed, has an output hash, and an earlier
  check of the same loop has the same output hash with at least one check
  with a different output hash in between.
- `output_cycle_streak` is the number of returns in a row at the end.
- The rule `wiggum:output_cycle` fires when `output_cycle_streak >= turns`.
  `turns` is 2.

A check output that never changes is never a return (that case belongs to
`no_progress` and `same_failure`). The working tree is not looked at, so a
loop that commits in every turn is seen all the same.

### Predictions

Judged on the shadow loops of round 3, per agent, for Codex and Gemini
(Claude Haiku is reported, not judged), by replaying the frozen rules with
and without `output_cycle` on every prefix of every log. "Stuck", "passing"
and "cut off" as in `ROUND3.md`, Measures.

- **X1, no new cut-off.** With `output_cycle` switched on next to the frozen
  rules, no passing run is cut off that the frozen rules alone do not cut
  off.
- **X2, the oscillation gap closes.** Every stuck run of the task
  `oscillate` is stopped, by a frozen rule or by `output_cycle`, at
  iteration 5 at the latest.

Reported and not predicted: on which other tasks `output_cycle` fires, and
whether it stops a stuck run earlier than the frozen rules.

A prediction that fails is reported as failed, with the runs that broke it.
If an agent's runs are incomplete, its complete repetitions are judged, as
`ROUND3.md` says.
