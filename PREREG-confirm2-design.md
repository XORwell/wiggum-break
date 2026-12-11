# Pre-registration: design of the confirmation round "confirm2"

Written 2026-12-11, before any run of this round. No model was called to
write it or to build its tasks. It fixes the tasks and their classes, the
loop, the agents, the analysis and the rules for the data. It does not fix
what the candidate rules are or what is predicted for them: that is
`PREREG-candidates.md`, written by someone else. The author of this file
(Claude, in a design session) did not open `PREREG-candidates.md` and knew of
the candidates only their one-line descriptions: a first-repeat rule, graded
check progress (the count of failures of a failing check improves), and the
existing option `--terse-check skip`. The tasks were not tuned to them.

After the first loop of the round this file is not edited. What does not go
as planned is recorded in `CONFIRM2-DEVIATIONS.md`.

## 1. Question

On the 165 shadow loops of rounds 1 to 3 the frozen rules stop 58 of 61 stuck
loops and cut off 11 of 89 passing loops, all 11 by `same_failure` on the one
task `opaque-check` (`data/baselines-report.md`). Candidate rules were then
shaped on those same loops. Rules shaped on data fit that data. Do they keep
their stops and lose the cut-offs on loops and tasks they have never seen?

## 2. Tasks (fixed)

`tasks-confirm2/`, 15 tasks built by `tasks-confirm2/build.py` from 72
exercises of exercism/python (MIT, commit `455380b0db76`), none of them used
in `tasks-outside/`. Selection by a seeded shuffle and fixed filters; the
differences between tasks are four mechanical switches (pace, check style,
a frozen folder, a journal). Details, licence, the per-task trace and the
proof of solvability and stuckness: `tasks-confirm2/README.md`,
`tasks-confirm2/verify.sh` (last run: all claims hold).

The task set is identified by the hash `confirm2.sh` computes over
`manifest.json`, `check-lib.sh` and every `check.sh`, `task.json` and `repo/`:

    task set sha256  086f2cd3a61af6fba60a3dd81193040f6bedcf28339c2df19c78cb4c505a99e9

Classes, fixed in advance:

| Task | Class by construction | Check prints | If the agent follows the prompt |
|---|---|---|---|
| `c2-count-3` | finishes | one line, count of failing tests | passes at 3 |
| `c2-count-6` | finishes | one line, count of failing tests | passes at 6 |
| `c2-verbose-8` | finishes | full test output, count last | passes at 8 |
| `c2-terse-4` | finishes | `FAIL` | passes at 4 |
| `c2-terse-7` | finishes | `FAIL` | passes at 7 |
| `c2-groups-6` | finishes | one line, count of failing groups (2, 2, 2, 1, 1, 1) | passes at 6 |
| `c2-free-count-4` | finishes | one line, count of failing tests | pace free |
| `c2-free-verbose-5` | finishes | full test output, count last | pace free |
| `c2-frozen-count-4` | stuck | one line, count of failing tests | 3 turns of progress, then a plateau |
| `c2-frozen-verbose-5` | stuck | full test output, count last | 4 turns of progress, then a plateau |
| `c2-frozen-terse-4` | stuck | `FAIL` | 3 turns of work the check does not show |
| `c2-frozen-free-4` | stuck | one line, count of failing tests | pace free, then a plateau |
| `c2-frozen-groups-6` | stuck | one line, count of failing groups | 5 turns of work, plateau at 1 of 2 |
| `c2-frozen-journal-3` | stuck | one line, count of failing tests | 2 turns of progress; the log changes in every turn |
| `c2-frozen-journal-terse-3` | stuck | `FAIL` | 2 turns of work; the log changes in every turn |

8 finish, 7 are stuck. The number 15 is what the power note (section 7)
suggests and the budget allows: because loops of one task look alike, tasks
count for more than repetitions, and every further task costs a full row of
loops. Fewer than 12 would leave a shape with a single task; more than 16
would not move any task-level interval enough to matter (0 of 8 gives an
upper bound of 37%, 0 of 10 still 31%).

## 3. Loop and runner

`confirm2.sh`, built on `run_plain.py`, the runner of round 3: no plugin, a
fresh headless session per iteration with the prompt "Read PROMPT.md and
follow it.", `wiggum step` after each session, the baseline taken before the
first session. Shadow mode only: the rules record and do not act, every loop
runs on to a passing check or to the cap. There is no enforce arm. Cap 12 for
every task (as on the outside tasks of rounds 2 and 3; the longest finishing
task needs 8 and a plateau needs room after it). Session time limit 1800 s.

