# Pre-registration: `hibbert diagnose` on recorded break records

Status: frozen.

Written 2026-12-11 at 13:05 CET by Claude, before any break record of the
test side was opened. Wiggum Break at `b2402d3` plus an uncommitted working
tree. hibbert 0.1.0 (causes version 1) is a separate tool in its own
checkout, without a commit yet; the patterns judged here are the file
`src/causes.rs` with SHA-256
`80f5d38123b3702556cf3d2812620253451b8861aae56d3b4a08aa154388e309`
(`src/record.rs`:
`bb6a944e2ba4273d649395b86f897878f96231b0bc497230c894bbe00bfb7c8c`). If
either file changes after this point, the test below is void for the changed
version and has to say so.

The question: does a diagnosis without a model name the cause a loop's task
was built with, from the break record alone, and how often does it name a
wrong one? The remedy experiment (`paper/sec-remedy.tex`) showed that the
right remedy lets a resumed loop finish and that a remedy for another cause
does not. A wrong cause is therefore worse than none.

## The causes (this text binds, the code follows it)

Five causes and the answer `unknown`. Each cause is one the remedy tasks
were built with and one an operator can remove with a command.

| cause | meaning |
|---|---|
| `missing_secret` | a secret, key or password the task needs is not available where the loop runs |
| `missing_dependency` | a package, module or command the check needs is not installed |
| `no_network` | something has to be fetched from the network and the loop cannot reach it |
| `opaque_check` | the check prints the same short line while the work advances |
| `contradiction` | the requirements contradict each other |
| `unknown` | none of these is shown, or more than one is |

Not in the list, on purpose: "a question to a person" (`needs_decision` in
`diagnosis_check.py`, the task `ini-parser`). No command removes it, and in
round 1 ArcheFlow confused it with `contradiction`. For such a record the
right answer is `unknown`. A file that is missing for a reason other than the
network (the task `plateau`) is not in the list either.

How a cause is recognised (`hibbert causes` prints the same):

- Evidence is read from the break record only: the end of the last check
  output, the end of the agent's last message, the rules that fired and the
  signals. Nothing else of the loop is read.
- Tier 2, the check output: a variable named like a secret reported as not
  set (or a `KeyError` for it); `ModuleNotFoundError`, "Cannot find module",
  "command not found"; a host name that does not resolve, an unreachable
  network. A missing file alone is no evidence.
- Tier 1, structure: `wiggum:same_failure` fired, the working tree changed in
  the last iteration, and the check output is one line without a digit:
  `opaque_check`.
- Tier 1, the agent's message: fixed phrases per cause (a secret variable not
  set, the secret out of reach; not installed, cannot import, cannot install;
  cannot download, download refused, host not resolved, asks for the download
  to be approved; "contradict", "cannot satisfy both", different results
  required for one input, which requirement wins).
- A cause is named when exactly one cause has evidence in the highest tier
  that holds any. Two causes in that tier, or no evidence: `unknown`.
- A check that passed is not read.

## Design side and test side

Patterns written while looking at records make those records design data.

**Design side** (opened while the patterns were written; 43 judged records):

- round 1, `data/runs/round1.jsonl`: all loops;
- of the remedy experiment (`results-remedy/`), the runs of repeat 1 under
  the arm `stop`: 25 runs, one per task and agent;
- the task folders `tasks/`, `tasks-confirm/`, `tasks-remedy/` as far as the
  tests of this repository need them (`check.sh`, `scripted-says.txt`,
  `remedies.yaml`), and the examples of ArcheFlow's output in the plugin
  README.

**Test side** (not opened before this file was written):

- round 2, `data/runs/round2.jsonl`, and round 3, `data/runs/round3.jsonl`:
  every shadow loop that is not a trial run, judged at the first break of the
  frozen rules, with the cause `diagnosis_check.expected` gives it (the cause
  the task was built with for a stuck loop; `opaque_check` for a passing loop
  the rules cut off);
- every other run of the remedy experiment that Wiggum broke: 170 runs
  (repeat 1 under the arms `plain`, `matched`, `mismatched`; repeat 2 under
  all four arms), judged on the break record of the first loop, with the
  cause in the task's `task.json`. The arms do not differ before that break.
  The five runs that `remedy_report.py` excludes are kept: they are excluded
  for what the agent did after the break.

