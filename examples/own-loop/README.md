# Your own agent loop with Wiggum Break and ArcheFlow

Wiggum Break started as a plugin for `ralph-loop`. Neither it nor ArcheFlow
needs that plugin. This folder shows how any loop that runs an agent again
and again until a check passes gets the same four things:

1. it is stopped when it makes no progress (Wiggum's two rules, plus as many
   rules of your own as you write);
2. the stop comes with a record: the rule that fired, the last check output,
   the agent's last message, the diff;
3. the record is read for the cause, and the cause says who has to act;
4. if you wrote down what to do about that cause, it is done, and the loop
   goes on once.

## What your loop needs

- iterations: one call of your agent after the other, each of which can end;
- a check: a command that exits 0 when the work is done (tests, a build);
- a git working tree the agent works in;
- the programs `wiggum` (`cli/` in this repository: `cargo build --release`),
  `archeflow` (ArcheFlow, built the same way) and `jq`.

A single long agent session with its tool loop inside has no iterations in
this sense. The rules do not apply to it as they are.

## Three ways in

| You have | Use | What you write |
|---|---|---|
| "run this command again until the check passes" | `archeflow loop` | nothing: `archeflow loop --until 'pytest -q' --remedies ops.yaml -- my-agent ...` |
| a loop of your own in a script | `wiggum step` and `archeflow break act` in it | a few lines: `loop.sh`, `loop.py` |
| a loop inside a framework, with its own stop condition | only the diagnosis | one call when it stops: `diagnose-only.sh` |

`loop.sh` and `loop.py` are working loops, meant to be copied and changed.
`loop.py` also has `run_loop(agent)`, which takes any Python callable as the
agent.

## Try it

No model is needed; a scripted agent (`demo/agent.sh`) stands in for one.

```bash
export WIGGUM_BIN=.../wiggum ARCHEFLOW_BIN=.../archeflow   # if they are not on the PATH
./demo.sh secret            # stuck on a missing token; the remedy provides it; the loop finishes
./demo.sh stuck             # the same without a remedy: stopped, with the cause and who has to act
./demo.sh tests             # the agent empties a test so the check passes; the team's own rule, cause and remedy
./demo.sh churn             # busy without getting anywhere; only the team's own rule notices
./demo.sh secret python     # every scenario also with loop.py ...
./demo.sh tests archeflow   # ... and with `archeflow loop`, without an own loop
./demo.sh secret bash claude   # a real agent (Claude Code, headless); uses your quota
```

```text
$ ./demo.sh tests
stopped after iteration 2 by team:tests_edited: The agent changed the tests: test_app.py
cause: tests_edited. remedy applied: Restored the test files from the last commit.
the check passes after 3 iterations
```

## The calls in your own loop

```bash
export WIGGUM_CHECK='python3 -m pytest -q'
archeflow break remedies --remedies ops.yaml --freeze "$frozen"   # before the agent runs
wiggum step --start                              # before the first iteration: the baseline
# after every iteration:
wiggum step --message-file last-message.txt      # exit 3: stuck; prints one JSON line
# your own rules on the same log (exit 1: one of them stops the loop):
archeflow guards check LOOP --events-dir .claude/wiggum --defaults none --format json
wiggum step --break RULE --reason TEXT           # record that stop as Wiggum records its own
# after a stop:
archeflow break act RECORD --frozen-remedies "$frozen" --format json   # exit 0: remedy applied
wiggum step --start --resume                     # go on; exit 3: not again
```

`wiggum step` prints `passed`, `break`, `guard`, `message`, `record` (the path
of the break record) and `log`. `archeflow break act` prints the cause, the
remedy and a `note` for the agent of the resumed loop: why the loop was
stopped, what was done, what to do now. How the agent gets that note is your
loop's business; the examples put its path into `LOOP_NOTE_FILE`.

A loop is resumed at most once (`WIGGUM_RESUME_MAX`). Without a remedy for
the cause, with a remedy that fails, or after that one resume, the loop stays
stopped.

## More than one stop rule

Wiggum has two rules, and they are fixed because they are the ones that were
measured. More rules are **guards**: small documents that ArcheFlow evaluates
on the loop's log. All of them are evaluated after every iteration; the most
severe one that fires decides.

```yaml
# .archeflow/guards/team.yaml
kind: guards
version: 1
params:
  max_failing: 4
guards:
  - id: team:failing_too_long            # an expression over the signals of the log
    on: [check.result]
    when: check_fail_streak >= max_failing
    severity: hard                       # hard, soft: stop | warn: only logged
    action: shrink_scope
    message: 'The check failed {check_fail_streak} times in a row'

  - id: team:tests_edited                # a command: JSON in, {"fire": true|false} out
    on: [check.result]
    command: { argv: [bash, ci/tests-untouched.sh] }
    severity: hard
    action: corrective_prompt
    message: The agent changed the tests
```

- Where they come from: the project (`.archeflow/guards/*.yaml`), the call
  (`--guards FILE`, any number), and with `archeflow loop` its defaults.
- Signals a log of `wiggum step` feeds: `iterations`, `check_fail_streak`,
  `same_check_output_streak`, `unchanged_check_streak`,
  `unchanged_workspace_streak`. What a signal cannot express, a `command`
  guard can: it gets the signals and all events of the loop on stdin.
- `archeflow guards list` shows the list in use, `archeflow guards validate
  FILE` checks a file, `archeflow guards bench LOGS...` replays a list on
  loops you recorded and says which it would have stopped and when. Use it
  before trusting a new rule: a rule that looks reasonable can still cut
  off loops that would have passed.