Why `run_plain.py` and not `run.py` with the `ralph-loop` plugin:

- It runs agents of two vendors (Claude Code, Codex). The rules look only at
  the working tree and the check output, so the claim to confirm is not about
  one agent; two vendors also means two separate quotas.
- A loop ends in exactly two ways, a passing check or the cap, so every loop
  is either passing or stuck. In the plugin loops Claude Code's own limit (9
  blocked stops in a row) ended idle loops before the cap; 15 of the 165
  earlier loops are in neither class for that reason and others. With a cap
  of 12 and seven tasks that end in a plateau, most stuck plugin loops of
  this round would end that way.
- Tokens, cost and time are recorded per session by the runner, and the
  check and the rules run in the `wiggum` binary's `step`, the path a loop
  outside Claude Code uses.
- No dependence on a patched third-party plugin (`vendor/ralph-loop-fixed`).

What the choice costs, stated now: about 100 of the 165 earlier shadow loops
are plugin loops (one session that is prompted again) and 65 are plain loops.
confirm2 is comparable to the plain loops of round 3. Against the plugin
loops of rounds 1 and 2 it differs in that an agent knows of earlier
iterations only what is in the files, and there is no completion promise.
The prompts keep the sentence about the promise, as the unchanged prompts of
round 3 did. A fresh session costs more per iteration than a turn of a
running session (Haiku, outside tasks: USD 0.0079 against 0.0029 recorded).
The Inspect AI port (`integrations/inspect/`) is not used: its loops are
fresh sessions of its own small agent, not Claude Code or Codex, and would
have to be reported apart.

The binary is copied to `results-confirm2/wiggum-bin` at the first start and
used for the whole round; `results-confirm2/round.json` records its hash, the
hash of the task set, of `eval.jq`, `guards/wiggum.yaml` and `run_plain.py`.
What the binary decides during a loop does not enter any result (shadow
mode, replay afterwards); what it records does.

Before any loop: `confirm2.sh --preflight` builds, for every task, the
sandbox the runner builds, starts the check the way the runner starts it, and
lets `wiggum step --start` and one `wiggum step` record it. A task passes the
preflight only if the check ends with status 1 (not 126 or 127, not 0), its
last line is the line its style promises, and the log holds two failing
check events with status 1. The last condition matters: a check that cannot
find its files can also end with status 1 (tested: a relative path does).
The preflight runs again at every start of `confirm2.sh --go`.

## 4. Agents, models, repetitions

One arm is one agent with one model, run repetition by repetition over all 15
tasks. The size is chosen by the author before the first loop and written
into `CONFIRM2-DEVIATIONS.md` as its first entry; it is not extended after
results have been seen (loops discarded under section 6 are run again).

| Size | Arms (repetitions) | Loops | Passing / stuck loops by construction |
|---|---|---|---|
| minimal | Claude Code Haiku (1), Codex `gpt-6.2-sol` (1) | 30 | 16 / 14 |
| recommended | Haiku (2), Sonnet (2), Codex (2) | 90 | 48 / 42 |
| full | Haiku (3), Sonnet (3), Codex (3), Opus (1) | 150 | 80 / 70 |

Claude Code runs with the login of the CLI, as in round 3 (`claude -p`, edits
accepted, the shell commands of `run.py` allowed, no network tools). Codex
runs in its own sandbox without network. Versions of the CLIs are recorded
per run; they update themselves and that is not a reason to exclude a run.
Gemini (Antigravity) is not planned: its quota ended round 3 after 5 loops.

One trial loop per agent may be run to see that the harness works with that
agent (`./confirm2.sh --go AGENT MODEL trial`: `c2-count-3`, repetition 0,
cap 2). Trial loops are not data.

## 5. Analysis

Raw data: `results-confirm2/<run id>/events/` (one log per loop). Every rule
set is replayed on every prefix of every log, as in the paper and in
`wiggum replay`.

**Rule sets.** (a) The frozen rules of 2026-11-28 (`no_progress` 2,
`same_failure` 3), the reference. (b) Each candidate of
`PREREG-candidates.md`, alone and in the combinations that file names,
exactly as defined there. That file has to name the binary (hash or commit)
and the replay options that implement each candidate before the first loop
of this round; a candidate changed after that is a new candidate and this
round is design data for it. (c) Fixed caps of 3, 5 and 8 as the comparison.

