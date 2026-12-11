# Baselines: published loop detectors on the recorded loops

Other agent frameworks ship detectors for an agent that repeats itself. This
directory replays them, next to Wiggum's two frozen rules, on the loops the
study recorded, with the study's two-sided measure: stuck loops stopped early
and iterations saved on one side, loops cut off before their check passed on
the other. No model is called at any point.

```sh
baselines/run.sh
```

regenerates everything: `data/baselines-report.md` (all tables),
`paper/baselines-numbers.tex` and `paper/baselines-table.tex` (the numbers and
the table of `paper/sec-baselines.tex`), `baselines/results/` (one row per
loop and detector, and the summary as JSON). It needs `uv`, the `wiggum`
binary in `cli/target-loop/release/`, and network access the first time, for
the pinned Python packages only.

## What is compared

| detector | how it runs here | source |
|---|---|---|
| OpenHands SDK `StuckDetector` | **the published code**, `openhands-sdk==1.68.0` | `OpenHands/software-agent-sdk`, tag `v1.68.0`, commit `ba2d18e0116df7274451156571d9e0f638a13594`, `openhands-sdk/openhands/sdk/conversation/stuck_detector.py`, MIT |
| Pydantic AI Harness `DetectLoops` | **the published code**, `pydantic-ai-harness==0.80.0` | `pydantic/pydantic-ai`, tag `v2.80.0`, commit `6a0ed55dd99a67d90fdf36a7ccf0f464e251974b`, `src/pydantic_ai_harness/pydantic_ai_harness/detect_loops/`, MIT |
| DeLoop looping action | **a port**, written from the definition | arXiv 2610.19376, Section 3.1 and the appendix paragraph "Loop detector"; no code was found |
| Wiggum Break, frozen rules | a port, checked against `wiggum replay` | `guards/wiggum.yaml`, `plugin/wiggum-break/scripts/eval.jq` |
| fixed caps of 3, 5, 8 | as `wiggum replay` judges them | |

`upstream/PINS.json` records repository, tag, commit, licence and the SHA-256
of each upstream file. `upstream/` also keeps reference copies of those files
and the two licence files, fetched by `upstream/fetch.sh` from the release
commits. The harness imports the installed packages, not the copies;
`tests/test_upstream_pins.py` asserts that the installed files are byte for
byte the reference copies, so what runs is what is pinned and can be read
here.

### Upstream details, as verified in the source

Thresholds are read from the installed code at run time and printed in the
report. What the source says, including where it differs from the notes in
`DESIGN-SPACE.md` §0 (which were taken from the documentation):

**OpenHands `StuckDetector`** (defaults 4 / 3 / 3 / 6, `stuck_detection=True`
by default):

- *action and observation*: the last 4 actions are equal and the last 4
  observations are equal. Action equality includes the `thought` text of the
  response, not only the tool call.
- *action and error*: `is_stuck()` fires when the same failing call was
  repeated **more than** 3 times; at exactly 3 the conversation injects one
  nudge instead. The error event is the one for calls the agent could not run
  (unknown tool, arguments that fail validation), not a command that exits
  non-zero.
- *monologue*: 3 messages of the agent in a row with no user message between
  them. **Their content is not compared.**
- *alternating*: the last 6 actions and the last 6 observations alternate
  between two. That is three A-B cycles, not six.
- *context window errors*: the scenario is in the list but its function
  returns `False` in the pinned source (a `TODO` with an issue link).
- Only the last 20 events **after the last user message** are read.
- The thresholds are configurable (`stuck_detection_thresholds`), not
  hardcoded, at this version.

**Pydantic `DetectLoops`** (defaults: `repeated_call` 5 within a window of
10, `repeated_result` 3, `alternating_calls` 3 cycles, `repeated_text` 3, and
within one response `repeated_parallel_call` 5 and a repeating-passage
detector that needs about 2,000 characters of repetition):

- `repeated_result` is the same call returning the same result the last 3
  times *it was made* within the window; other calls may lie between.
- `repeated_text` compares the text of consecutive responses without tool
  calls, ignoring case and whitespace.
- Every run gets a fresh instance (`for_run`): "a run that continues an
  earlier conversation starts with nothing counted".
- The default action is `nudge`: a note for the model, the run goes on. Its
  README says: "A nudge doesn't stop a model that ignores it. Combine it with
  `UsageLimits` for a hard stop." Only `action='error'` ends the run. In the
  tables "fires" is the first point at which the detector says anything.
- A reported loop is not counted again; it has to build up anew.

**DeLoop**: step *t* is a looping action when its canonicalised call
(whitespace, argument order) appeared earlier in the episode and the
observation is byte-identical; a repeated call with a new observation is not
one. The paper uses this to label runs and to mine training pairs. Turning it
into a stop rule (stop at the first looping action) is ours, and so is the
optional `repeats` parameter.

