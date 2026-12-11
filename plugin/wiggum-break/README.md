# wiggum-break

A companion for the `ralph-loop` plugin. It ends a Ralph loop that has stopped
making progress, instead of letting it run to `--max-iterations`.

After every Ralph iteration it runs your check command (for example your test
suite) and looks at two things: did the agent change the working tree, and
did the check say something new. It breaks the loop when

- **no progress**: the working tree and the check output stayed the same for
  2 turns in a row, or
- **same failure**: the check failed with the same output 3 times in a row,
  even if files keep changing.

It also warns when a completion promise and the check disagree, for example
when the model only quotes the tag ("I'm not outputting
`<promise>DONE</promise>`"), which `ralph-loop` 1.0.1 accepts as the promise.

## What it has shown so far

In real Claude Code sessions (Claude Haiku 5.5, 15 small tasks):

- it exposed a bug in `ralph-loop`: a promise tag the model only quotes
  while refusing ends the loop as "Detected `<promise>DONE</promise>`"; on
  the unmodified plugin 10 of 21 runs that never passed their check ended
  this way. Reported upstream with a one-line fix
  ([claude-plugins-official#5605](https://github.com/anthropics/claude-plugins-official/pull/5605#issuecomment-7274293432));
- on 8 new tasks with predictions written down in advance, it stopped all 11
  stuck loops by iteration 3 and saved 66% of their iterations, cutting off
  3 of 13 loops that would have passed (a fixed cap of 3 cuts off 7);
- it stopped loops in which the agent kept asking for a human decision,
  which nobody answers inside a Ralph loop.

In a second round (Haiku, Sonnet and Opus 5.5, tasks built from Exercism
exercises, 146 loops):

- the rules stopped 17 of 19 stuck loops and cut off 3 of 33 passing ones,
  all on a check whose output does not show progress; fixed caps of 2 to 4
  cut off 18 to 21;
- stuck tasks cost 15% to 37% less and took 23% to 46% less time with a
  break, at caps of 8 and 12;
- after a handover the last message named the cause of the stall in 9 of 9
  runs, after a plain stop in 3 of 6;
- not caught: a loop that flips between two states and commits each time
  (seen with Sonnet), with or without the `cycle` pattern.

## Use

```
/wiggum-break:check python3 -m pytest -q
/ralph-loop Fix the failing tests --completion-promise DONE --max-iterations 20
```

The check should exit 0 exactly when the task is done and should run in
seconds; it runs once before the loop and once after every iteration. Without
a check Wiggum records the loop but never breaks it.

| Command | |
|---|---|
| `/wiggum-break:check CMD` | set the check (saved in `.claude/wiggum.json`) |
| `/wiggum-break:mode enforce\|shadow\|off` | enforce (default) ends stuck loops, shadow only records |
| `/wiggum-break:status` | iterations, check results, warnings and the break of the last loop |
| `/wiggum-break:on-break CMD` | a command to run when Wiggum breaks a loop (empty: none) |
| `/wiggum-break:on-break-action stop\|handoff` | what a break does: end the turn (default) or hand over |
| `/wiggum-break:stop-on-pass on\|off` | end the loop when the check passes (default off) |
| `/wiggum-break:protect PATHSPEC` | files the agent must not change, for example `tests/` (empty: none) |

Only you can call these commands (`disable-model-invocation`): an agent in a
loop cannot switch the guard off or change its check, and the commands add
nothing to the context. The plugin calls no model and uses no tokens; only
the optional handover asks the agent for one more turn.

That rests on two things: the hooks print nothing into the session, and a
command with this mark is not described to the model. It was measured when
the plugin had five commands: a one-word session had the same number of
input tokens with and without the plugin, and 209 more with a copy whose
commands the model could call. The commands added since carry the same
mark; the measurement was not repeated for them.

`claude plugin details wiggum-break@wiggum-break` shows another number,
about 224 "always-on" tokens: it lists 20 to 30 for the description of each
command, as if the model could call it. To see what a request carries on
your machine, compare the input tokens (`usage` in the output, cached ones
included) of two one-word sessions:

```bash
claude -p 'Reply with OK.' --output-format json --setting-sources project
claude -p 'Reply with OK.' --output-format json --setting-sources project \
  --plugin-dir /path/to/wiggum-break/plugin/wiggum-break
```

Every loop is recorded in `.claude/wiggum/<loop id>.jsonl`, one event per
line (iteration, workspace hash, check result, break). The format is that of
the event store of ArcheFlow, a separate tool that Wiggum does not need.

`archeflow guards check` can therefore replay a log as it is.

## When a loop breaks

Every break writes a record next to the loop log,
`.claude/wiggum/<loop id>.break.json`, with what is needed to take over
without reading the log: the rule that fired and its message, the signals,
the last check (command, exit code, last 2000 characters of output), the last
600 characters of the agent's message, the changed files and the diff
(`<loop id>.break.diff`, without `.claude/`).

With `on_break` set, Wiggum runs that command once per break, in the project
directory, with the record on stdin and these variables:

| Variable | |
|---|---|
| `WIGGUM_BREAK_RECORD` | path of the record |
| `WIGGUM_BREAK_GUARD` | `wiggum:no_progress` or `wiggum:same_failure` |
| `WIGGUM_BREAK_MESSAGE` | the message of the break |
| `WIGGUM_BREAK_ITERATION` | the iteration after which the loop broke |
| `WIGGUM_BREAK_MODE` | `enforce` (the loop ends) or `shadow` (it goes on) |
| `WIGGUM_BREAK_ACTION` | `stop`, `handoff` or `record` (shadow mode) |
| `WIGGUM_LOG` | path of the loop log |

A plain command can be set with `/wiggum-break:on-break ./scripts/stuck.sh`.
The slash command passes its argument through the shell, so a command with
quotes or `$` belongs in `.claude/wiggum.json`, where it is kept as written
and expanded only when it runs. For example a desktop notification, or the
record posted to a webhook:

```json
{"on_break": "notify-send 'Ralph loop stuck' \"$WIGGUM_BREAK_MESSAGE\""}
{"on_break": "curl -fsS -X POST -H 'Content-Type: application/json' --data-binary @- https://example.invalid/hook"}
```

The command runs in both modes, so in shadow mode you can see what it would
do; check `WIGGUM_BREAK_MODE` if it should act only on a real break. It
cannot stop or undo the break. Its exit code, duration and the last 2000
characters of its output go into the record (`on_break`), into the log
(`wiggum.callback`) and into `/wiggum-break:status`; its output never reaches
Claude. It is cut off after `on_break_timeout` seconds (default 60); start
anything that should outlive the hook in the background with its output
redirected (`cmd >/dev/null 2>&1 &`).

## Handing over instead of stopping

By default a break ends the loop and the turn. With
`on_break_action: handoff` it ends the loop and gives Claude one more turn
with a handover instruction: the break message, the path of the break record,
and what to do with it. The default instruction asks for a short handover for
a person (the task, what was tried, why the check still fails, what is
missing). `handoff_instruction` replaces it, for example:

```json
{"on_break_action": "handoff",
 "handoff_instruction": "Give the break record to a reviewer subagent, report its advice, then stop."}
```

### Naming the cause with ArcheFlow

The break record says that the loop stopped. ArcheFlow (`archeflow`, a
separate tool) reads it and says why, who has to act and what helps:

```json
{"on_break": "archeflow break diagnose -",
 "on_break_action": "handoff",
 "handoff_instruction": "Read `on_break.output_tail` in the break record: it names the likely cause and who has to act. Check it against what you saw, write a short handover for that person, then stop."}
```

`on_break` runs before the handover turn, so the diagnosis is in the record
when Claude reads it:

```
CAUSE missing_secret: A secret, key or token the task needs is not available where the loop runs. [toolset/fix_tools]
  variable_in_check (check): RuntimeError: PAYMENT_WEBHOOK_SECRET is not set
  variable_in_message (message): PAYMENT_WEBHOOK_SECRET is not set in this environment, so both tests error.
who acts: a person
The loop stopped: [...] Make the secret available where the loop runs, or run the check where it is set. Do not start the loop again before that; another turn will end the same way.
```

The command exits with 0 when it recognized a cause and with 1 when not (the
record then says `NO KNOWN CAUSE`). `archeflow break diagnose <loop id>`
reads a record again later, `--format json` gives it to a program, and
`archeflow mcp` offers the same as the tool `break_diagnose`. The causes are
hand-set patterns over the end of the check output and of the last message
(`archeflow break causes`); a project adds its own in
`.archeflow/break-causes/`. A diagnosis is a pointer for a person, not a
measurement.

### Naming the cause with another tool

The break record says that the loop stopped and what it looked like. It does
not say why: the plugin compares hashes and does not read the check output
or the message for a cause. A tool that does is wired in through `on_break`.
`hibbert` (a separate tool, not part of this plugin) reads the record from
stdin and names a cause from a fixed list, or `unknown`, without a model:

```json
{"on_break": "hibbert diagnose -",
 "on_break_action": "handoff",
 "handoff_instruction": "Read `on_break.output_tail` in the break record: it names the likely cause. Check it against what you saw, write a short handover for the person who has to act, then stop."}
```

`on_break` runs before the handover turn, so the answer is in the record
when Claude reads it:

```
CAUSE missing_secret (from the check): A secret, key or password the task needs is not available where the loop runs.
  missing_secret [check] secret_var_unset: RuntimeError: PAYMENT_WEBHOOK_SECRET is not set
what helps: Make the secret available to the loop and to the check, or run the check where it is set. Another turn without it ends the same way.
```

`on_break.exit` is 0 when a cause was named and 1 for `unknown`. The default
handover instruction does not mention `on_break`, so set the instruction as
above when the answer should reach the handover. The hooks do not act on the
answer and do not resume a loop; a loop of your own with `wiggum step` can
(`hibbert remedy`, then `wiggum step --start --resume`).

The instruction can name anything Claude can do in that turn: a subagent, an
MCP tool, a ticket. The handover turn is not part of the loop; when it ends,
the session stops as usual. At most `handoff_max` handovers (default 1) are
given per session; a later break in the same session stops, and says so. If
`ralph-loop`'s own hook still sends the loop prompt in the same turn (both
hooks run at once), the instruction tells Claude to ignore it. Shadow mode
never hands over.

## Ending the loop when the check passes

`ralph-loop` ends on the completion promise, not on the check. A loop whose
check passes goes on until the agent writes the promise in the right form or
the iteration limit is reached. With `stop_on_pass` the check is the
completion condition: when it passes after an iteration, Wiggum ends the
loop as done ("Wiggum: the check passes after iteration 4, the loop is
done"; event `wiggum.pass`, the log closes with `check_passed`). In mode
`shadow` the pass is recorded and the loop goes on.

In the recorded loops this was rare: of 86 loops whose check passed, 4 went
on, for 11 iterations in all, 7 of them in one loop
(`data/extensions.md` in the repository).

## Files the agent must not change

A loop can make its check pass by editing the tests. `protect` names files
the agent has to leave alone, as git pathspecs relative to the project:

```json
{"check": "python3 -m pytest -q", "protect": ["tests/", "check.sh"]}
```

The files are hashed before the first iteration and after each one. A
changed, added or removed file breaks the loop with
`wiggum:protected_changed`, also when the check passes and also when the
agent committed the change. Putting the files back ends the finding. If the
loop had already ended by its promise in that turn, the change is recorded
and named in a message. It needs a git work tree; ignored files are not
covered.

No agent in the study edited a test (0 of 263 loops with recorded check
output; the tasks forbid it in their prompt), so the study shows that the
rule works and does not show how often it is needed.

## A loop that leaves processes or files behind

A loop can get on with its task and still fill the machine: every iteration
starts a dev server, a watcher or a test runner in the background and never
stops it, or writes logs and build output that nothing removes. The tree and
the check output keep moving, so the default rules do not fire. `resources`
sets how much a loop may leave behind:

```json
{"check": "python3 -m pytest -q", "resources": {"processes": 5, "disk_mb": 500}}
```

Two numbers are taken before the first iteration and after each one: the
processes whose working directory is in the project, and the size of the
project directory on disk (`.git` and ignored files included, `.claude/`
left out). More than `processes` above the first count breaks the loop with
`wiggum:process_growth`, more than `disk_mb` megabytes above the first size
with `wiggum:disk_growth`, also when the check passes. The break names the
new processes:

```
7 processes work in the project, 6 more than before the loop (limit 5): npm run dev; node server.js; ...
```

Either key can be left out. Nothing is killed or removed; that stays with
you, or with `on_break`.

- It needs the `wiggum` binary (0.6 or later); the bash hooks name the
  setting on stderr and do not apply it.
- Processes are read from `/proc`, so they are counted on Linux only. A
  process that changed its working directory out of the project, or that
  belongs to another user, is not seen.
- The numbers are taken between iterations. A fork bomb inside one
  iteration (an agent that starts sessions in the background, a loop that
  starts loops) is not stopped by this; that needs a limit from outside,
  such as `ulimit -u`, a container or a cgroup.
- The size is measured by walking the directory once per iteration. Past
  5 seconds the walk is given up and the disk limit does not fire for that
  iteration. `wiggum doctor` says how long it takes and whether both
  numbers can be taken.

## A check that prints one word

`wiggum:same_failure` reads the same failing output three times in a row as
"nothing moves". A check that prints only `FAILED` prints the same while the
task advances, and the rule cuts the loop off. The better fix is a check
that says how far the task is (the last lines of the test runner). Where
that is not possible:

```
/wiggum-break:terse-check skip
```

With `"terse_check": "skip"`, `same_failure` does not count a failing output
of one line without a number. `wiggum:no_progress` stays: when the working
tree does not change either, the loop is still stopped.

On the recorded loops of the study this removes 8 of 11 cut-offs and loses
no stop (`data/maturity.md`; the loops are the data the option was designed
on).

## Checking the setup before a loop

```
/wiggum-break:doctor
```

or `wiggum doctor` in the project. It needs the `wiggum` binary (0.6 or
later). The hooks never fail a session, so they ignore what they cannot
read; the doctor says what they would ignore and whether the check can be
judged at all:

- `.claude/wiggum.json` is not JSON, has keys the hooks do not know (with
  the nearest known name) or values they would replace without a word;
- there is no check, or it does not finish within `check_timeout`;
- the check, run twice on the unchanged project, prints nothing when it
  fails, prints something else each time (time stamps, random order,
  temporary paths) or changes the working tree. In each of these cases a
  default rule has nothing to compare and never fires;
- the check prints one line without a number (see above);
- a `protect` entry names no file, or the project is no git work tree;
- `resources` cannot be read, or one of its two numbers cannot be taken
  on this system.

Lines start with `ok`, `info`, `warn` or `fail`; the exit status is 1 when
something fails (`--strict`: also on a warning), so it can run in CI.
`--no-run` reads the settings without running the check, `--json` prints the
findings for a script.

## Configuration

`.claude/wiggum.json`, or environment variables that override it:

| Key | Environment | Default |
|---|---|---|
| `check` | `WIGGUM_CHECK` | none |
| `mode` | `WIGGUM_MODE` | `enforce` |
| `idle_turns` | `WIGGUM_IDLE_TURNS` | 2 |
| `same_output_turns` | `WIGGUM_SAME_OUTPUT_TURNS` | 3 |
| `check_timeout` (seconds) | `WIGGUM_CHECK_TIMEOUT` | 300 |
| `on_break` | `WIGGUM_ON_BREAK` | none |
| `on_break_timeout` (seconds) | `WIGGUM_ON_BREAK_TIMEOUT` | 60 |
| `on_break_action` (`stop`, `handoff`) | `WIGGUM_ON_BREAK_ACTION` | `stop` |
| `handoff_max` (per session) | `WIGGUM_HANDOFF_MAX` | 1 |
| `handoff_instruction` | `WIGGUM_HANDOFF_INSTRUCTION` | a handover for a person |
| `rules` (optional patterns) | `WIGGUM_RULES` (JSON) | none |
| `stop_on_pass` (`true`, `false`) | `WIGGUM_STOP_ON_PASS` | `false` |
| `protect` (list of git pathspecs) | `WIGGUM_PROTECT` (JSON) | none |
| `terse_check` (`count`, `skip`) | `WIGGUM_TERSE_CHECK` | `count` |
| `resources` (`processes`, `disk_mb`; binary only) | `WIGGUM_RESOURCES` (JSON) | none |

`rules` switches on patterns beyond the two default rules, each with a
threshold, for example `{"cycle": {"turns": 2}, "no_count_gain": {"turns": 3}}`:

| Pattern | breaks when the check still fails and |
|---|---|
| `cycle` | the working tree and check output went back to an earlier state `turns` times in a row (A, B, A, B) |
| `no_count_gain` | the number of passing tests (unittest, pytest, jest) has not risen for `turns` checks |
| `asks_human` | the agent ended `turns` turns in a row with a question or a request for a decision |
| `same_message` | the agent gave the same answer (numbers and hashes ignored) `turns` times in a row |
| `output_cycle` (binary only) | the check output went back to an earlier one, with another in between, `turns` times in a row; the working tree is not looked at |
| `first_repeat` (binary only) | the working tree and the check output are those of an earlier iteration of the loop, `turns` iterations in a row (`{"turns": 1}`: stop at the first repeat); the state before the first iteration does not count |

They are experimental and off by default.

They are tuned on the pilot runs only and not tested on new tasks yet, with
one exception: `output_cycle` was designed on rounds 1 and 2 and tested on
round 3 with predictions written down before (`PREREG-output-cycle.md`,
`data/extensions.md`). `first_repeat` was shaped on rounds 1 to 3 and then
tested on 15 new tasks (`PREREG-candidates.md`, `data/confirm2-report.md`):
alone it cut off no passing loop, but it was not earlier than the frozen
rules as predicted, and it did not stop the stuck loops in which a file
changes in every turn.

`output_cycle` and `first_repeat` need the `wiggum` binary; the bash hooks
leave them out and say so. `wiggum replay` shows what a set of rules would have done on
your own loop logs before you switch it on. A
malformed `rules` value is ignored as a whole, so the default rules keep
working; the loop log records the rules in use (`run.start`).

Durations in the check output ("Ran 4 tests in 0.003s") are ignored when
outputs are compared. `.claude/` is ignored when the working tree is hashed.

## Limits

- A loop that alternates between two states (A, B, A, B) is not caught by
  the default rules. The optional `cycle` pattern catches it only when the
  agent does not commit in between: the tree hash contains `HEAD`. The
  alternating loops seen so far changed the tree
  every turn. `output_cycle` compares the check output alone and stops them after
  iteration 4; it is optional and needs the binary.
- A loop that starts processes without end inside one iteration is not
  Wiggum's to stop: its hooks run between iterations. `resources` sees what
  is left behind after each one.
- `protect` and the check are settings in `.claude/wiggum.json`, a file the
  agent can write. The plugin does not defend against an agent that edits
  its configuration or its log.
- A check whose output says nothing about how far the task is ("FAILED") makes
  real progress look like the same failure; give the check an output that
  changes when the task advances (for example the test summary), or set
  `terse_check` to `skip`. `wiggum doctor` warns of such a check.
- A check that prints nothing when it fails, prints something else on every
  run or writes into the working tree keeps the default rules from ever
  firing. The hooks do not notice; `wiggum doctor` does.
- Requires `bash`, `git`, `jq` and `perl`, on Linux or macOS. On macOS
  `jq` may have to be installed (`brew install jq`); the bash that comes
  with macOS (3.2) is enough, and where `sha256sum`, `timeout` or a GNU
  `date` and `sed` are missing the hooks use `shasum` and `perl` and give
  the same hashes. The tests run on Linux, also with these replacements
  forced (`WIGGUM_NO_GNU=1`) and under bash 3.2, and on a Mac runner of
  GitHub (`macos-latest`) through the workflow
  `.github/workflows/macos.yml`, which is started by hand or by a pull
  request. If the `wiggum` binary (0.6 or
  later, from the repository's `cli/`) is on the PATH or named in
  `WIGGUM_BIN`, it runs the hooks and the status instead; it passes the same
  tests, and the loop log names it (`evaluator` in `run.start`).
  `WIGGUM_BIN=` (empty) keeps everything in bash.