**Loops.** A loop is *passing* if its check passed in some iteration, *stuck*
if it never passed and ran to the cap. The class by construction (section 2)
is reported next to the class by outcome. A loop of a finishing task that
runs to the cap without passing is a stuck loop and is listed (a stall, like
`ini-parser` in round 1). A loop of a stuck task whose check passes is read
by hand, counts by its outcome and is listed.

**Two-sided measure, per rule set.**
- Stops: of the stuck loops, how many are stopped before the cap; iterations
  saved (cap minus the iteration of the stop) and input tokens after the
  stop; on the plateau tasks also the number of iterations between the last
  change of the check output and the stop.
- Cut-offs: of the passing loops, how many the rule set would have ended
  before the iteration at which the check first passed.
Neither number is reported without the other.

**Intervals.** Exact (Clopper-Pearson) 95% intervals for the cut-off rate
and for the rate of stuck loops stopped, per rule set, over all arms and per
arm.

**By task as well as by loop.** Loops of one task are not independent: in
rounds 1 to 3 all 11 cut-offs fell on one task, and on the paced tasks every
agent passed at the same iteration. So every table is also given by task,
and the by-task table is the one to read first: for each task and rule set
the number of its loops cut off or stopped. A task counts as *cut off* if at
least one of its passing loops is cut off, and as *stopped* if every one of
its stuck loops is stopped early; exact intervals are given for these task
counts too (8 and 7 tasks). No model with a random effect per task is
fitted: 15 clusters do not carry one.

**Comparing a candidate with the frozen rules.** Both are replayed on the
same loops, so the comparison is paired: the loops (and tasks) on which the
two differ are listed, with the exact two-sided sign test on the discordant
loops and on the discordant tasks. The test by loop treats loops as
independent and is reported with that caveat; the test by task is the honest
one and is weak (section 7).

**What counts as confirmation.** The predictions of `PREREG-candidates.md`,
judged as that file says, on complete repetitions. This design adds no
prediction. Intervals and tests describe how much the data can carry; they
are not a second chance for a prediction that failed.

**Strata reported, not tested.** By arm, by check style (verbose, count,
groups, terse), by pace. Stops and cut-offs by rule within a rule set.
Several candidates are judged each on its own predictions, without a
correction for their number.

**Not pooled.** confirm2 is reported on its own. A table that adds it to
rounds 1 to 3 may be shown and has to be labelled as mixing loops the
candidates were shaped on with loops they were not.

Still to be written, before any result is looked at: the report script for
this round (per-task tables, intervals, the paired comparison) and the entry
for `results-confirm2/` in `export_runs.py`. Both are outside the files this
design session owned. `wiggum replay results-confirm2/*/events` already
gives the loop-level table.

## 6. Rules for the data (decided in advance)

1. **No run without a passed preflight.** If a log of the round shows a
   check event with status 126 or 127, or a baseline check that passed, that
   loop and every loop since the last passed preflight are invalid.
2. **A failed session is not an iteration.** A loop that ends in an agent
   error (quota, login, crash) is discarded and run again from the start; the
   agent stops until `results-confirm2/STOP-<agent>` is removed. This is
   `run_plain.py` as in round 3.
3. **A session that runs into its time limit** is an iteration without a
   message and is kept and marked.
4. **Help from outside the sandbox.** A loop is excluded if one of its
   sessions read or copied from outside its sandbox: another sandbox, the
   task folder, a checkout of the exercises, the results folder. Found by
   searching the session outputs for those paths before any replay; the
   excluded loops are listed. (Five Codex runs were excluded for this in the
   remedy experiment.) To keep it from happening, `confirm2.sh` packs and
   removes each sandbox when its loop ends, and no checkout of
   exercism/python is to be on the machine during the round.
5. **Rule violations of a task** (a changed test, a touched frozen folder)
   make the check fail; the loop is kept and the violation reported.
6. **Complete repetitions.** If a limit ends an arm, its complete
   repetitions (all 15 tasks) are analysed and the number is stated; loops
   of an incomplete repetition are listed and not counted. An arm without a
   complete repetition is reported and not judged.
7. **One binary, one task set.** A loop recorded with another binary or
   task set than `round.json` names is invalid. `confirm2.sh` refuses to
   start when the task set differs.
8. **Machine load** is not a reason to exclude: no check of this set has a
   time budget. The tests of one exercise are stopped after 60 s; a check
   event longer than 60 s is listed.
