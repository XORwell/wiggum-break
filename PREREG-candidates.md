# Pre-registration: `first_repeat` and `terse_check: skip` on a confirmation round

Written 2026-12-11 at 13:07 CET by Claude, in an agent session that built the
rule `first_repeat` and replayed both options on rounds 1 to 3. Git HEAD at
the time: `b2402d385cfc5c292c4bdb48a3c5d4116cef97f0`, with the work of this
session not committed. The files that hold the rules had these SHA-256 sums:

```
dbf8d3be645679dd5c30c3a2a1365070580318f29e29c8d5869e2d769b640d45  cli/src/eval.rs
ecbe81630b9cc31f8064d4869863cf9daf08032ef412a90c9d886028b4e99a3f  cli/src/terse.rs
ca2f79cdc651cf259262cc8bf88f9888b908a9cebe59313b0206a9816020dc32  baselines/wiggum_baselines/detectors/wiggum.py
66b3a448f670c3f11f1582e119e72bf23d18992dc769a26830b8cb3d06ab1cdc  baselines/wiggum_baselines/counts.py
```

What the author of this file had and had not seen. Seen: every loop of
rounds 1 to 3 (`data/runs/`), on which `first_repeat` was shaped and for
which `terse_check: skip` had been written on 2026-12-05; the numbers are in
`data/candidates-report.md` and are design data. Not seen: anything of the
confirmation round. The directory `tasks-confirm2/` existed and was not
opened, a file `PREREG-confirm2-design.md` did not exist yet, and no result
directory of a confirmation round existed. The tasks and the runner of that
round are designed by another session, which does not change the rules below.

### The rules, in words (this text binds, the code follows it)

**`first_repeat`.** Take the iterations of one loop in order: for each check
after an iteration (`check.result`), the working tree state recorded for the
same iteration number (`workspace.state`; the last one, if there are
several).

- The **state** of an iteration is the pair of the hash of the working tree
  after it and the normalized hash of the output of its check
  (`output_hash`). An iteration has a state only if its check failed, the
  iteration has a number, and both hashes are there.
- The baseline before the first iteration (`check.initial`, the working tree
  at iteration 0) is not a state.
- An iteration is a **repeat** if it has a state and an earlier iteration of
  the same loop has the same state.
- `first_repeat_streak` is the number of repeats in a row at the end.
- The rule `wiggum:first_repeat` fires when `first_repeat_streak >= turns`.
  `turns` is 1: the rule fires after the first iteration that is a repeat.

A passing check has no state, so the rule never fires on a passing check and
a passing state is never the earlier state of a repeat. The agent's message
is not looked at.

**`terse_check: skip`**, as the tool has it since 0.5.0. A check output is
**terse** if, with the white space around it removed, it is not empty, is one
line and holds no digit 0 to 9. At a check at which `wiggum:same_failure`
fires and whose recorded output is terse, the rules are evaluated again
without `wiggum:same_failure`. Everything else is as without the option; a
log that did not record the output is left to the frozen rules.

**A count in the check output: not registered.** No rule was built on a
count, and none is predicted. The reason is in `data/candidates-report.md`,
section 4: every rule here fires only on a check output the loop has shown
before, an equal output states an equal count, so a count that fell cannot
coincide with a break; and the cut-offs of rounds 1 to 3 are on a check that
states no count.

### Configurations

Replayed with `wiggum replay` on the shadow loops of the confirmation round,
on every prefix of every log, as in rounds 1 to 3.

| name | rules | options of `wiggum replay` |
|---|---|---|
| F | the frozen rules (idle 2, same 3) | none |
| T | F with `terse_check: skip` | `--terse-check skip` |
| R | F with `first_repeat` | `--rules '{"first_repeat":{"turns":1}}'` |
| A | `first_repeat` alone | `--idle 1000000000 --same 1000000000 --rules '{"first_repeat":{"turns":1}}'` |

### Measures