**IBM, "Unsupervised Cycle Detection in Agentic Applications"** (arXiv
2511.10650) was not replayed. Its structural test (CDCS) counts contiguous
sequences of span names of length above 2 and flags a trajectory when a
frequency exceeds mean plus *k* standard deviations, with *k* tuned between
0.2 and 1.5 on their data; a second stage confirms with embedding similarity.
It labels a finished trajectory and is not a stop rule. At the granularity
of our export the span sequence of a Ralph loop is the same in every
iteration by construction (prompt, session, check), and in the Codex sessions
nearly every span is the same shell tool, so the test would read the length
of a loop and nothing else. The second stage needs an embedding model. No
code or data set was found with the paper.

Not verified: where `DetectLoops` is switched on by default (an upstream
commit of 2 December 2026 says it is, in one of the project's agents; this
was not examined); the numbers the DeLoop and IBM papers report about their
own data, beyond reading them.

## The constraint, and which comparison is sound

`data/runs/*.jsonl` holds one record per **iteration**: tree hash, check
result and output hash, the last 600 characters of the agent's message, token
and tool-call counts. The session transcripts with the tool calls of rounds 1
to 3 are not in the export. The upstream detectors read tool calls and their
results. So there are three kinds of statement, and they are not equally
strong.

**(a) Iteration granularity: an adaptation.** A detector is shown one step
per iteration. This is not the detectors' native use and the report never
calls it that. Two mappings (`wiggum_baselines/trace.py`):

- `ext`: the step is a tool call. **Action** = the hash of the working tree
  after the iteration. **Observation** = pass or fail plus the hash of the
  check output with durations removed. The baseline before the first
  iteration is not a step (no agent acted). This hands the detector the
  evidence Wiggum reads. The rows compare **rule shapes and thresholds on the
  same evidence**: "same action and observation 4 times" becomes "tree and
  check output the same in 4 iterations in a row".
- `txt`: the step is a response without a tool call, the end of the agent's
  last message. This is the only transcript evidence the export keeps.
  `txt+prompt` puts the prompt, which a Ralph loop sends again for every
  iteration, before each step as a user message, which is how an in-process
  detector would see the loop; `txt` leaves it out, as if one history ran
  through the whole loop. Comparing tails of 600 characters instead of whole
  messages can only make texts look equal more often, so it errs towards the
  detector firing.

What the mapping does to the thresholds: a step is a whole session of the
agent (median 3 tool calls in the sample), so a threshold of 4 costs four
sessions. The detectors were set for steps that
cost one tool call. A threshold that is cautious there is slow here.

Counterfactual numbers use **shadow loops only** (DESIGN-SPACE §7, point 1):
the rules recorded and did not act, every loop ran on, and what a stop would
have meant is in the log. The evaluation sample is every shadow loop of
rounds 1 to 3 with recorded checks except the pilot, which is the design data
of Wiggum's rules and is reported apart. Classes are those of
`paper_numbers.py`: *stuck* = the check never passed and the loop ran to its
cap; *passing* = the check passed in some iteration; the rest is in neither
count. Enforced loops are in a section of their own and only answer whether a
detector had fired by the recorded break.