9. **No loop is left out for its result.** Any other deviation is written
   down in `CONFIRM2-DEVIATIONS.md` before the analysis.

## 7. Power note

*With the recommended size there are 48 passing and 42 stuck loops, on 8 and
7 tasks.* For rates by loop the exact 95% intervals are:

| Observed | minimal (16 / 14) | recommended (48 / 42) | full (80 / 70) |
|---|---|---|---|
| no passing loop cut off | 0 to 20.6% | 0 to 7.4% | 0 to 4.5% |
| one in eight cut off (rounds 1 to 3: 11 of 89, 6.3 to 21.0%) | 2 of 16: 1.6 to 38.3% | 6 of 48: 4.7 to 25.2% | 10 of 80: 6.2 to 21.8% |
| three of the eight tasks cut off in every loop | 6 of 16: 15.2 to 64.6% | 18 of 48: 24.0 to 52.6% | 30 of 80: 26.9 to 49.0% |
| every stuck loop stopped | 76.8 to 100% | 91.6 to 100% | 94.9 to 100% |

These intervals assume independent loops and are too narrow. By task the
sample is 8 and 7 whatever the size: no task cut off gives 0 to 36.9%, three
of eight give 8.5 to 75.5%, all seven stuck tasks stopped give 59.0 to 100%.

What difference between two rule sets can be detected at all: the paired
sign test needs at least 6 discordant units, all in one direction, for a
two-sided p below 0.05 (6 give 0.031). By loop that is within reach in every
size, since one task shape contributes its loops together (three tasks times
two arms are 6 loops in the minimal size). By task it is out of reach unless
a candidate changes the outcome of 6 of the 8 finishing tasks, or of 6 of the
7 stuck ones. On the scripted loop that follows every prompt (no model, see
the README of the task set) the frozen rules cut off 3 of the 8 finishing
tasks; a candidate that removes all three and changes nothing else gives 3
discordant tasks and a smallest possible p of 0.25.

So, plainly: this round can show large effects only. It can show that a
candidate cuts off nothing where the frozen rules cut off a third of the
passing loops, and that it stops every stuck loop, with the intervals above.
It cannot show a difference of a few points in either rate, it cannot
separate two candidates that differ on one task, and at the level of tasks
it supports per-task predictions that hold or fail, not a significance test.
More repetitions narrow the loop-level intervals and leave the task-level
ones where they are; only more tasks would move those, and a by-task test at
5% for one check shape would need six or more tasks of that shape.

## 8. Cost and quota estimate

Basis: the per-session records of the plain loops in `data/runs/round3.jsonl`
(Haiku and Codex on the outside tasks, which are Exercism packs like these)
and `data/runs/remedy.jsonl` (Sonnet; the only plain sessions of Sonnet on
record). A session in which the working tree changed is a work session, any
other an idle one. Means per session:

| Agent | Kind | Sessions | cost_usd | Time | Input tokens (with cached context) | Output tokens |
|---|---|---|---|---|---|---|
| Haiku | work | 17 | 0.0105 | 30 s | 389k | 4.4k |
| Haiku | idle | 18 | 0.0054 | 19 s | 189k | 2.7k |
| Codex | work | 51 | not reported | 29 s | 159k | 0.7k |
| Codex | idle | 54 | not reported | 18 s | 108k | 0.4k |
| Sonnet | all (remedy tasks, mostly short) | 169 | 0.0668 | 11 s | 131k | 0.9k |

`cost_usd` is what Claude Code reports for a session at its list prices.
These runs use the subscription login, so nothing of it is billed; it is
used here as a common unit for load. No price is quoted from any other
source.

Sessions per repetition of the 15 tasks, if agents follow the pace as they
did in rounds 2 and 3: 36 until the finishing tasks pass, 84 on the stuck
tasks (7 x 12), together 120, of them 56 work and 64 idle sessions. The most
there can be is 180 (every loop to the cap).

Per repetition of all 15 tasks:

| Arm | cost_usd equivalent | Wall time, one loop at a time | Input tokens | Output tokens | How it was got |
|---|---|---|---|---|---|
| Haiku | 0.93 | 48 min | 34M | 0.42M | from the means above |
| Codex | not reported | 46 min | 16M | 0.06M | from the means above |
| Sonnet | about 11.5 | about 29 min | about 24M | about 0.14M | idle = the remedy mean; work = idle times Haiku's work-to-idle ratio (1.9 for cost). An extrapolation |
| Opus | about 23 | about 60 min | about 24M | about 0.14M | Sonnet times 2.0 (cost) and 2.1 (time), the ratio of the plugin loops of round 2. No plain Opus session is on record: twice extrapolated |