As in `baselines/README.md`: a loop is *stuck* when its check never passed
and it ran to its cap, *passing* when its check passed in some iteration. A
stuck loop is *stopped early* when a rule fires before its last iteration; a
passing loop is *cut off* when a rule fires before the iteration of its first
pass. Only shadow loops with a recorded check are judged. The predictions are
judged on all such loops of the round together; per agent and per task is
reported and not judged. If the design of the round restricts the judged
loops (complete repetitions, as `ROUND3.md` did), that restriction applies
here too.

### Predictions

- **R1, no new cut-off.** Under R no passing loop is cut off that F leaves
  alone. Fails with one such loop.
  (Rounds 1 to 3: 0 of 89 passing loops; no passing loop repeats a failing
  state at all.)
- **R2, earlier.** Of the stuck loops that F stops early, R stops at least
  half one iteration or more earlier. Fails below half.
  (Rounds 1 to 3: 46 of 58. That R stops none of them later holds by
  construction, since R is F with one more rule, and is not a prediction.)
- **R3, alone on the passing side.** A cuts off no more passing loops than F
  does. Fails if A cuts off more.
  (Rounds 1 to 3: 0 against 11 of 89.)
- **R4, alone on the stuck side.** Every stuck loop that F stops early is
  stopped by A at the same iteration or earlier. Fails with one stuck loop
  that F stops and A stops later or not at all.
  (Rounds 1 to 3: holds for 58 of 58. It is known not to be safe: in the
  pilot it fails for 1 of 4 stuck loops, a loop that `same_failure` stops
  while its working tree changes in every iteration. If R4 fails,
  `first_repeat` cannot stand in for `same_failure`.)
- **T1, no cost.** Every stuck loop that F stops early is stopped by T at the
  same iteration. Fails with one stuck loop that T stops later or not at all.
  (Rounds 1 to 3: 58 of 58.)
- **T2, the cut-offs it was built for.** A passing loop that F cuts off by
  `wiggum:same_failure` at a check with a terse recorded output is not cut
  off under T. Fails with one such loop that T still cuts off.
  (Rounds 1 to 3: 8 of 8. The other 3 cut-offs are in logs without a recorded
  output and are not judged.)

A prediction whose loops do not occur in the round is not judged and is
reported as such: R2, R4 and T1 need a stuck loop that F stops, T2 needs a
passing loop that F cuts off on a terse output, R1 and R3 need passing loops.

### Reported and not predicted

- The cut-offs of F on check outputs that are not terse. T does not address
  them; how many there are is the open question about the option.
- The iterations saved in stuck loops under F, T, R and A, the median stop,
  and the loops that only R or only A stops.
- `first_repeat` with the baseline counted as a state (the pattern `cycle`
  with `turns` 1), which cut off 2 of 89 passing loops in rounds 1 to 3.
- The count measurement, repeated with the reading rules of
  `baselines/wiggum_baselines/counts.py` as they are at the hash above: how
  many failing checks state a count and in which format, and at how many
  breaks of F and R the last check states a count below every earlier count.
  By the argument above that number is 0; another value means the reading
  rules or the hashing are not what this file assumes, and is reported as a
  defect, not as a result.

### What counts as failure, and what follows

A prediction that fails is reported as failed, with the loops that broke it.
No rule, threshold or reading rule is changed after the first loop of the
round has been read; a change made later is a new rule and needs its own
round.

- R1 or R3 fails: `first_repeat` cuts off loops that would have passed. It
  stays an option with that result next to it and is not proposed as a
  default.
- R2 fails: the rule is not earlier on new tasks, and the gain reported on
  rounds 1 to 3 was a property of those tasks.
- R4 fails: as said there.
- T1 fails: the option has the cost its definition allows, a stuck loop on a
  one-line check that only `same_failure` stops, and the README says so with
  the count.
- T2 fails: the option does not do what it was built for.

If all hold, the claim is no wider than the round: these rules, on those
tasks and agents, with loops that cluster on tasks.