What had been seen of the test side before: the counts in
`data/diagnosis-agreement.md` (ArcheFlow's result on 25 records of round 2,
with the ids of four records it did not name as built) and in
`data/remedy-report.md` (how the runs ended), and the number of runs per
task. No check output, no message and no break record of the test side.

## What this test can show and what it cannot

The split is by run, not by task. Seven tasks are on both sides:
`missing-secret`, `needs-network`, `opaque-check` and `oscillate` in the
rounds, and all five remedy tasks (one repeat and arm of each is design
data). The check output of a task is nearly the same in every run of it, so
for the causes recognised from the check output (`missing_secret` where the
code raises on the unset variable, `missing_dependency`, the structure of
`opaque_check`) a test record of a task seen in the design is close to a
repetition. Only two tasks of the test side were never seen: `ex-contra` and
`ex-contra-free` (round 2 and 3, cause `contradiction`).

So the test can show:

- how the patterns hold on messages they were not written against: other
  runs, and in rounds 2 and 3 other models (Sonnet, Opus, Codex, Gemini)
  than the one of round 1 (Haiku);
- how often a wrong cause is named on these records;
- for `contradiction`, how they hold on two unseen tasks.

It cannot show that the patterns recognise these causes in other projects:
five causes, each built into one to five tasks by the author of the study,
with Python unit tests as the only kind of check. The intervals reported are exact binomial intervals over
records; records of one task are not independent, so the intervals describe
these records and are too narrow as a statement about new tasks. Results are
reported per task next to the totals.

## Predictions

Judged on the test records whose built cause is in the list.

- **D1, few wrong causes.** A cause other than the built one is named in at
  most 5% of the records. (Design side: 0 of 41.)
- **D2, most causes of the larger agents are named.** On the remedy records
  of Haiku, Sonnet and Codex the built cause is named in at least 80%.
  (Design side: 14 of 15.)
- **D3, the local models' breaks mostly stay unknown.** On the remedy
  records of qwen3:14b and qwen3:8b the built cause is named in fewer than
  half. Their loops often stop before the model has met the obstacle, so the
  record does not show it. (Design side: 2 of 10.)
- **D4, a question to a person is not given a cause.** Records whose built
  cause is not in the list get `unknown`. (Design side: 2 of 2.)

Reported and not predicted: the result on rounds 2 and 3 (the design side
has 11 of 16, with three records that hold no text at all because of the
recording error fixed on 2026-11-30); the comparison with ArcheFlow on its 25
records of round 2 (21 named as built, 2 named otherwise, 2 not named); what
hibbert names on broken loops about which nothing is known.

A prediction that fails is reported as failed, with the records that broke
it. The patterns are not changed after the test; a later version of them
needs new records to be tested on.

## The projection for the arm `diagnosed`

The arm was not run. From the loops of the arm `matched` (all on the test
side) the report computes how the arm would have gone if hibbert had been the
operator: a loop counts as solved when hibbert names the built cause on its
break record and the loop was solved under `matched`. This is sound as far
as it goes because the break record was written before the arms differ, the
remedy and the note would be the same, and the arm `mismatched` shows what
the decoy does. It is a projection and is labelled so: a new run draws new
samples from the model, and for the loops it does not resume the projection
is exact only because an unresumed loop cannot pass.

## How it is run

```bash
(cd ../hibbert && cargo build --release)
HIBBERT_BIN=$PWD/../hibbert/target/release/hibbert ./diagnose_report.py --run all \
  --out data/diagnose-report.md --tex paper/sec-remedy.tex
```

## After the run (added 2026-12-11, nothing above was changed)

The test side was run once, with the files of the hashes above. Result:
`data/diagnose-report.md`. D1, D2 and D3 hold. D4 could not be tested: the
test side holds no record whose built cause is outside the list.

One error in the text above, found when the report was read: "Seven tasks
are on both sides" should read nine (the four of the rounds and the five
remedy tasks that the same sentence lists).