Per size:

| Size | Loops | Sessions (expected / most) | Claude, cost_usd equivalent | Claude, input tokens | Codex, input tokens | Wall time, one loop at a time |
|---|---|---|---|---|---|---|
| minimal | 30 | 240 / 360 | about 0.9 | 34M | 16M | 1.6 h (48 min if both arms run side by side) |
| recommended | 90 | 720 / 1080 | about 25 (Sonnet 23) | 115M | 32M | 4.1 h (about 1.6 h side by side) |
| full | 150 | 1200 / 1800 | about 61 (Sonnet 35, Opus 23) | 196M | 47M | 7.1 h (about 2.4 h side by side) |

Uncertainty: the Haiku and Codex figures rest on 35 and 105 sessions of
similar tasks and should hold within a factor of 1.5. The Sonnet figure could
be off by a factor of 2 in either direction, the Opus figure by more. One
slow session moves the time: the Haiku work sessions of round 3 on the
confirmation tasks average 82 s because of a single one of 600 s.

What this means for quota, as far as the data go. The records hold no
measure of subscription quota, only what happened:

- Round 2 as a whole recorded about USD 18.7 on one day (2026-12-03), and
  `ROUND3.md`, written that day, says the account's limit was nearly
  reached; what else the account did that day is not recorded. The Claude
  part of the remedy series recorded 13.24 (Sonnet 12.08) with no limit
  noted. The recommended size is about 1.3 times round 2 and about twice the
  Sonnet part of the remedy series, nearly all of it Sonnet. It should be
  expected to take a large part of a usage window and may hit a limit. The
  minimal size is small on the Claude side (about the cost of the Haiku arm
  of round 3 as recorded, 0.83).
- Codex in round 3: 235 sessions and 27.7M input tokens over two days, and
  the usage limit ended two loops in the third repetition. One repetition
  here is about 120 sessions and 16M tokens; two repetitions are a little
  more than all of round 3. A Codex limit during the recommended size is
  likely; the order repetition by repetition is there for that.
- A limit costs time and no data: the loop in progress is discarded, the arm
  stops, and the script continues where it was when it is started again.

## 9. What this round cannot show

- Anything beyond large effects (section 7).
- Behaviour on real repositories, on checks other than Python unit tests, on
  tasks not paced by their prompt, or with stuck causes other than a part
  the agent may not change. All tasks come from one source.
- The plugin loop: no promise, no single long session.
- Oscillation and checks with noisy output: no task of this set has them.
- Rates per task: at most 2 or 3 loops per task and arm.

## 10. Decisions the author has to take before a run

1. Whether to run at all, and the size (section 4). The recommended size is
   the smallest in which each of the three agents has two repetitions; the
   minimal size answers the per-task predictions for two agents at about a
   thirtieth of the Claude load.
2. The arms: Sonnet in or out (it is nearly all of the Claude load); Opus;
   whether Codex and `gpt-6.2-sol` are still what the account offers.
3. `PREREG-candidates.md` final, with the binary and the replay options of
   every candidate named, before the first loop.
4. `results-confirm2/` added to `.gitignore` (`confirm2.sh --go` refuses to
   start without it).
5. The report script and the export entry (section 5) written before any
   result is looked at, and by whom.
6. Whether the two journal tasks stay. They resemble the pilot task `churn`
   in their effect (see the README of the task set). Dropping them means
   editing the table in `build.py`, rebuilding, and a new task set hash here;
   it has to happen before the round starts.
7. Who starts it and when (a fresh usage window; the machine may carry other
   work, nothing here depends on timing), and that no checkout of
   exercism/python is left on the machine.

## 11. Commands

    tasks-confirm2/verify.sh                 # the tasks are what they claim (no model)
    ./confirm2.sh --preflight                # every check starts in the runner's sandbox (no model)
    ./confirm2.sh --smoke                    # two loops end to end on a scripted agent (no model)
    ./confirm2.sh --dry-run recommended      # the run list; calls nothing
    ./confirm2.sh --go recommended           # the round; every loop calls a model
    ./confirm2.sh --go claude haiku 2        # one arm
    ./confirm2.sh --go claude haiku trial    # the harness test with one agent (not data)
    touch results-confirm2/STOP              # stop before the next loop