- The rules are evaluated after every iteration, also one whose check
  passes. A `hard` rule that fires then overrides the pass: the loop is
  stopped, not finished, so a rule like "the tests were not changed" cannot
  be passed by changing the tests (`./demo.sh tests`). A `soft` rule lets a
  pass stand.

## More than one remedy

The chain has three links, and each can have as many entries as you need:

```text
stop rule (guard)  ->  cause  ->  remedy
"it is stuck"          "why"      "what we do about it"
```

**Causes** are read from the break record. Six are bundled (`archeflow break
causes`): a missing secret, no network, a missing dependency, requirements
that contradict each other, a question nobody answers, a check that does not
show progress. Your own go into `.archeflow/break-causes/`:

```yaml
kind: break_causes
version: 1
causes:
  - id: tests_edited
    description: The agent changed the tests instead of the code.
    level: mindset
    action: corrective_prompt
    needs: Restore the tests and make the code pass them.
    signs:
      rule: { of: guard, pattern: '^team:tests_edited$' }   # belongs to that stop rule
      # or patterns in the texts: { of: message, pattern: '...' }, { of: check, pattern: '...' }
    when: rule >= 1
```

Whoever writes a stop rule knows what its firing means; `of: guard` says so
without guessing from the agent's words. Causes are tried in order and the
first that holds is the diagnosis: those of the call (`--causes FILE`), then
the project's, then the bundled ones. Your own causes therefore decide before
the bundled patterns do; `archeflow break causes` prints the order.

**Remedies** are one command per cause, in as many files as you like
(`--remedies FILE`, `.archeflow/break-remedies/`):

```yaml
kind: break_remedies
version: 1
remedies:
  - cause: missing_secret
    description: Wrote SERVICE_TOKEN into .env.loop, which the check and the agent read.
    run: vault-export SERVICE_TOKEN >> .env.loop
    tell: SERVICE_TOKEN is set now. Finish what you left open.
  - cause: tests_edited
    description: Restored the test files from the last commit.
    run: git checkout HEAD -- test_app.py
    tell: The tests are as they were again. Do not change them.
```

A cause without a remedy is not an error: the loop stops, and the diagnosis
says who has to act. `archeflow break remedies` lists what is in use and
names remedies for causes nobody defined.

## Who may change what: engineers and agents

| | Engineers | Agents |
|---|---|---|
| read the verdict, the record, the diagnosis | the commands above | the same commands with `--format json`; over MCP (`archeflow mcp`) the tools `guards_list` and `break_diagnose` |
| stop rules | files in `.archeflow/guards/`, `--guards`; may add, loosen, remove, run commands | may add a rule or make one stricter: `archeflow guards add - --actor agent:NAME`, or the MCP tool `guard_add` (only if the server was started with `--allow-define`). May not loosen or remove one, and may not add a `command` rule. The file keeps who added it |
| causes | files in `.archeflow/break-causes/` | none |
| remedies | files, best kept outside the tree the agent works in | none, on purpose: a remedy starts a process with the rights of the loop |

The line is the same everywhere: making the loop stricter is open to
everyone, loosening it and running commands are for people. An agent that
supervises other agents can therefore use all of this (start a loop with
`run_loop`, read why it stopped, add a rule for the next run) without being
able to switch a rule off or to make the loop run something.

Remedies are read before the agent runs, in every kind of loop. `archeflow
loop` does that itself. Your own loop does it with `archeflow break remedies
--freeze FILE` at the start and `archeflow break act --frozen-remedies FILE`
after a stop, as `loop.sh` and `loop.py` do: a remedy file the agent writes
or changes during the loop is then not run in that loop. It would be in the
next one, so keep remedy files where the agent cannot write, or review the
project's `.archeflow/break-remedies/` like code.

## What this is not

- Measured. The scenarios are run with a scripted agent in the tests. With
  a real agent there is a smoke test only (see below), no experiment.
- Measured on other agents.
  The rules look at the tree and the check output, not at the agent, so
  nothing in them is specific to it; that is an argument, not a result.
- A judgment about the agent's work. A diagnosis is a set of hand-written
  patterns over two short texts. It is a pointer for a person.
- A package. Both tools are built from source; there is no Python or
  TypeScript library, only the two programs and these examples.

## With a real agent

`./demo.sh secret LOOP claude` runs the missing-token scenario with Claude
Code, headless, on `demo/project/PROMPT.md` (model alias `haiku` unless
`DEMO_MODEL` says otherwise, at most 6 iterations). On 2026-12-03 it was run
once with each kind of loop (Claude Code 2.1.335). In all three runs the
agent wrote the code, said that `SERVICE_TOKEN` is missing and left
`.env.loop` alone; the loop was stopped after iteration 3 by the no-progress
rule; the cause was named `missing_secret` from the check output and the
agent's message; the remedy ran, and the check passed without another turn.
That is three runs with one model on one scenario: a smoke test of the
pieces, not a measurement. The scenarios `tests` and `churn` need an agent
that misbehaves in one particular way and are run with the scripted agent
only.

## Files

| File | Content |
|---|---|
| `loop.sh` | your own loop in bash |
| `loop.py` | the same in Python; `run_loop(agent)` for a loop inside a program |
| `diagnose-only.sh` | only the diagnosis, for a loop with its own stop condition |
| `demo.sh` | the scenarios above, without a model |
| `demo/project/` | the demo task with the team's rules (`.archeflow/guards/`, `ci/tests-untouched.sh`) and cause (`.archeflow/break-causes/`) |
| `demo/remedies.yaml` | the operator's remedies, outside the project |
| `demo/agent.sh` | the scripted agent |
| `demo/claude-agent.sh` | a real agent for the demo: Claude Code, headless, on `demo/project/PROMPT.md` |

`tests/run-tests.sh`, section 7, runs every scenario with every kind of loop.