**(a') A bound on native use, from counts.** Both upstream detectors keep
their history per run of the agent (OpenHands: events after the last user
message; Pydantic: a fresh instance per run). In a Ralph loop every iteration
is a new prompt or a new process, so inside its own harness either detector
starts from nothing in each iteration and can fire only on the tool calls of
one iteration. The export has the number of tool calls per iteration, which
gives a necessary condition: no call pattern can fire in an iteration with
fewer calls than the pattern needs. This is sound as a bound and is not a
measurement, because whether the calls repeat is not in the export.

**(b) Tool-call granularity: real streams, small and enforced.**
`results-remedy/` (not in git) holds the raw sessions of the remedy
experiment. Only the **Codex** sessions carry the tool calls (`codex exec
--json`: every command with its output and exit code). The Claude sessions
were stored as one result object and the local-model sessions as a summary,
so they cannot be used. On the Codex sessions the detectors run on real
actions and observations: a command line and its output with the exit code,
a file change, the agent's messages. Two readings:

- *native*: the history starts with the session, as it does when each
  iteration is a new process. This is the detectors' native use, on short
  sessions.
- *carried*: one history over the sessions of the first loop, as a supervisor
  outside the sessions could keep it. This is again an adaptation.

These loops ran with a real break after iteration 2 or 3, on five tasks that
are stuck by construction. Nothing after the break exists, so no iterations
saved and no cut-offs are computed: only whether a detector fired in a
session, and whether it had fired by Wiggum's break. Observations are
compared exactly, as upstream does; a run time in a test output makes two
outputs differ.

**Summary.** Sound as a counterfactual: the shadow loops, for rules that read
what the export records. That is Wiggum's rules, and the published rule
shapes fed the same evidence (`ext`). Sound as native behaviour: only (b)
native, on 174 short sessions, and the bound (a'). Not available on this
machine: native behaviour of the published detectors on the loops of rounds
1 to 3, which would need the session transcripts.

## How the upstream code is driven

- **OpenHands** (`detectors/openhands.py`): the SDK's own event classes
  (`ActionEvent`, `ObservationEvent`, `MessageEvent`) are appended to a state
  object that offers `active_branch(limit)`, the one method the detector
  calls. The upstream tests use the same kind of stand-in (`_SpyState`).
  `is_stuck()` gives the verdict after every step of the agent; the scenario
  is read from the warning upstream logs. Actions get an empty thought, which
  makes two actions equal whenever their content is and so errs towards
  firing.
- **Pydantic** (`detectors/pydantic_harness.py`): the capability's hooks are
  called in the order the agent graph calls them, with pydantic-ai's own
  message classes, and with a handler as `action` that records the loop.
  `tests/test_pydantic_adapter.py` replays 125 call sequences through a real
  `pydantic_ai.Agent` with a scripted `FunctionModel` and
  `DetectLoops(action='error')` and asserts the same step and pattern.
- **Wiggum** (`detectors/wiggum.py`): a third writing of the two rules, so
  that the harness can be checked against the tool. `validate.py` runs
  `wiggum replay --json` on the four export files and compares every loop
  (stop, rule, first pass, iterations, effect) and the sums on the evaluation
  sample; `run.sh` fails on any difference. The report also reproduces the
  paper's 28 of 30 and 6 of 46.

## Candidate rules (design data)

`run.sh` also replays three candidate changes to Wiggum's own rules on the
evaluation sample and writes `data/candidates-report.md`,
`paper/candidates-numbers.tex` and `paper/candidates-table.tex` (the numbers
and the table of `paper/sec-candidates.tex`) and
`results/candidates.json`:

- `terse_check: skip`, an option of the tool since 0.5.0;
- the optional pattern `first_repeat` of the binary, which is the DeLoop
  port above made a rule of the tool: stop at the first iteration whose
  state (tree hash, failing check output) is the state of an earlier
  iteration, the baseline not counted;
- a measurement of how many recorded checks state a count of failing tests
  (`wiggum_baselines/counts.py`), and what a rule on that count would do. No
  rule was built on it.

All three were built or shaped on these loops, so the report labels every
number as design data. `candidates.py` holds the configurations; each is
compared with `wiggum replay` under the matching options on every loop of
the export, and `first_repeat` with the DeLoop port, and `run.sh` fails on a
difference. The predictions for loops not seen are in
`../PREREG-candidates.md`.

## Adding a detector

A detector is a class with `id`, `label`, `origin` (`upstream`, `port` or
`own`) and

```python
def first_fire(self, trace: Trace) -> Fire | None
```

(`detectors/base.py`). It is fed `trace.steps` in order (`call`, `text`,
`prompt`; see `trace.py`) and returns the first step after which it would
act. Add it to `configs.py` with the mapping it is fed through. A port needs
tests that pin it to the published definition; upstream code needs a pin in
`upstream/PINS.json`.

## Limits

- The iteration-level rows are an adaptation. The mappings were chosen after
  the data had been seen and no prediction was written down, so this is an
  exploratory comparison, unlike the pre-registered rounds of the study.
- `ext` gives the published rules a tree hash and a normalised check output.
  Inside their own harness they have neither.
- The native behaviour of the published detectors was measured only on short
  Codex sessions of loops that are stuck by construction. Nothing here says
  how they do on the long single sessions they were built for.
- Loops cluster on tasks (61 stuck loops on 6 tasks; all of Wiggum's cut-offs
  on one). The exact intervals treat loops as independent and are too narrow.
  No interval is given for iterations.
- The study's tasks are small and partly written by the author of the rules;
  the stuck ones were built to be stuck. All limits of the paper's threats
  section apply.
- DeLoop is a port and its use as a stop rule is ours. IBM's test was not
  replayed.
- Wiggum's rules were frozen on the pilot before the evaluation rounds. The
  thresholds of the published detectors are their defaults; none was tuned on
  these loops.

## Layout

```
run.sh                      one command for everything
texcheck.sh                 compiles the paper section in a small document
pyproject.toml, uv.lock     the pinned environment
upstream/                   PINS.json, fetch.sh, reference copies, licences
wiggum_baselines/
  trace.py                  steps and the mappings (ext, txt, Codex sessions)
  data.py                   the export and the Codex runs
  detectors/                base (interface), openhands, pydantic_harness,
                            deloop, wiggum (rules, terse_check, first_repeat,
                            caps)
  configs.py                the rows: detector x mapping
  measure.py                the two-sided measure, Clopper-Pearson
  analysis.py               every number of the report
  validate.py               the harness against `wiggum replay`
  report.py                 Markdown, LaTeX macros and table, section check
  candidates.py             the candidate rules on the sample (design data)
  counts.py                 does a check output state a count of failing tests
  candidates_report.py      Markdown, LaTeX macros and table for the candidates
tests/                      68 tests
results/                    summary.json, per-loop.jsonl, candidates.json,
                            candidates-per-loop.jsonl (generated)
```

## Licences

The harness is under the repository's licence. `upstream/openhands-sdk/` and
`upstream/pydantic-ai-harness/` are unmodified copies of files from the two
upstream projects, both MIT; their `LICENSE` files are kept beside them.
