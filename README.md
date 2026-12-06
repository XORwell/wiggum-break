# wiggum-break

Ends a Ralph loop (Anthropic's `ralph-loop` plugin for Claude Code) that no
longer makes progress. It runs next to the unmodified plugin, calls no model
and adds no tokens to a request.

- The plugin and its manual: [`plugin/wiggum-break/`](plugin/wiggum-break/README.md)
- The `wiggum` binary (optional, and for loops that are not `ralph-loop`): `cli/`
- Any other agent loop: `wiggum step`, see [The binary and other loops](#the-binary-and-other-loops)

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
- optional, experimental rules for loops that go back and forth or keep
  asking for a human (see the plugin README, "Configuration").

What it does not do is in the plugin README under "Limits".

## Layout

| Path | Content |
|---|---|
| `plugin/wiggum-break/` | the plugin: hooks, commands, `scripts/wiggum.sh`, `scripts/eval.jq` |
| `cli/` | `wiggum`, a Rust binary: `eval`, `status` and the hooks (`hook prompt\|stop`), checked against the bash versions by the tests |
| `.claude-plugin/marketplace.json` | local marketplace for installing the plugin |
| `guards/wiggum.yaml` | the frozen rules as an ArcheFlow guard file |
| `tests/run-tests.sh` | own checks and the agreement of the bash and Rust versions, no model calls |

## The binary and other loops

The Rust binary (optional; when it is on the PATH, the plugin's hooks hand
their work to it, see the plugin README):

```bash
cd cli && cargo build --release                       # target/release/wiggum
wiggum eval .claude/wiggum/<loop>.jsonl                # verdict, as eval.jq prints it
wiggum eval --rules '{"asks_human":{"turns":2}}' LOG   # with optional patterns
wiggum replay                                          # the frozen rules on this project's loop logs
wiggum replay --rules '{"output_cycle":{"turns":2}}' LOGS.jsonl   # one loop per line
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

Wiggum's two rules are fixed. A stop rule of your own, evaluated by your
loop, can still end it: `wiggum step --break RULE --reason TEXT` records
that stop as Wiggum records its own (event, break record, `on_break`,
closed log), so the loop is resumed the same way.

After a break the loop can go on once something was done about its cause:
`wiggum step --start --resume` opens the next loop log, which names the
broken one (`run.start`: `resumed_from`, `resume`). A loop is resumed at most
`resume_max` times (`WIGGUM_RESUME_MAX`, default 1); after that the answer is
a break with the guard `wiggum:resume_limit` and exit status 3. What is done
about the cause is not Wiggum's part. The plugin's hooks for `ralph-loop`
do not resume.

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

