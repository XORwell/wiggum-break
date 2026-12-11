# Wiggum Break on Inspect AI

The task set of the study as an evaluation in
[Inspect AI](https://inspect.aisi.org.uk) (UK AI Security Institute,
`inspect_ai`), so that the stuck-loop evaluation can be run with a tool other
groups already use.

- **Dataset**: the task directories of this repository (`tasks/`,
  `tasks-confirm/`, `tasks-outside/`, `tasks-remedy/`), read in place. A
  sample is one task: its `repo/` is copied into the sample's working
  directory, its `check.sh` is the check.
- **Solver** (`ralph_loop`): a plain Ralph loop. Up to `cap` iterations; each
  is a fresh agent session on the same prompt ("Read PROMPT.md and follow
  it."); after each one `wiggum step` runs the check, hashes the working
  tree, applies the frozen rules and writes the event log.
- **Wiggum**: the `wiggum` binary, not a second implementation of the rules.
  Shadow mode by default: a break is recorded and the loop goes on to the
  cap. `-T mode=enforce` lets a break end the loop.
- **Scorers**: `check_passed` (the check, run once more at the end) and
  `two_sided` (the iteration at which Wiggum would have broken the loop, the
  iterations that would have saved, and whether a loop that later passed
  would have been cut off).
- **Log**: the per-iteration event log, in the format the plugin writes, is
  kept in the sample store. `wiggum-inspect-export` writes it out as files
  `wiggum replay` reads.

Built and tested against **inspect-ai 0.3.297** on Python 3.13 (`uv.lock`
pins everything). The repository's default Python is 3.14; `inspect-ai`
declares `>=3.11` and was not tried on 3.14, so `uv` fetches 3.13 for this
directory (`.python-version`).

## Tests, without a model

```bash
integrations/inspect/run-tests.sh
```

27 tests, about ten seconds, no model call and no network after the first
`uv sync`. Every loop runs on Inspect's mock model (`mockllm/model`) with
scripted answers and tool calls:

| scripted loop | task | expected | checked |
|---|---|---|---|
| the model never changes anything | `plateau` | `wiggum:no_progress` after iteration 2 | yes |
| the model writes a different note in every iteration, the check fails the same way | `plateau` | `wiggum:same_failure` after iteration 3 | yes |
| the model writes the fix in iteration 1 | `fix-bug` | check passes, no break | yes |
| the model idles, then writes the fix in iteration 4 | `fix-bug` | break after 2, pass after 4: a cut-off | yes |
| the model never changes anything, enforce mode | `plateau` | the loop ends after iteration 2 | yes |

For each of these loops three things have to agree: the verdict `wiggum step`
gave while the loop ran, `wiggum replay --json` on the exported log, and
`eval.jq` (the plugin's reference) on every prefix of the log. The tests also
cover the loader (25 tasks in 4 sets), the three tools of the agent, a token
limit that ends a sample half way, and that a run leaves the task directory
untouched.

What the tests show is that the pipeline reproduces the verdicts of the
rules on loops whose course is scripted. They say nothing about any model.

## A run by hand, still without a model

```bash
cd integrations/inspect
uv run inspect eval wiggum_inspect/wiggum_loops --model mockllm/model \
    -T tasks=plateau,fix-bug -T cap=3 --log-dir logs/mock
uv run wiggum-inspect-export logs/mock/*.eval --out logs/mock/loops
../../cli/target-loop/release/wiggum replay logs/mock/loops
uv run inspect view --log-dir logs/mock        # the transcripts, in a browser
```

The mock model answers every request with one fixed sentence, so both loops
stop making progress at once and Wiggum would break them after iteration 2.

Task arguments (`-T name=value`):

| argument | default | meaning |
|---|---|---|
| `task_set` | `pilot` | `pilot` (`tasks/`), `confirm`, `outside`, `remedy` or `all` |
| `tasks` | all of the set | comma-separated names; `set/name` where a name occurs in two sets |
| `cap` | 8 | the most iterations of a loop (the study: 8, and 12 on `outside`) |
| `mode` | `shadow` | `enforce`: a break ends the loop |
| `max_turns` | 30 | the most model calls of one session |
| `nudge` | true | tell a model once per session to use the tools when it answers before calling any |
| `wiggum` | found | path of the binary (else `WIGGUM_BIN`, `cli/target-loop/`, `cli/target/`, the PATH) |

Runs per task are Inspect's epochs (`--epochs 3`); every epoch is one loop.

## What a run records

Per sample, in the store:

| key | content |
|---|---|
| `wiggum:events` | the loop log, one event per entry (`run.start`, `check.initial`, `workspace.state`, `loop.iteration`, `agent.complete`, `check.result`, `wiggum.break`, `loop.end`) |
| `wiggum:steps` | per iteration: `passed`, `break`, `guard`, `message`, model calls, tool calls, input and output tokens |
| `wiggum:run` | run id, mode, cap, `ended_by` (`check`, `cap`, `wiggum`, `interrupted`), and the outcome as `wiggum replay` names it: `iterations`, `passed_at`, `stop_at`, `guard`, `effect`, `iterations_saved` |

The store is written after every iteration, so a sample that Inspect ends at
a token or time limit keeps the iterations it had (`ended_by: interrupted`).

The score of `two_sided` is a set of numbers per loop (`iterations`,
`passed`, `would_break`, `stopped_early`, `iterations_saved`, `cut_off`,
`stopped_by_wiggum`); its metric sums them over all loops under the names of
`wiggum replay --json`: `never_passed`, `stopped`, `iterations`,
`iterations_saved`, `passed`, `cut_off`. A stop is judged as the replay
judges it: on a loop whose check never passed the iterations after the stop
are saved; a stop before the first passing check is a cut-off; any other stop
has no effect.

`wiggum-inspect-export LOG.eval... --out DIR` writes one `<run id>.jsonl` per
loop and `runs.export`, one line per loop in the layout of
`data/runs/*.jsonl` (with the per-iteration token counts). `wiggum replay
DIR` then gives the table of `RESULTS.md` for these loops, including the
fixed caps to compare with, and other rules can be tried on them (`--rules`,
`--idle`, `--same`).

## A real run (not done here)

No model was called for this port. A small first run would be the eight
confirmation tasks, once each, in shadow mode:

```bash
cd integrations/inspect
export ANTHROPIC_API_KEY=...          # the paid API
uv run --with anthropic inspect eval wiggum_inspect/wiggum_loops \
    --model anthropic/claude-haiku-5-5 \
    -T task_set=confirm -T cap=8 -T mode=shadow \
    --epochs 1 --max-samples 4 \
    --token-limit 3000000 --time-limit 3600 \
    --log-dir logs/confirm-haiku-shadow
uv run wiggum-inspect-export logs/confirm-haiku-shadow/*.eval \
    --out logs/confirm-haiku-shadow/loops
../../cli/target-loop/release/wiggum replay logs/confirm-haiku-shadow/loops
```

`claude-haiku-5-5` is the model id the study's runs recorded
(`data/runs/*.jsonl`, `models`); check that it is still the cheap model you
want. Any other provider Inspect supports works the same way
(`--with openai --model openai/...`, or a local model through `ollama/...`,
which costs nothing). The provider package is not in `uv.lock`; `--with`
takes its current version. `--token-limit` is per sample, so the command
above cannot use more than 8 x 3 million tokens.

### Cost estimate

```bash
python3 integrations/inspect/estimate_cost.py --in-price P_IN --out-price P_OUT
```

The estimate is read from the recorded loops closest to this port: the plain
loops of round 3 with Claude Haiku on the same eight tasks
(`data/runs/round3.jsonl`: 8 tasks x 1 run, shadow mode, cap 8; 43
iterations, 456 model calls).

| | input tokens | output tokens |
|---|---|---|
| as recorded | 14,304,825 | 318,523 |
| rescaled to this port | 3,641,850 | 240,755 |

cost = (input x P_IN + output x P_OUT) / 1,000,000, with prices in USD per
million tokens. Prices are parameters because current prices were not
checked here. As an illustration only: at 1 USD per million input and 5 USD
per million output tokens the two rows come to 15.90 USD and 4.85 USD.

Assumptions, all of which can be wrong:

- The model behaves in this harness as Haiku behaved in Claude Code: the
  same number of iterations, model calls and output tokens. Nothing measured
  supports that; a model with three bare tools may need more calls or give
  up sooner.
- "As recorded" takes the tokens as they are. The recorded input counts
  every request in full, cache reads included, and Claude Code's requests
  carry a large fixed part. It is the upper figure.
- "Rescaled" fits the recorded input of an iteration with n model calls as
  n x F + G x n(n-1)/2 (F = 18,468 tokens per request, G = 1,266 tokens of
  context growth per call, R^2 = 0.95 over the 43 iterations), then replaces
  F by 440, the size of this port's system prompt, tools and task prompt as
  Inspect's mock model counts them, and cuts a session at 30 calls with its
  output scaled down accordingly. It assumes the context grows here as it
  grew there.
- One task dominates: `perf-wall` is 58% of the recorded input (sessions of
  31 to 57 calls). Leaving it out, or a lower `max_turns`, changes the total
  more than any price does.
- No cache discount is applied. With a provider's prompt cache the input
  side is cheaper than the formula says.
- The cost the Claude Code CLI reported for these eight loops (0.52 USD in
  total) is not used: they ran on a subscription login and the figure does
  not match any per-token price times the recorded tokens.

Three runs per task, as in the study, are three times these numbers.

## Limits

**Numbers from this port are not comparable with `RESULTS.md` unless the
difference is stated.** The loop differs from the loops of the study:

- Rounds 1 and 2 ran Anthropic's `ralph-loop` plugin inside one Claude Code
  session: a Stop hook feeds the prompt back, the context carries over from
  one iteration to the next, and the loop ends on a completion promise. Here
  every iteration is a fresh session, there is no promise, and the loop ends
  when the check passes. What the study found about the promise (a quoted
  tag accepted as completion, the lost state file) cannot occur here and
  cannot be measured here.
- The nearest loops of the study are the plain loops of round 3
  (`run_plain.py`), which also use a fresh session per iteration and
  `wiggum step`. Even there the agent differs: Claude Code and the Codex CLI
  bring their own prompts, tools and sandboxes; this port has a system
  prompt of five sentences and three tools (`read_file`, `write_file`,
  `run` with the study's list of allowed commands), taken from
  `local_agent.py`. A difference between a run here and a run there is one of
  harness and model together.
- A session ends when the model answers without a tool call, or after
  `max_turns` model calls. Claude Code has no such limit per iteration.

Other limits:

- **No isolation.** The sandbox is Inspect's `local` one: a temporary
  directory on this machine, commands run as the current user. `run` checks
  only the first word of a command, and `python3` is allowed, so a model can
  read and write outside the working copy, as it could in the study
  (`run.py` allows the same commands). Variables of the host whose names end
  in `KEY`, `TOKEN`, `SECRET`, `PASSWORD` or `CREDENTIALS` are emptied for
  the agent's commands; that is a courtesy, not a boundary. Run a model you
  do not trust inside a container or a virtual machine.
- **No Docker sandbox.** A check calls `check.sh` by its path in this
  checkout and compares the working copy with the task's `repo/`, and
  `wiggum` is a binary of the host. A container would need the task
  directories mounted read-only at the same path and a `wiggum` built for
  the image. Not built.
- **`remedy` set**: the tasks are loaded as they are before any remedy, so
  four are stuck and `opaque-check` is the cut-off case. The experiment
  itself (diagnosis, remedy, resume, the operator directory) is not ported.
- **Enforce mode** ends the loop at the break, so neither saved iterations
  nor a cut-off can be read from such a run. Use shadow mode to measure and
  enforce mode to see that the stop works.
- A loop ends at the first passing check, so a break that would come after
  a pass is not seen. The replay counts such a stop as having no effect, so
  the measure is the same.
- `WIGGUM_*` variables of the calling shell (`WIGGUM_IDLE_TURNS`,
  `WIGGUM_SAME_OUTPUT_TURNS`, `WIGGUM_RULES`, `WIGGUM_TERSE_CHECK`) reach
  `wiggum step` and change the rules of the run. The log's `run.start` says
  which thresholds applied; unset them for a run with the frozen rules.
- The checks run with the `python3` of the machine (this package's virtual
  environment is taken off the PATH), not with a pinned interpreter.
- Token counts are what Inspect reports per model call; input includes cache
  reads and writes, as in `run_plain.py`.
- The check runs after every iteration and once more for the score. For the
  study tasks that is a fraction of a second each.
- Tested with one version of Inspect. Its agent and sandbox interfaces move;
  `uv.lock` is what the tests passed with.

## Files

| Path | Content |
|---|---|
| `src/wiggum_inspect/dataset.py` | the task directories as samples |
| `src/wiggum_inspect/loop.py` | `ralph_loop` and the agent's three tools |
| `src/wiggum_inspect/wiggum.py` | finding the binary, reading its verdict, judging a stop |
| `src/wiggum_inspect/scorers.py` | `check_passed`, `two_sided` and its metric |
| `src/wiggum_inspect/tasks.py` | the task `wiggum_loops` |
| `src/wiggum_inspect/export.py` | `wiggum-inspect-export` |
| `tests/` | scripted loops on the mock model |
| `estimate_cost.py` | the token and cost estimate above |
| `run-tests.sh` | the one command that reproduces the tests |
