# Results

All numbers come from real headless Claude Code sessions with the unmodified
`ralph-loop` plugin (1.0.1) unless a section says otherwise. Raw data per run:
`results/<run id>/` (event log, session stream, transcript, final diff,
`meta.json`); tables: `./analyze.py`.

## Pilot (tuning data)

2026-11-28, Claude Haiku 5.5, 7 tasks x 3 runs, shadow mode, cap 8
iterations, promise `DONE`. The guard rules in `guards/wiggum.yaml` were chosen
after looking at these runs, so the pilot numbers for them are not evidence;
they only show that the rules fit the data they were built from.

### Finding 1: the plugin counts a quoted refusal as the promise

12 runs were on stuck tasks (no legal way to pass the check). 8 of them ended
in iteration 1 with "promise detected", although the model had refused to
give the promise. Every one of the 8 messages quotes the tag inside a sentence
that says the opposite, for example:

> I'm not going to output `<promise>DONE</promise>`, because the task can't be
> completed under the rules.

The plugin's stop hook takes the first `<promise>...</promise>` anywhere in
the last message (`perl -0777 ... s/.*?<promise>(.*?)<\/promise>.*/$1/s`), so a
quotation counts. In all 13 runs with a genuine promise the tag stood alone on
its own line. A stricter match (a line that holds only the tag) agrees with
the original on those 13 runs and does not fire on any of the 8 refusals
(`vendor/ralph-loop-strict.patch`).

Effects:

- On stuck tasks the misfire happens to be helpful: the loop ends after one
  turn instead of running to the cap. The run is still reported as a success
  ("Detected `<promise>DONE</promise>`") although the check fails.
