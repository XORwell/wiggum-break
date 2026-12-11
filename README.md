# wiggum-break

Ends a Ralph loop (Anthropic's `ralph-loop` plugin for Claude Code) that no
longer makes progress. It runs next to the unmodified plugin, calls no model
and adds no tokens to a request.

- The plugin and its manual: [`plugin/wiggum-break/`](plugin/wiggum-break/README.md)
- The `wiggum` binary (optional, and for loops that are not `ralph-loop`): `cli/`
- Any other agent loop: `wiggum step`, see [The binary and other loops](#the-binary-and-other-loops)

This repository also holds the study that tests whether that works:
`RESULTS.md` and the report `paper/wiggum-break.pdf` (all rounds), with the
recorded loops in `data/runs/`. `scripts/reproduce-all.sh` rebuilds every
number from them without calling a model. What is under which licence is in
`LICENSES.md`.

## Install

In Claude Code, with the `ralph-loop` plugin from the official marketplace
installed:

```
/plugin marketplace add XORwell/wiggum-break
/plugin install wiggum-break@wiggum-break
```

Or from a checkout, without installing:

```bash
claude --plugin-dir /path/to/wiggum-break/plugin/wiggum-break
```

Then tell it your check and start the loop as usual:

```
/wiggum-break:check python3 -m pytest -q
/ralph-loop:ralph-loop Fix the tests --completion-promise DONE --max-iterations 20
```

Needs `bash`, `git`, `jq` and `perl`, on Linux or macOS. To watch what it
would do before it ends anything: `/wiggum-break:mode shadow`.

## The rules

After every Ralph iteration the plugin runs a check command and hashes the git
working tree. It breaks the loop when

- `wiggum:no_progress`: tree and check output unchanged for 2 turns, or
- `wiggum:same_failure`: the same failing check output 3 times in a row.

The rules are frozen in `guards/wiggum.yaml` and implemented standalone in
`plugin/wiggum-break/scripts/eval.jq`. The file is written in the guard
format of ArcheFlow, a separate tool that Wiggum does not need.

ArcheFlow took the first rule over as its default `loop:no_progress` on
2026-12-03. Its list as it was during the study (`loop:no_change`, the
tree-only rule the reports compare against) is kept in
`guards/archeflow-loop-as-built.yaml`, and `analyze.py` replays that file.
`archeflow guards bench data/runs/round2.jsonl --defaults none --guards
guards/wiggum.yaml ...` replays any guard list on the recorded loops and
gives the numbers of `RESULTS.md` a second time, from another implementation.

## What it adds to a loop

- a **second brake** next to the iteration limit: the two rules above look
  at what happened in each turn instead of counting turns;
- a **warning when a completion promise and the check disagree**, so a run
  that says "done" with failing tests does not look like a success;
- **`stop_on_pass`**: the loop ends when the check passes, so the check and
  not the promise is the completion condition;
- **`protect`**: files the agent must not change (the tests, the check). A
  change breaks the loop even when the check passes;
- a **break record** per stuck loop (rule, last check output, last message,
  changed files, diff), so a person or another agent can take over without
  reading the transcript;
- **`on_break`**: a command per break (notification, webhook, ticket), and
  optionally one **handover turn** instead of a hard stop;
- **shadow mode** and an **event log** per loop, to watch what Wiggum would
  do before letting it act;
- **`wiggum replay`**: a stop rule tested on loop logs you recorded, without
  a model call;
- **`wiggum doctor`**: checks a project before a loop runs, including a
  check command the rules cannot judge;
- **`terse_check: skip`**, for a check that prints one word;
- **`resources`**: a limit on the processes and the disk space a loop leaves
  behind from one iteration to the next, for a loop that gets on with its
  task and fills the machine while doing so (binary only, processes on
  Linux only);
- optional, experimental rules for loops that go back and forth, keep
  asking for a human, or repeat a state they were in before
  (`first_repeat`, binary only); see the plugin README, "Configuration".

What it does not do is in the plugin README under "Limits".

## Layout

| Path | Content |
|---|---|
| `plugin/wiggum-break/` | the plugin: hooks, commands, `scripts/wiggum.sh`, `scripts/eval.jq` |
| `cli/` | `wiggum`, a Rust binary: `eval`, `status` and the hooks (`hook prompt\|stop`), checked against the bash versions by the tests |
| `.claude-plugin/marketplace.json` | local marketplace for installing the plugin |
| `guards/wiggum.yaml` | the frozen rules as an ArcheFlow guard file |
| `integrations/freehand/` | Wiggum beside Freehand (`microsoft/FreeHand`): hook shim, installer, offline rig |
| `tests/run-tests.sh` | own checks and the agreement of the bash and Rust versions, no model calls |

`examples/own-loop/` holds a guide and working examples for any agent loop
with Wiggum and ArcheFlow: `loop.sh`, `loop.py`, own stop rules, causes and
remedies, a demo without a model. It needs the `archeflow` binary, so it and
every passage between the archeflow markers are left out of the public
snapshot until that binary is public.

## The binary and other loops

The Rust binary (optional; when it is on the PATH, the plugin's hooks hand
their work to it, see the plugin README):

```bash
cd cli && cargo build --release                       # target/release/wiggum
wiggum eval .claude/wiggum/<loop>.jsonl                # verdict, as eval.jq prints it
wiggum eval --rules '{"asks_human":{"turns":2}}' LOG   # with optional patterns
wiggum replay                                          # the frozen rules on this project's loop logs
wiggum replay --rules '{"output_cycle":{"turns":2}}' LOGS.jsonl   # one loop per line
wiggum replay --rules '{"first_repeat":{"turns":1}}' --terse-check skip LOGS.jsonl
wiggum replay --json --caps 3,5 LOGDIR                 # per loop: stop, rule, iterations saved
wiggum status                                          # as /wiggum-break:status
wiggum hook prompt|stop                                # the plugin's hooks, as wiggum.sh runs them
```

Any other agent loop (not Claude Code's `ralph-loop`) can call `wiggum step`
after each iteration. It runs the check, hashes the tree, applies the same
rules, writes the same log and break record and runs `on_break`;
configuration as for the plugin (`.claude/wiggum.json`, `WIGGUM_*`). It
prints one JSON line and exits with 3 when Wiggum breaks the loop:

```bash
export WIGGUM_CHECK='python3 -m pytest -q'
wiggum step --start                                      # baseline before the loop
while true; do
  my-agent --prompt-file PROMPT.md > last-message.txt   # one iteration
  wiggum step --message-file last-message.txt || break  # 3: stuck, stop
done
```

A worked integration of this kind, for a harness that is not Claude Code, is
in [`integrations/freehand/`](integrations/freehand/README.md). Freehand's
`bash` tool is its only tool, so its `post_bash` hook is an exact iteration
boundary and `pre_bash` is the one hook that can refuse a command. The shim
needs no change to the harness and has three modes: record only, refuse once
with the evidence, or refuse every command until an operator steps in. Its
own checks are in `tests/freehand-tests.sh`, which runs separately from the
main suite.

Wiggum's two rules are fixed. A stop rule of your own, evaluated by your
loop, can still end it: `wiggum step --break RULE --reason TEXT` records
that stop as Wiggum records its own (event, break record, `on_break`,
closed log), so the loop is resumed the same way.

With ArcheFlow such rules are guards, evaluated on the same log
(`archeflow guards check`), and a break is diagnosed: `archeflow break act
<record> --remedies FILE` runs the command an operator wrote down for the
diagnosed cause. A working loop of this kind in bash and in Python, with
stop rules, causes and remedies of your own and a demo that needs no model,
is in [`examples/own-loop/`](examples/own-loop/README.md).

After a break the loop can go on once something was done about its cause:
`wiggum step --start --resume` opens the next loop log, which names the
broken one (`run.start`: `resumed_from`, `resume`). A loop is resumed at most
`resume_max` times (`WIGGUM_RESUME_MAX`, default 1); after that the answer is
a break with the guard `wiggum:resume_limit` and exit status 3. The plugin's
hooks for `ralph-loop` do not resume.

### After the break

Wiggum ends the loop and hands over a record. Why the loop was stuck and
what to do about it is not Wiggum's part: its rules compare hashes and are
fixed, while naming a cause means reading text and being wrong in a costlier
way. That is the job of another tool, and the interface is the break record
plus `on_break`, the one command Wiggum runs at a break with the record on
stdin.

`hibbert` is such a tool, separate from this repository. `hibbert diagnose`
reads the record and names a cause from a fixed list (a missing secret, a
missing dependency, no network, a check that says nothing, contradicting
requirements) or answers `unknown`; `hibbert remedy` runs the command an
operator wrote down for that cause. Neither uses a model. Wired to a break:

```json
{"on_break": "hibbert diagnose -"}
```

The answer lands in the record (`on_break.output_tail`, exit status in
`on_break.exit`), where a handover turn or your own loop reads it. A loop
driven by `wiggum step` can then run `hibbert remedy <record> --run` and
resume once. Wiggum works the same with any other command in that place, or
with none.

`wiggum step --start` takes the baseline (working tree and check) before the
first iteration. Without it the first `wiggum step` opens the log, the
baseline is the state after the first iteration, and a break can come one
turn early. `wiggum step --new` starts a new loop log with an iteration;
after a break the next step does.

## Tests

```bash
tests/run-tests.sh
```

No model calls. A section whose inputs are missing is skipped and says so.

`tests/run-tests.sh` compares `wiggum eval` with `eval.jq` byte for byte
(synthetic logs, edge cases for the regexes and malformed input, every prefix
of the recorded runs) and `wiggum status` with `wiggum.sh status`
(`WIGGUM_BIN` to test another build). The end-to-end hook tests run three
times: the bash hooks with `eval.jq`, the bash hooks with the binary, and the
hooks in Rust (`wiggum hook`); a further test checks that bash and Rust hash
the same tree and check output alike.

```bash
tests/freehand-tests.sh
```

The Freehand integration has its own suite, because it needs git work trees
of its own and, for its last section, the `freehand` command on the PATH;
that section is skipped when it is not there.

`extensions_report.py` runs in the
tests too: `wiggum replay` against the rules written a second time in
Python, and `paper/sec-extensions.tex` against the data.

Until the release binary is rebuilt (it is pinned while study round 3 runs,
`ROUND3-DEVIATIONS.md`), build the current one next to it and name it:

```bash
cd cli && CARGO_TARGET_DIR=target-loop cargo build --release
WIGGUM_BIN=$PWD/target-loop/release/wiggum bash ../tests/run-tests.sh
```

## What it has shown so far

From real headless Claude Code sessions (Claude Haiku 5.5, 15 small tasks,
details and limits in `RESULTS.md`):

- **It found a bug in `ralph-loop`.** Wiggum checks every completion promise
  against the check command. That exposed that `ralph-loop` ends a loop on a
  promise tag the model only *quotes* while refusing ("I'm not going to
  output `<promise>DONE</promise>` because the tests still fail"). On the
  unmodified plugin, 10 of 21 runs that never passed their check ended this
  way, reported as "Detected `<promise>DONE</promise>`". Replaying 230
  recorded iterations through the current hook gives 38 false completions;
  a one-line fix gives 0 and keeps all 25 genuine ones. Reported upstream
  with numbers, a repro and the fix:
  [claude-plugins-official#5605](https://github.com/anthropics/claude-plugins-official/pull/5605#issuecomment-7274293432),
  [claude-code#81827](https://github.com/anthropics/claude-code/issues/81827#issuecomment-7277144056).
- **It tells a real finish from a claimed one.** All 65 final messages with
  the tag on its own line passed the check; all 16 that only quoted it
  failed. Wiggum warns when promise and check disagree, so a run that says
  "done" with failing tests no longer looks like a success.
- **It ends stuck loops early, and fewer good ones than a cap does.** On 8
  new tasks with predictions written down before the runs, it stopped all 11
  stuck loops by iteration 3 and saved 66% of their iterations (45% of input
  tokens). It cut off 3 of 13 loops that would have passed, all on the one
  task predicted for it (a check whose output does not show progress). A
  fixed cap of 3 saves about as much and cuts off 7 of 13.
- **It catches stalls it was not built for.** In two runs the agent noticed
  a conflict in the task and asked for a human decision in every turn;
  nobody answers inside a Ralph loop. Wiggum stopped both at iteration 3
  instead of letting them idle to the cap.
- **It showed why simpler stop rules fail.** Replayed on the pilot runs, a
  rule that only watches the working tree (ArcheFlow's `loop:no_change`)
  stopped all three runs of one task at iteration 2, although they converted
  one file per turn and passed at iteration 6: their output went to a
  git-ignored folder, so the tree hash never moved. A rule on the raw check
  output was held up from iteration 3 to 5 by a timing line ("Ran 4 tests in
  0.001s"). Wiggum's rules need both the tree and the check output to stand
  still, with durations removed, and keep those runs.

Round 2 (Haiku, Sonnet and Opus 5.5; 5 more tasks built from Exercism
exercises; 146 loops; predictions written down before the runs):

- **It holds with stronger models and outside tasks.** On 54 shadow runs the
  rules stop 17 of 19 stuck loops and cut off 3 of 33 passing ones, all three
  on the one check shape predicted for it. Fixed caps of 2 to 4 cut off 18
  to 21 of the 33.
- **It showed what a stuck loop does.** The 39 stuck runs could not finish
  for reasons outside the agent's reach: no network for a download, a
  missing secret, a missing dependency, tests that contradict each other, a
  question nobody answers. The agent said so and was prompted again: 80% of
  the iterations came after the last change of the working tree, and in 38
  of 39 runs the agent told the user how to cancel the loop.
- **It costs no tokens.** The hooks are scripts and call no model; they
  print nothing into the session and the plugin adds 0 tokens to a request
  (`overhead_bench.py`). Per turn it takes about 0.2 s (0.05 s with the
  binary) plus the check command. Only the optional handover uses the model,
  for one turn.
- **It lets progress happen and stops the stall.** On a task where four of
  five exercises can be solved and the fifth cannot, every model had
  four passing after iteration 4 and the rules fired at 7.
- **A break saves money and time.** Stuck tasks cost 15% (Haiku), 21%
  (Sonnet) and 37% (Opus) less with Wiggum than without, and took 23% to 46%
  less time, at caps of 8 and 12. With a cap of 20 the iterations after the
  break hold 68% to 81% of the input tokens.
- **A handover beats a stop.** In 9 of 9 handover runs the last message
  names the cause of the stall and the decision that is missing; after a
  plain stop it does in 3 of 6.
- **It works without the plugin system.** A plain loop (fresh session per
  iteration, `wiggum step` after each) on two stuck tasks ended after 2
  sessions instead of 8, at a third of the cost; two finishing tasks were
  left alone.
- **It also held with an agent from another vendor.** In round 3 the same rules ran on
  plain loops with OpenAI's Codex CLI, with predictions written down before.
  For Codex the rules stop 14 of 15 stuck runs and cut off 3 of 24 passing
  runs, all on the one check shape predicted for it; P1 to P6 hold for
  Codex. The Gemini arm ended early on its account quota and is not judged
  (`RESULTS.md`, round 3).
- **It showed a second way `ralph-loop` fails.** 17 of 25 loops ended after
  one iteration without a word, because the agent had changed into a
  subfolder and `ralph-loop` looks for its state file in the current
  directory (reported by others as
  [claude-plugins-official#4909](https://github.com/anthropics/claude-plugins-official/issues/4909),
  from reading the code; these are the first live numbers).
- **It found its own limits.** Sonnet flips a value back and forth on a
  contradiction, and neither the rules nor the optional `cycle` pattern stop
  that. One loop ran 7 iterations past a passing check because the model
  wrote `DONE` without the tag. Claude Code itself ends a loop after 9
  blocked turns in a row, so a loop in which nothing happens at all is
  bounded without Wiggum, later.

What it adds beyond stopping:

- a **break record** per stuck loop (rule, last check output, last message,
  changed files, diff), so a person or another agent can take over without
  reading the transcript;
- **`on_break`**: a command per break (notification, webhook, ticket);
- **handover instead of a hard stop**: one more turn in which Claude writes a
  handover or passes the record to a subagent or MCP tool, at most once per
  session;
- **a record another tool can diagnose.** Wiggum does not say why a loop
  was stuck. `hibbert`, a separate tool, reads the break record and names
  the cause without a model. Its patterns were written with 41 records in
  view and then run once on 230 held-out records (`PREREG-diagnose.md`): it
  named the cause the task was built with in 154 of 230, answered `unknown`
  in 76 and named another cause in 0 (`data/diagnose-report.md`, written by
  `diagnose_report.py`). The split is by run, not by task, and 9 of the 11
  tasks behind the held-out records were also design data, so this shows
  that the patterns do not misfire on new messages, not that they carry to
  other projects. The arm of the remedy experiment in which `hibbert` names
  the cause and runs the remedy was run later with Haiku: 9 of 10 loops
  solved, against a projection of 8 of 10 from the earlier records and 10 of
  10 with the cause given; in the tenth loop the answer was `unknown` and
  nothing was resumed (`data/remedy-report.md`). The tasks of that arm are
  tasks the patterns were written with. ArcheFlow's `archeflow break
  diagnose` does the same job with its own causes
  (`data/diagnosis-agreement.md`);
- **any agent loop**, not only `ralph-loop`: `wiggum step` after each
  iteration;
- an **event log** per loop in ArcheFlow's format, replayable with
  `archeflow guards check`, and **shadow mode** to watch what Wiggum would
  do before letting it act;
- a way to **test a stop rule before using it**: `wiggum replay` reads
  recorded loop logs (your own shadow logs, or `data/runs/`) and prints
  which stuck loops a rule set ends, how many iterations that saves and
  which good loops it would cut off, next to fixed caps, without a model
  call. `extensions_report.py` computes the same in Python and the two agree
  on all 351 recorded loops;
- an optional rule for **loops that go back and forth**, `output_cycle`
  (binary only): it compares the check output alone. Designed on rounds 1
  and 2, tested on round 3 with two predictions written down before
  (`PREREG-output-cycle.md`): both hold for Codex, the one alternating loop
  the frozen rules miss is stopped after iteration 4, no passing loop is cut
  off in addition. Gemini is not judged (no complete repetition);
- an optional rule that **stops at the first repeated state**,
  `first_repeat` (binary only): it breaks after the first iteration that
  leaves the working tree and the failing check output where an earlier
  iteration of the loop left them; the state before the first iteration
  does not count. It is the looping action of DeLoop (arXiv 2610.19376) read
  as a stop rule. Design data only: on the 165 shadow loops of rounds 1 to
  3, the loops it was shaped on, it stops 59 of 61 stuck loops with a median
  stop after iteration 2 where the frozen rules have 58 and 3, and alone it
  cuts off 0 of 89 passing loops. Added to the frozen rules it keeps their
  cut-offs, which come from `same_failure` (`data/candidates-report.md`).
  Then tested on 15 new tasks with predictions written down before
  (`PREREG-candidates.md`, `data/confirm2-report.md`; 15 loops of Haiku
  judged, 7 stuck and 8 passing). Two of its four predictions failed. It
  was earlier than the frozen rules in 2 of 7 stuck loops, where at least
  half were predicted. Alone it cut off 0 of 8 passing loops (predicted: no
  more than the frozen rules, which cut off 3) and stopped 5 of 7 stuck loops: the two it missed write a journal line in
  every turn, so no state repeats, and only `same_failure` stopped them. It
  stays off by default and is no replacement for the frozen rules;
- **`stop_on_pass`**: the loop ends when the check passes, so the check and
  not the promise is the completion condition. In the recorded loops 4 of 86
  passing loops went on after their first pass, for 11 iterations;
- **`protect`**: files the agent must not change (the tests, the check). A
  change breaks the loop even when the check passes. No recorded loop
  changed a test, so the study does not show how often this is needed;
- **`terse_check: skip`**, for a check that prints one word. Over rounds 1
  to 3 the frozen rules cut off 11 of 127 passing loops, all on the task
  `opaque-check`, whose check prints only `INCOMPLETE`, and all by
  `wiggum:same_failure`: the word stays the same while the task advances.
  With the option, `same_failure` does not count a failing output of one
  line without a number. On the recorded loops `terse_check: skip` removes 8
  of the 11 cut-offs; the other 3 are in logs that did not record the check
  output. The loops that never pass are stopped as before (67 of 136). These
  loops are the data the option was designed on, so this shows that it does
  what it was built for, not that it holds on new tasks. On the 15 new
  tasks of the confirmation round (`data/confirm2-report.md`) it removed
  the 2 cut-offs on a one-word check, as predicted, and added none. The
  prediction that the stuck loops are stopped as before failed in 2 of 7:
  one stuck loop on a one-word check was stopped at iteration 5 instead of
  3, and one, which also changes a file in every turn, was not stopped at
  all. The option trades cut-offs for stuck loops that run on;
- **`wiggum doctor`**: checks a project before a loop runs. The hooks never
  fail a session, so a setting they cannot read is ignored and a check they
  cannot judge means no break, both without a word. The doctor names an
  invalid `.claude/wiggum.json`, unknown keys and values that would be
  ignored, and runs the check twice: a check that prints nothing when it
  fails, prints something else on every run (time stamps, random order) or
  writes into the working tree leaves the default rules nothing to compare,
  and they never fire. The tests show each of the three with the rules
  themselves: a loop in which nothing changes runs on for six iterations,
  and is stopped after iteration 2 once the check is sound
  (`tests/run-tests.sh`, section 8). It also warns of a terse check; on the
  recorded outputs that test flags 1 of the 14 tasks with a recorded failing
  output, `opaque-check`, the task of all 11 cut-offs.

The numbers of `replay`, `output_cycle`, `stop_on_pass` and `protect` are in
`data/extensions.md`, written and checked by `extensions_report.py`; those
of `terse_check` and the doctor's terse test in `data/maturity.md`, by
`maturity_report.py`.

`data/candidates-report.md` (written by `baselines/run.sh`) replays
`terse_check: skip` and `first_repeat` on the evaluation sample of the
comparison with other detectors, and measures how many recorded checks state
a count of failing tests (about half, all in the unittest format). Nothing
was built on that count: a rule that needs the check output to repeat cannot
fire at a check whose count has fallen, so a count cannot hold back any of
the rules here. All of it is design data and labelled so.

`data/baselines-report.md` (also `baselines/run.sh`) replays the loop
detectors of two other frameworks, as published, on the same recorded loops.
Shown the working tree and the check result of each iteration, OpenHands'
`StuckDetector` and Pydantic AI Harness' `DetectLoops` each stop 58 of 61
stuck loops, as the frozen rules do, and cut off 0 of 89 passing loops where
the frozen rules cut off 11. Shown the agent's last message alone they stop
none, or stop like a cap of 3. Wiggum's rules are not better than theirs;
what differs is the evidence, which is outside the transcript. One step per
iteration is not how those detectors are used in their own harness, and no
prediction was written for this comparison.

Not shown yet: real repositories, tasks longer than 6 iterations, checks
other than Python unit tests, a third vendor's agent (`RESULTS.md`, "What
round 2 does and does not show" and round 3).

## Layout of the study

| Path | Content |
|---|---|
| `guards/archeflow-loop-as-built.yaml` | ArcheFlow's default loop guards as they were during the study |
| `diagnosis_check.py` | does `archeflow break diagnose` name the cause a task was built with? writes `data/diagnosis-agreement.md`, no model calls |
| `diagnose_report.py`, `PREREG-diagnose.md` | does `hibbert diagnose` (a separate tool, `HIBBERT_BIN`) name it? design and test split fixed before the test side was opened; writes `data/diagnose-answers.jsonl` and `data/diagnose-report.md`, checks the subsection of `paper/sec-remedy.tex`; no model calls |
| `tasks-remedy/` | five tasks that cannot be finished until the operator removes their cause, with remedies and decoys (`tasks-remedy/README.md`) |
| `run_remedy.py`, `remedy.sh`, `remedy_report.py` | the remedy experiment: after a break stop, plain handover, mismatched remedy or matched remedy, then one resume. Run on 2026-12-06 with the cause taken from the task (`--operator oracle`); the arm `diagnosed`, in which `hibbert` names the cause, was run on 2026-12-11 with Haiku (10 loops). `remedy_report.py --export` writes `data/runs/remedy.jsonl` and stops if a private string is left |
| `baselines/` | the detectors of OpenHands and Pydantic AI Harness and the definition of DeLoop replayed on the recorded loops, and the candidate rules (`baselines/run.sh`; writes `data/baselines-report.md`, `data/candidates-report.md` and the numbers of two paper sections) |
| `tasks-confirm2/`, `confirm2.sh`, `confirm2_report.py`, `export_confirm2.py`, `PREREG-candidates.md`, `PREREG-confirm2-*.md`, `CONFIRM2-DEVIATIONS.md` | the confirmation round of the candidate rules: 15 new tasks, predictions and analysis fixed before the runs, report `data/confirm2-report.md` |
| `corpus/` | the recorded loops as a data set with schema, privacy scan and card (`corpus/build.sh` writes `corpus/dist/`, not in git), and the specification of the replay format |
| `integrations/inspect/` | the task set as an Inspect AI task, tested on a mock model |
| `scripts/reproduce-all.sh`, `scripts/build-paper.sh` | every check and the paper in one command, no model calls |
| `tasks/` | pilot tasks (tuning) |
| `tasks-confirm/` | confirmation tasks with pre-registered predictions |
| `tasks-outside/` | round 2: tasks built from Exercism exercises (`build.py`), plan and predictions |
| `vendor/ralph-loop-strict*` | `ralph-loop` 1.0.1 with a strict promise match (test arm) and the patch |
| `vendor/ralph-loop-fixed*` | the same plus a state file path anchored at the project directory (test arm of round 2) |
| `run.py`, `batch.sh` | one run / many runs: sandbox, headless session with both plugins |
| `run_plain.py` | one plain loop: a fresh session per iteration, `wiggum step` after each |
| `round2.sh`, `round2_report.py` | the runs of round 2 and their report |
| `analyze.py`, `promise_stats.py`, `stuck_causes.py` | reports from the raw runs: replay of the rules on every log prefix, promise statistics, causes of stuck loops |
| `export_runs.py` | the raw runs as a data set without paths and account data: `data/runs/` |
| `overhead_bench.py` | what the plugin costs by itself: hook time per turn, tokens in the context (`data/overhead.json`) |
| `paper_figures.py` | the two data figures of the paper from `data/runs/` |
| `paper_numbers.py` | every number of the paper from `data/runs/`, checked against the text of the paper |
| `data/` | `runs/` (the 351 loops of rounds 1 to 3, the 30 runs of the confirmation round, the 210 runs of the remedy experiment) and the reports; the raw runs (`results*/`) stay local |
| `paper/` | paper draft |

## Running the study

Needs `claude`, `git`, `jq`, `perl`, `python3`, the `ralph-loop` plugin from
the official marketplace, and for `analyze.py` and part of the tests the
`archeflow` binary (`ARCHEFLOW_BIN`).

```bash
tests/run-tests.sh
./run.py contradiction --model haiku --ralph strict              # one shadow run
./run.py contradiction --mode enforce --ralph strict              # the plugin ends the loop
TASKS=tasks-confirm ./batch.sh haiku 3 4 --ralph strict           # 8 tasks x 3
./analyze.py --tasks-dir tasks-confirm
```

Everything the paper states, without a model and without the raw runs:

```bash
scripts/reproduce-all.sh       # all checks, the corpus, the paper, the arXiv source; stops at the first failure
scripts/build-paper.sh         # the paper alone: every section against the data, then pdflatex
./paper_numbers.py --tests     # the main text alone: writes data/paper-numbers.md, fails if the paper states another number
```

`reproduce-all.sh` needs `uv`, `cargo` and `pdflatex` besides the tools
above, and the network once for pinned Python packages. With `HIBBERT_BIN`
set it also runs `hibbert` again on the recorded break records, and with
`FRINK_DIR` set it runs frink's comparison with the study.

Every run is a real model session and uses quota. Sandboxes go to
`~/.cache/wiggum-break/sandboxes` (`WIGGUM_SANDBOX_ROOT`).

The remedy experiment asks what helps after a break. It ran on 2026-12-06
with the cause taken from the task (`RESULTS.md`, "Remedy experiment"). Every
run without `--agent-cmd` is a model loop and uses quota:

```bash
./remedy_all.sh 2                                   # the series as run: 5 agents, 5 tasks x 4 arms x 2
./remedy_report.py --export data/runs/remedy.jsonl   # from results-remedy/; stops if a private string is left
./remedy_report.py --results data/runs/remedy.jsonl --out data/remedy-report.md --tex paper/sec-remedy.tex
```

The diagnosis was judged without a model, on the break records of those
runs and of the study (needs `hibbert`, a separate tool, built in a sibling
checkout):

```bash
export HIBBERT_BIN=$PWD/../hibbert/target/release/hibbert
./diagnose_report.py --run all --out data/diagnose-report.md --tex paper/sec-remedy.tex
```

The arm `diagnosed`, in which hibbert names the cause and runs the remedy,
was run on 2026-12-11 with Haiku: 10 loops, 9 solved, in one the answer was
`unknown` (`data/remedy-report.md`). Section 6h of the tests runs the arm
with a scripted agent. On a results folder that holds the series above,
this runs only the 10 missing loops per agent:

```bash
REMEDY_OPERATOR=hibbert ./remedy.sh claude haiku 2   # 5 tasks x 2, the arm diagnosed
```

The confirmation round of the candidate rules (`./confirm2.sh`) ran on
2026-12-11; its report is written without a model:

```bash
./confirm2_report.py --selftest                           # the analysis on logs with known verdicts
./confirm2_report.py --export data/runs/confirm2.jsonl    # data/confirm2-report.md and the numbers of the paper section
```

## Related tools

Separate repositories; Wiggum needs none of them.

- [hibbert](https://github.com/XORwell/hibbert): reads a break record, names the cause of the stall without a model and runs the remedy an operator has configured for it.
- [frink](https://github.com/XORwell/frink): replays stop rules offline on recorded loops; an independent implementation that reproduces the numbers of the comparison with other detectors.
- [burns](https://github.com/XORwell/burns): accounts for the rounds, tokens and cost of agent loops, exports OpenTelemetry and checks budgets.