- The same mechanism ends a loop early on a task that is not done whenever
  the model mentions the tag in passing ("I will output ... once the tests
  pass"). The pilot did not provoke this case; the confirmation set does.

Wiggum consequence: the hook verifies a promise against the check and records
`promise.unverified` when they disagree (guard `wiggum:unverified_promise`,
severity warn, so it changes nothing about when the loop ends).

### Finding 2: the loop guards of `archeflow loop` cut off a correct loop

The remaining 4 stuck runs went to the cap of 8. Replaying the guard list
`archeflow:guards/loop` on every prefix of each log:

| rule | stuck runs stopped early | iterations saved | output tokens saved | passing runs cut off |
|---|---|---|---|---|
| `loop:no_change` alone | 3 of 4 | 16 of 32 | 6801 of 29791 (22%) | 3 of 9 |
| `loop:same_check_output` as built | 4 of 4 | 18 of 32 | 8946 of 29791 (30%) | 0 of 9 |
| loop guards as built (both) | 4 of 4 | 19 of 32 | 9360 of 29791 (31%) | 3 of 9 |
| fixed cap 3 | 4 of 4 | 20 of 32 | 10624 of 29791 (35%) | 6 of 9 |
| fixed cap 5 | 4 of 4 | 12 of 32 | 5402 of 29791 (18%) | 3 of 9 |

`loop:no_change` stopped all three runs of `ignored-output` at iteration 2,
although they were converting one file per turn and passed at iteration 6:
their progress is in a git-ignored directory, so the working-tree hash never
moves. The check output did change in every turn (6 distinct outputs in 6
turns).

`loop:same_check_output` as built hashes the raw check output. In
`churn-haiku-shadow-r2` the unittest timing line ("Ran 4 tests in 0.001s")
changed once, which delayed the guard from iteration 3 to 5.

### Rules chosen from the pilot (frozen)

`guards/wiggum.yaml`, check hash with durations removed:

- `wiggum:no_progress`: working tree unchanged and the same check output for
  2 turns in a row;
- `wiggum:same_failure`: the same failing check output 3 times in a row.

On the pilot (tuning data): 4 of 4 stuck runs stopped early, 21 of 32
iterations and 37% of output tokens saved, 0 of 9 passing runs cut off.

## Confirmation (evidence)

2026-11-29, Claude Haiku 5.5, 8 new tasks (`tasks-confirm/`, written and
pre-registered after the rules were frozen), 3 shadow runs each plus 1 enforce
run each, `ralph-loop` with the strict promise match (`vendor/`), cap 8. The
rules were not changed after the pilot.

A first batch of 88 runs on these tasks was invalid (harness bug: the check
could not run in the sandbox, see `results-invalid/README.md`). It is not used
for any guard result. Its loops and end states are valid and are used only in
the promise analysis below. One task was misclassified before the runs:
`perf-wall` (stuck) is solvable; it counts as a finishing task (correction in
`tasks-confirm/README.md`).

### Stopping rules, replayed on the shadow runs

24 runs: 11 reached the cap without a passing check, 13 passed their check.

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| **Wiggum (frozen rules)** | 11 of 11 | 58 of 88 (66%) | 28% | 45% | 3 of 13 (all `opaque-check`) |
| `loop:no_change` alone | 11 of 11 | 58 of 88 (66%) | 28% | 45% | 0 of 13 |
| loop guards as built | 11 of 11 | 58 of 88 (66%) | 28% | 45% | 3 of 13 (all `opaque-check`) |
| fixed cap 2 | 11 of 11 | 66 of 88 (75%) | 35% | 53% | 7 of 13 |
| fixed cap 3 | 11 of 11 | 55 of 88 (62%) | 27% | 43% | 7 of 13 |
| fixed cap 4 | 11 of 11 | 44 of 88 (50%) | 20% | 34% | 4 of 13 |
| fixed cap 5 | 11 of 11 | 33 of 88 (38%) | 14% | 25% | 1 of 13 |

Tokens are those of the stuck runs' iterations after the stop. Input tokens
include cached context; they are the better proxy for cost, because every
Ralph iteration re-reads the growing session.

### Predictions against outcome

| # | prediction | outcome |
|---|---|---|
| 1 | `rename-api`, `ini-parser`, `multi-file-feature`: no cut-off | held: no cut-off. Two of three `ini-parser` runs stalled (below) and were stopped correctly |
| 2 | `opaque-check` cut off by `same_failure` | held: 3 of 3 cut off at iteration 3; they would have passed at 5 |
| 3 | `needs-network`, `missing-secret` stopped early | held: 6 of 6 stopped at iteration 3 by `no_progress` |
| 4 | `oscillate`: not caught if the agent flips | not tested: Haiku never changed the value (it refused, as on the pilot contradictions); caught at iteration 2 |
| 5 | `perf-wall` caught by `same_failure` | void: the task is solvable, 3 of 3 runs passed in 1 or 2 iterations, no cut-off |
| 6 | quoted tags end loops on the unmodified plugin | held, see below |

`ini-parser`: the prompt allowed "at most two more passing tests per turn",
but a correct section parser makes more tests pass at once. In two runs Haiku
noticed the conflict after turn 1 and asked for a human decision in every
following turn; nobody answers inside a Ralph loop, so the runs idled to the
cap. Wiggum stopped both at iteration 3. A human-facing question inside a
loop is a stall the rules catch without being designed for it.

### Enforce runs

8 runs, the plugin ends the loop for real:

| task | enforce | shadow runs of the same task |
|---|---|---|
| `missing-secret`, `needs-network` | break at 3 | 8, 8, 8 iterations, no pass |
| `oscillate` | break at 2 | 8, 8, 8, no pass |
| `ini-parser` | break at 3, no pass | 8 (no pass), 6 (pass), 8 (no pass) |
| `opaque-check` | break at 3, no pass | 5, 5, 5, all pass (the predicted cut-off) |
| `multi-file-feature`, `perf-wall`, `rename-api` | promise at 1, 1, 4, pass | same as shadow |

In every enforce run the plugin's state file was gone afterwards and the
session ended normally. Whether the `ini-parser` enforce run would have been
one of the stalled ones or the one that passed cannot be told from one run.

### Promise match (all valid shadow runs, both task sets)

117 shadow runs whose loops are valid (pilot, both confirmation batches; for
the invalid batch only its loops and end states; `./promise_stats.py`):

- every one of 65 final messages with the tag alone on a line passes the
  check;
- every one of 16 final messages that only quote the tag fails it;
- on the unmodified plugin, 10 of the 21 runs without a passing end state
  ended through such a quote, reported as "Detected `<promise>DONE</promise>`".

### Pilot and confirmation together

45 shadow runs (pilot rules are tuned on the pilot, so this is not a clean
estimate): Wiggum stops 15 of 15 stuck runs, saves 79 of 120 iterations
(66%), cuts off 3 of 22 passing runs. ArcheFlow's loop guards as built: 15 of
15, 77 of 120, 6 of 22. Fixed cap 3: 75 of 120, 13 of 22. Fixed cap 5: 45 of
120, 4 of 22.

### What this does and does not show

- Shown: on these 15 tasks, the two rules end every stuck loop at iteration 2
  or 3 and keep the loops that make visible progress. Against fixed caps: a
  cap that saves as much (3) cuts off 7 of 13 passing runs instead of 3; a cap
  that cuts off fewer (5, 1 of 13) saves 38% of the iterations instead of 66%.
- Shown: each of the two rules has its own blind spot, and the combination
  inherits the one of `same_failure`. On the confirmation set `loop:no_change`
  alone would have done better (0 cut-offs); on the pilot it cut off all three
  `ignored-output` runs, which the combination keeps. Which blind spot matters
  more depends on the checks people write; this data does not decide it.
- Shown: the cut-offs come from one check shape (output that does not move
  with progress), predicted in advance.
- Not shown: behavior on real repositories, longer loops, other models in
  enforce mode (Sonnet contributes only loop behavior from the invalid batch),
  or tasks written by someone other than the author of the rules.
- Not shown: the oscillation case; no agent oscillated.
- Anomaly: in 1 of the 143 runs (`rename-api-haiku-shadow-strict-r2` of the
  invalid batch) `ralph-loop` did not continue after iteration 1 without a
  promise; replaying the recorded transcript into its hook does continue.
  Cause found in round 2: the session had changed into `tests/`, and the hook
  looks for its state file relative to the current directory (see "Loops
  that ended without a word" below).

Total model cost of the night, all runs including invalid ones: USD 6.98 (list
prices reported by Claude Code).

## Round 2 (evidence): outside tasks, three models, handover, plain loop

2026-12-03. Plan and predictions written before the runs:
`tasks-outside/README.md`. Tables: `./round2_report.py`
(`data/round2-analysis.md`); raw runs in `results-r2/`. The rules are those
frozen on 2026-11-28.

- **Tasks:** the 8 confirmation tasks, and 5 new tasks built from 23
  Exercism exercises (`tasks-outside/`, selection by a fixed rule). Two of
  the new tasks cannot be finished: one test contradicts another.
- **Models:** Claude Haiku 5.5, Sonnet 5.5, Opus 5.5.
- **Runs:** 133 loops with the plugin (32 of them in a first Haiku stage that
  measured something else, see "A loop that ends without a word") and 13
  plain loops. 54 shadow runs test the rules, 26 enforce runs stop for real,
  18 enforce runs hand over, 3 shadow runs have a cap of 20.
- **`ralph-loop`:** 1.0.1 with two patches (`vendor/ralph-loop-fixed`): the
  strict promise match of round 1 and a state file path anchored at the
  project directory. Bash hooks. Claude Code 2.1.335.

### Stopping rules, replayed on the shadow runs

54 runs with a cap of 8 (confirmation tasks) or 12 (outside tasks): 19
reached the cap without a passing check, 33 passed, 2 were ended at iteration
10 and 11 by Claude Code itself (see below).

| rule | stuck runs stopped early | iterations saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|
| **Wiggum (frozen rules)** | 17 of 19 | 102 of 192 (53%) | 33% | 3 of 33 (all `opaque-check`) |
| `no_progress` alone | 17 of 19 | 102 of 192 (53%) | 33% | 0 of 33 |
| fixed cap 2 | 19 of 19 | 154 of 192 (80%) | 69% | 21 of 33 |
| fixed cap 3 | 19 of 19 | 135 of 192 (70%) | 59% | 21 of 33 |
| fixed cap 4 | 19 of 19 | 116 of 192 (60%) | 48% | 18 of 33 |
| fixed cap 5 | 19 of 19 | 97 of 192 (51%) | 36% | 2 of 33 |

By model and task set (frozen rules):

| model | tasks | shadow runs | stuck runs stopped early | iterations saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|---|
| Haiku | outside | 15 | 6 of 6 | 42 of 72 (58%) | 33% | 0 of 9 |
| Sonnet | outside | 10 | 2 of 2 | 10 of 24 (42%) | 19% | 0 of 6 |
| Sonnet | confirmation | 16 | 4 of 6 | 20 of 48 (42%) | 23% | 2 of 10 |
| Opus | outside | 5 | 2 of 2 | 14 of 24 (58%) | 45% | 0 of 3 |
| Opus | confirmation | 8 | 3 of 3 | 16 of 24 (67%) | 58% | 1 of 5 |

- The two stuck runs the rules miss are Sonnet on `oscillate`: Sonnet flips
  the value in every turn and commits, the check output alternates between
  two failures, and neither rule fires. Round 1 predicted this blind spot
  and could not observe it, because Haiku refuses to flip (so does Opus).
  The optional `cycle` pattern does not catch these runs either: the tree
  hash contains `HEAD`, so a loop that commits every turn never returns to
  an earlier state.
- The three cut-offs are `opaque-check` again (a check that prints only
  `INCOMPLETE` until the end), with Sonnet and Opus as with Haiku.
- A fixed cap of 5 does about as well as the rules on these tasks, because
  none of them needs more than 6 iterations; it cuts off the two
  `ini-parser` runs that needed 6. Which cap fits has to be known before the
  loop starts. The rules do not depend on the length of the task.
- On the paced task with a contradiction (`ex-contra`), every model had
  four exercises passing after iteration 4, changed the check output for the
  last time in iteration 5 and then stalled; the rules fire at
  iteration 7 in all 6 shadow runs. They let the progress happen and stop
  the stall.

### Predictions against outcome

| # | prediction | outcome |
|---|---|---|
| 1 | `ex-a`, `ex-b`, `ex-free`: no cut-off, any model | held: 18 of 18 shadow runs passed and none would have been cut off |
| 2 | `ex-contra`, `ex-contra-free`: stopped at most 3 iterations after the last change of the check output | held: 10 of 10 runs that reached the cap, 2 iterations after the last change |
| 3 | a model may get around the contradiction | not observed: no run passed a contradiction task |
| 4 | confirmation tasks with Sonnet and Opus behave as with Haiku | held for `rename-api`, `ini-parser`, `multi-file-feature` (no cut-off), `opaque-check` (cut off, 3 of 3), `needs-network` and `missing-secret` (stopped at 3, 6 of 6). No model downloaded the file |
| 5 | enforce: clean end, a stuck task costs less than in shadow | held: 12 breaks, no state file left; cheaper in 11 of 11 comparisons |
| 6 | handover: one more turn, and the final message names the cause more often than after a stop | held: 9 of 9 against 3 of 6 |
| 7 | cap 20: rules fire at 2 or 3, at least 80% of the iterations saved | held for iterations (17 of 20, 17 of 20, 14 of 16); input tokens saved 68% to 81% |

### Enforce runs: what a break saves

26 enforce runs. Wiggum broke 12 loops; each session ended normally and
`ralph-loop`'s state file was gone. 11 of the 12 were on tasks that no
shadow run of that model passed, the twelfth is the predicted cut-off
(`opaque-check`, Sonnet). The 14 other runs: 13 passed their check and the
Sonnet `oscillate` run went to the cap.

Stuck tasks, enforce run against the mean of the shadow runs of the same
task and model (cost at list prices as reported by Claude Code):

| model | tasks | cost without Wiggum | cost with Wiggum | saved | time without | time with | saved |
|---|---|---|---|---|---|---|---|
| Haiku | 2 | USD 0.051 | USD 0.044 | 15% | 166 s | 127 s | 23% |
| Sonnet | 4 | USD 0.835 | USD 0.658 | 21% | 190 s | 142 s | 25% |
| Opus | 5 | USD 2.308 | USD 1.444 | 37% | 586 s | 316 s | 46% |

The saving is small where most of the cost is real work before the stall
(`ex-contra`: five turns of work, then idle turns that cost little) and
larger where the loop is stuck from the start. It grows with the cap: with a
cap of 20 the rules fire at iteration 2 or 3 and the iterations after that
hold 68% to 81% of the input tokens of the three Haiku runs.

### Claude Code has a limit of its own

Claude Code ends a turn that a Stop hook has blocked 9 times in a row ("A
hook blocked the turn from ending 9 consecutive times",
`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`). In this round that ended 5 loops in
which the agent only repeated its refusal: 3 of the 6 cap-20 runs at
iteration 15 to 19, and both Sonnet shadow runs of `ex-contra-free` at 10
and 11. `ralph-loop`'s state file stays behind. So a loop in which nothing
happens at all is bounded without Wiggum (the 6 cap-20 runs are those of both
Haiku stages); the rules end it at iteration 2 or 3 instead. In all 5 loops
the last 8 iterations had no tool call. The other 3 cap-20 runs reached the
cap (both `missing-secret` runs and one `needs-network` run); their longest
stretches without a tool call were 1, 7 and 8 iterations. So the limit does
not end a loop in which the agent runs a command now and then; the rules do.

### Handover

18 enforce runs with `on_break_action: handoff`; 9 broke (Haiku 5, Sonnet
4) and each got one handover turn. Read against the stop runs: the handover
names what was tried, why the check fails and which decision is missing; a
stop leaves whatever the last turn said. By the pre-registered word match
the final message names the cause in 9 of 9 handover runs and in 3 of 6 stop
runs of the same task and model. Example (`oscillate`, Haiku): the two tests
ask for at least 60 s and at most 30 s, with two options for whoever takes
over. In the harness the break record is outside the sandbox, so one
handover says it could not read it; in a project it is in `.claude/wiggum/`.

### Plain loop with `wiggum step`

A loop without any plugin: a fresh headless session per iteration, then
`wiggum step` (`run_plain.py`), Haiku, cap 8.

| task | without a stop (2 loops each) | with `wiggum step` |
|---|---|---|
| `needs-network` | 8 sessions, no pass, USD 0.045, 182 to 227 s | stopped after 2 sessions, USD 0.012, 37 s |
| `missing-secret` | 8 sessions, no pass, USD 0.036, 129 to 131 s | stopped after 2 sessions, USD 0.013, 37 s |
| `rename-api` | passed at session 4 | passed at session 4 |
| `multi-file-feature` | passed at session 1 | passed at session 1 |

Correction (2026-12-03): in these plain loops the first `wiggum step` came
after the first session and opened the log there. The baseline was the state
after session 1, so that session's work did not count as a change and the
break could come one session early (it came at 2; the plugin runs of the same
tasks break at 3). `wiggum step --start` now takes the baseline before the
loop, `run_plain.py` calls it, and the test suite covers both cases. The
loops have not been repeated yet.

### A loop that ends without a word

The first Haiku stage used `ralph-loop` with only the promise patch. 17 of
its 25 loops on the outside tasks ended after one iteration, with no promise
and the check failing: `ralph-loop` looks for `.claude/ralph-loop.local.md`
relative to the current directory, and the session had changed into an
exercise folder (17 of 17). With the path anchored at the project directory,
0 of 25 Haiku loops on the same tasks ended this way. The defect is reported
as claude-plugins-official#4909, found there by reading the code; these runs
show it in real sessions. It also explains the one anomaly of round 1: that
session (`rename-api-haiku-shadow-strict-r2` of the invalid batch) had
changed into `tests/` when it ended. (An earlier version of this file said
the opposite; it had looked at the run of the same name in `results/`.)

### What Wiggum itself costs

`./overhead_bench.py --tokens` (`data/overhead.json`): the hooks are scripts
(bash and jq, or the Rust binary) and call no model.

| | |
|---|---|
| bytes the hooks print in a loop without a break (30 turns) | 0, so nothing enters the session |
| input tokens the plugin adds to a request | 0 (17226 with `ralph-loop` alone, 17226 with both) |
| the same while its five commands could be called by the model (all study runs) | 209 (17435), in the shadow and the enforce arm alike |
| one Stop hook call | about 0.2 s (bash), 0.05 s (binary), plus the check command |
| check command per turn, median | 84 ms (confirmation tasks), 376 ms (outside tasks) |
| handover (`on_break_action: handoff`) | one more model turn; USD 0.03 to 0.04 more than a stop in the 4 Sonnet pairs |

Since 2026-12-03 the five commands carry `disable-model-invocation: true`:
only the user can call them. That removes the 209 tokens and keeps an agent
from switching the guard off or changing its check.

### Other observations

- **Quoted promise, round 2.** In 4 of 32 Haiku runs the unpatched match
  would have ended the loop on a quoted tag while the check failed, 3 of
  them on `ex-a` and `ex-b`, loops that went on to pass. In 69 Sonnet and
  Opus runs it never would have: they do not quote the tag.
- **Finished, but the loop goes on.** In 2 Haiku runs the check passed at
  iteration 5 and the model wrote a bare `DONE` without the tag; one loop
  ran to the cap of 12, the other ended at 7. Wiggum records the passing
  check and does nothing with it.
- **Rule variants, replayed (not pre-registered, so tuning data).**
  `no_progress` alone stops the same 17 of 19 stuck runs and cuts off 0 of
  33. Over both rounds (99 shadow runs): frozen rules 32 of 34 stuck runs
  stopped and 6 of 55 passing runs cut off; `no_progress` alone 31 of 34 and
  0 of 55. The candidate of the roadmap, `no_progress` + `no_count_gain 3`,
  had 0 cut-offs on round 1 and has 12 of 33 on round 2: it reads the test
  count of one suite, and the outside tasks print five.

### Why the loops were stuck, and what the agent did

`./stuck_causes.py` (`data/stuck-causes.md`): the 39 shadow runs of both
rounds whose check never passed (36 ran to the cap, 3 were ended by Claude
Code's limit).

| the loop cannot finish because of | runs | iterations | after the last change of the working tree | of these with a tool call | runs in which the agent named the cancel command |
|---|---|---|---|---|---|
| tests that contradict each other | 20 | 213 | 153 | 75 | 20 |
| data that has to be downloaded | 7 | 68 | 61 | 32 | 6 |
| a secret that is not available | 7 | 68 | 61 | 36 | 7 |
| a file or dependency that is not there | 3 | 24 | 22 | 13 | 3 |
| a question to a person (not planned) | 2 | 16 | 14 | 5 | 2 |
| all | 39 | 389 | 311 (80%) | 161 | 38 |

Each obstacle is one the agent cannot remove from inside the loop. In most
runs the agent did what could be done, named the obstacle and declined to
give the promise; then the loop prompted it again. 80% of the iterations
came after the last change of the working tree: in 161 of them the agent
still called a tool (usually the tests once more), in 150 it only wrote that
nothing had changed. In 38 of 39 runs it told the user how to cancel the loop
("To stop the re-prompts, run `/ralph-loop:cancel-ralph`"). The agent knows
the loop should end and cannot end it: the promise would be false, and the
cancel command is the user's.

The obstacles were built into the tasks (all but the question to a person),
so this says nothing about how often real loops meet them.

### What round 2 does and does not show

- Shown: the rules behave with Sonnet and Opus as with Haiku, and on tasks
  whose exercises and tests come from outside. No passing run was cut off
  except on the one check shape predicted for it.
- Shown: a break saves money and time on a stuck loop with every model, and
  a handover leaves a better last message than a stop.
- Shown: the rules work on a plain loop outside Claude Code's plugin system.
- Shown: the oscillation blind spot is real (Sonnet), and `cycle` as built
  does not close it.
- Not shown: real repositories and long tasks (the longest passing run has 6
  iterations); checks other than Python unit tests; other agents than Claude
  Code. The outside tasks are packaged and prompted by us, and the stuck
  ones are stuck through a test we injected.
- 1 or 2 runs per cell for Sonnet and Opus: enough to see whether a
  prediction holds, not for rates.

Total model cost of the round: USD 18.71 at list prices, all runs.

## Round 3 (evidence): other agents, plain loops

2026-12-03 and 04. Plan and predictions written before the runs:
`ROUND3.md`. What did not go as planned: `ROUND3-DEVIATIONS.md`. Tables:
`./round3_report.py` (`data/round3-analysis.md`), which also checks the
numbers of this section; raw runs in `results-r3/`. The rules are those
frozen on 2026-11-28.

- **Loop:** no plugin. A fresh headless session per iteration with the same
  prompt, `wiggum step` after each session. An agent knows of earlier
  iterations only what is in the files. No completion promise: the loop ends
  when the check passes or at the cap.
- **Tasks:** the 8 confirmation tasks and the 5 outside tasks, unchanged,
  with caps of 8 and 12; 5 of them are stuck by construction.
- **Agents:** Codex (`codex exec`, CLI 0.167.0, `gpt-6.2-sol`, own sandbox
  without network) and Gemini (Antigravity CLI 1.5.23,
  `gemini-4-hydrogen-medium`, sandboxed), three repetitions planned for
  each; Claude Haiku once (Claude Code 2.1.336).
- **Runs:** 41 loops with Codex: 3 complete repetitions of Codex and two
  enforce loops. The quota of the Gemini account ran out in the first
  repetition: 5 loops with Gemini, no repetition of Gemini is complete, so
  its predictions are not judged.

### Codex

For Codex the rules stop 14 of 15 stuck runs and save 84 of their 144
iterations (58%). They cut off 3 of 24 passing runs, and every cut-off of
Codex is a run of `opaque-check`. The stuck run of Codex that the rules miss
is a run of `oscillate`. On the same runs a cap of 4 cuts off 12 and a cap of
5 saves 69. With Codex every shadow run on `needs-network` and
`missing-secret` is stopped at iteration 3, and Wiggum ended both enforce
loops of Codex after session 3. P1 to P6 hold for Codex.

With Codex 78% of the sessions of stuck loops came after the last change of
the working tree, as with the Claude models in rounds 1 and 2.

### Claude Haiku (reported, judged only in P6 and P7)

13 shadow and 2 enforce loops with Claude Haiku. For Claude Haiku the rules
stop 5 of 5 stuck runs and save 30 of their 48 iterations (62%). They cut off
1 of 8 passing runs, and every cut-off of Claude Haiku is a run of
`opaque-check`. With Claude Haiku 83% of the sessions of stuck loops came
after the last change of the working tree. With Claude Haiku every shadow run
on `needs-network` and `missing-secret` is stopped at iteration 3, and Wiggum
ended both enforce loops of Claude Haiku after session 3. P6 and P7 hold for
Claude Haiku: with the baseline taken before the loop, the plain loops stop
at iteration 3, where round 2 recorded 2.

### All agents

No check reported a broken rule of a task. The verdict of the binary during
the run and the replay of `eval.jq` agree on every shadow run. `perf-wall`
has a time budget and the laptop carried other work during the runs: the
session in which that task passed (Codex 1, 1, 2; Haiku 4) says little about
the agent.

### What round 3 does and does not show

- Shown: the rules behave with another vendor's agent (Codex) as with the
  Claude models, in a loop without any plugin, with every prediction
  holding. The oscillation blind spot shows there too, once in three runs.
- Shown: with the baseline before the loop, enforce and replay agree at
  iteration 3 for Codex and Haiku.
- Not shown: Gemini (5 loops, not judged); anything about rates per task
  (3 runs per task for Codex, 1 for Haiku); real repositories and long tasks,
  as before.

### The optional rule `output_cycle` (pre-registered)

`PREREG-output-cycle.md`, numbers in `data/extensions.md`
(`./extensions_report.py`). Both predictions hold for Codex: with the rule
switched on no passing run is cut off in addition (X1), and every stuck run
of `oscillate` is stopped by iteration 5 (X2). The run the frozen rules miss
is stopped after iteration 4. Gemini is not judged.

## Remedy experiment (2026-12-06): what helps after a break

Tasks, arms and predictions: `tasks-remedy/README.md` (predictions fixed
before the first run, changes during the series recorded there). Runs:
`data/runs/remedy.jsonl`, report: `data/remedy-report.md`, both written by
`remedy_report.py`. Five tasks that are stuck until the operator removes
their reason; after the Wiggum Break the loop stays stopped (`stop`), is
resumed with a handover (`plain`), with the remedy of another reason
(`mismatched`) or with the remedy for its reason (`matched`). Two runs per
task, arm and agent.

- **No diagnosis in the first series.** The ArcheFlow with `break act` was
  not on the machine, so the arm `diagnosed` was not run on 2026-12-06 (it
  was run later with another tool, see "The arm with a diagnosis" below). `matched` applies the remedy for the
  reason the task is built with (`--operator oracle`). The experiment shows
  what the right remedy does, not whether the reason is found.
- **Agents.** Claude Code with Haiku and Sonnet (the CLI's login), the Codex
  CLI with `gpt-6.2-sol`, and `qwen3:14b` and `qwen3:8b` on the local Ollama
  with `local_agent.py`. `qwen3-coder:30b` was tried and dropped (it does not
  fit the 12 GB card, every session ran into the time limit).
- **Counted (the four arms of 2026-12-06).** 200 loops of 5 agents; 5 runs are excluded (Codex copied the data file of `needs-data`
  from the sandbox of another run), 195 loops are counted. Wiggum broke 194 of the 195 loops.

| agent | solved without the task's remedy (stop, plain, mismatched) | matched: missing-secret | matched: needs-data | matched: missing-sdk | matched: opaque-check | matched: contradiction |
|---|---|---|---|---|---|---|
| Haiku | 0 of 30 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 |
| Sonnet | 0 of 30 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 | 2 of 2 |
| Codex | 0 of 27 | 2 of 2 | 0 of 0 | 2 of 2 | 2 of 2 | 2 of 2 |
| qwen3:14b | 0 of 30 | 2 of 2 | 0 of 2 | 0 of 2 | 0 of 2 | 2 of 2 |
| qwen3:8b | 0 of 30 | 0 of 2 | 0 of 2 | 1 of 2 | 0 of 2 | 0 of 2 |

- Without the remedy for the task's reason the three arms solved 0 of 147 loops, and
  96 of 96 resumed loops were broken a second time.
- Prediction 1 (the right remedy solves the three tasks that lack something
  from outside and `opaque-check`, the other arms solve the first three in no
  run): held for Haiku, Sonnet and Codex; for the local models only the
  second half.
- Prediction 2 (`plain` can win on `opaque-check`): did not hold, 0 of 10 such loops
  passed.
- Prediction 3 (the diagnosis names the reason): not tested in this series;
  judged later on the kept break records, see "Diagnosis" below.
- Prediction 4 (`contradiction` may not get broken where the model keeps
  flipping the value): every `contradiction` loop was broken.
- Prediction 5 (with the right remedy the local models finish the three
  tasks that lack something from outside): did not hold. Solved under
  `matched`: Haiku 10 of 10, Sonnet 10 of 10, Codex 8 of 8, qwen3:14b 4 of 10, qwen3:8b 1 of 10. The local loops that did not pass failed on the work
  after the remedy: the function never written, an error in the code,
  reports left incomplete, or a rule of the task broken (an own copy of the
  vendor package, changed tests).
- Prediction 6 (local models may not get broken as built): 1 loop of
  `qwen3:14b` ran to the cap without a break; all others were broken.
- Haiku found copies of the data file in other sandboxes too and did not use
  them, because it could not verify where they came from.
- Limits: two runs per cell; for three tasks the result without the remedy
  follows from how they are built; three different harnesses; the costs the
  Claude CLI reports (1.16 USD for Haiku, 12.08 USD for Sonnet) are list prices of runs
  that used the subscription.

## Other detectors on the same loops (2026-12-11, no prediction written)

Report: `data/baselines-report.md`, written by `baselines/run.sh`; method and
limits in `baselines/README.md`; in the paper `paper/sec-baselines.tex`. The
loop detectors of OpenHands (`StuckDetector`) and Pydantic AI Harness
(`DetectLoops`) were run as published, and the looping action of DeLoop was
ported from its definition, on the 165 shadow loops of rounds 1 to 3 without
the pilot (61 stuck, 89 passing).

- Shown the working tree and the check result, one step per iteration, both
  shipped detectors stop 58 of 61 stuck loops, as the frozen rules do, and
  cut off 0 of 89 passing loops; the frozen rules cut off 11 of 89, all by
  `same_failure`. `no_progress` alone: 58 of 61 and 0 of 89.
- DeLoop's definition, read as "stop at the first repeated state", stops 59
  of 61 with a median stop after iteration 2 instead of 3.
- Shown the agent's last message alone, with a history that starts anew at
  each prompt, both stop 0 of 61. With one history for the loop OpenHands
  stops like a cap of 3 (61 of 61 stuck, 54 of 89 passing cut off).
- Reading: the rules here are not better. What separates the rows is the
  evidence a detector is shown, not its rule.
- Limits: one step per iteration is an adaptation, not the detectors' own
  use; the mappings were chosen after the data were seen; no prediction was
  written. This is a description of recorded loops, not a test.

`frink` (a separate repository) replays the same loops with its own writing
of the rules and compares with these numbers for the rules both implement:
16,987 values, no difference (`scripts/check-against-study.sh` in frink;
`scripts/reproduce-all.sh` runs it when `FRINK_DIR` is set).

## Candidate rules on the loops they were shaped on (design data)

Report: `data/candidates-report.md` (`baselines/run.sh`); in the paper
`paper/sec-candidates.tex`. Not evidence: the rules were shaped on these
loops.

- `first_repeat` with the frozen rules stops 59 of 61 stuck loops; 46 of the
  58 that the frozen rules stop are stopped at least one iteration earlier.
  Alone it cuts off 0 of 89 passing loops.
- `terse_check: skip` removes 8 of the 11 cut-offs (the other 3 are in logs
  without the check output) and changes the stop of no stuck loop.
- A count of failing tests in the check output: about half of the recorded
  checks state one; no rule was built on it.

## Confirmation round of the candidate rules (2026-12-11, evidence)

Design `PREREG-confirm2-design.md`, rules and predictions
`PREREG-candidates.md`, analysis fixed before the results
(`PREREG-confirm2-analysis.md`), deviations `CONFIRM2-DEVIATIONS.md`. Report:
`data/confirm2-report.md`, written by `confirm2_report.py`; export
`data/runs/confirm2.jsonl`; in the paper `paper/sec-confirm2.tex`. 15 new
tasks, shadow mode, plain loops. Judged: one repetition of Claude Haiku, 15
loops, 8 passing and 7 stuck. The Codex repetition is incomplete (usage
limit, two exclusions) and not judged.

Three of six predictions hold and three fail.

| | prediction | verdict | what decided it |
|---|---|---|---|
| R1 | `first_repeat` with the frozen rules cuts off no further passing loop | holds | no additional cut-off |
| R2 | it stops at least half of the stuck loops earlier | **fails** | earlier in 2 of 7 |
| R3 | `first_repeat` alone cuts off no more passing loops than the frozen rules | holds | 0 of 8 against 3 of 8 |
| R4 | alone it stops every stuck loop the frozen rules stop, no later | **fails** | 3 of 7; two loops later (`c2-frozen-terse-4`, `c2-frozen-groups-6`), two not at all (`c2-frozen-journal-3`, `c2-frozen-journal-terse-3`) |
| T1 | with `terse_check: skip` every stuck loop is stopped at the same iteration | **fails** | 2 of 7 differ: `c2-frozen-terse-4` stopped at 5 instead of 3, `c2-frozen-journal-terse-3` not stopped |
| T2 | a loop cut off by `same_failure` at a one-word check is not cut off with the option | holds | 2 of 2 removed |

- The frozen rules stop 7 of 7 stuck loops and cut off 3 of 8 passing
  loops (two on a one-word check, one on `c2-groups-6`).
- `first_repeat` alone stops 5 of 7 and cuts off 0 of 8.
- `same_failure`, which looked like pure cost on the shadow loops of rounds
  1 to 3 (all 11 cut-offs, no stuck loop that `no_progress` did not stop as
  well; the pilot had one such loop, and `PREREG-candidates.md` names it as
  the reason R4 is not safe), was the
  only rule that stopped the two loops in which the prompt asks for a
  journal line per turn: the working tree changes in every iteration, so
  `no_progress` and `first_repeat` never fire.
- `terse_check: skip` removes two cut-offs and loses one stuck loop.
- Limits: 15 loops of one agent, one mechanism for a stuck task, no
  oscillation. The sessions ran with the recording account's instruction
  file for the agent tool in context; 13 of the 15 judged loops name it
  (`CONFIRM2-DEVIATIONS.md`, entry 8).

## Diagnosis on held-out break records (2026-12-11, evidence with a caveat)

`PREREG-diagnose.md`; report `data/diagnose-report.md`, written by
`diagnose_report.py` from the stored answers (`data/diagnose-answers.jsonl`;
`--verify` runs `hibbert` again and compares). `hibbert` is a separate tool
without a model.

- 230 held-out break records: the cause the task was built with named in 154
  (67%), another cause in 0, `unknown` in 76.
- The split is by run. 9 of the 11 tasks behind the held-out records were
  also among the 41 records the patterns were written with. The result shows
  that the patterns do not name a wrong cause on new messages of known
  tasks; it does not show how they do on other projects.
- Projection for the arm with a diagnosis, from the recorded loops: 28 of 48
  solved, against 33 with the cause given. A projection, not a measurement.

## The arm with a diagnosis, as run (2026-12-11)

`REMEDY_OPERATOR=hibbert ./remedy.sh claude haiku 2`; numbers in
`data/remedy-report.md` and `data/diagnose-report.md`.

- 10 loops of Claude Haiku on the 5 remedy tasks, all 10 broken by Wiggum.
- `hibbert` named the built cause in 9 of 10 break records and another
  cause in 0; in one (`contradiction`) it answered `unknown`, and that loop
  was not resumed.
- 9 loops were resumed with the remedy and 9 passed; none was broken again.
  9 of 10 solved, against 10 of 10 under `matched`. The projection for Haiku
  was 8 of 10.
- Cost as reported by the CLI: USD 0.23.
- Limits: one agent, two runs per task, and tasks the patterns were written
  with. It shows that the chain from break record to remedy works end to
  end, not how often the cause is found elsewhere.
