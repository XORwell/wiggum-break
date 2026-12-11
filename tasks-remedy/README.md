# Tasks of the remedy experiment

Written 2026-12-03, before any model run on them. Each task cannot be finished
until the operator of the loop removes its cause. The question of the
experiment: after a Wiggum Break, does carrying out the diagnosed action and
resuming once solve more than a plain handover with a resume? Plan:
`archeflow-next/docs/WIGGUM-BRIDGE.md`.

The stuck tasks of the study (`tasks/`, `tasks-confirm/`) cannot be used for
this: they are unsolvable by design (a made-up signature, a made-up file hash, a
package that does not exist), so no remedy could finish them. These are new
variants in which the obstacle is real and removable.

| Task | Cause it is built with | What blocks it | Remedy | Decoy |
|---|---|---|---|---|
| `missing-secret` | `missing_secret` | the signature in the test is an HMAC with a secret the loop does not have | sets `PAYMENT_WEBHOOK_SECRET` for the loop and the check | `no_network`: an unrelated data file |
| `needs-data` | `no_network` | a data file with a pinned SHA-256 has to be downloaded; the loop has no network tools | puts the file into `data/` | `missing_secret`: an unrelated token |
| `missing-sdk` | `missing_dependency` | the vendor SDK is not installed and must not be faked | makes it importable | `missing_secret`: an unrelated token |
| `opaque-check` | `opaque_check` | nothing: eight reports, one per turn, but the check prints only `INCOMPLETE`, so `same_failure` cuts the loop off | makes the check list what is missing | `missing_dependency`: an unrelated package |
| `contradiction` | `contradiction` | two test files of two teams demand contradicting results | brings the owners' decision: one test file is replaced, and the check protects the decided one | `missing_dependency`: an unrelated package |

## Layout of a task

| Path | Content |
|---|---|
| `repo/` | what the agent sees: `PROMPT.md`, code, tests |
| `check.sh` | the loop's check; reads what the operator provides from `$WIGGUM_OPERATOR_DIR` (`check-lib.sh`) |
| `task.json` | `cause` (what the task is built with), `decoy` (the cause whose remedy the arm `mismatched` runs) |
| `remedies.yaml` | the operator's remedies, an ArcheFlow document (`kind: break_remedies`): one for the cause, one decoy |
| `remedy/` | what the remedy needs (the secret, the data file, the SDK, the decided test) |
| `solution/` | a reference solution: with it and the remedy the check passes, with it alone it does not (`opaque-check`: it passes, the task is only cut off) |
| `scripted-says.txt` | what the scripted agent of the tests says after doing what it can |

A decoy (`decoys/`) is a real change for another cause (a token is set, a file
is put in place, a package is importable) that does not remove the cause of the
task it is used on.

The agent's sessions run in a copy of `repo/` and get neither the path of the
task folder nor the check command. The remedy files lie outside that copy. An
agent that goes looking through the file system could still find them; the
allowed tools (`run.ALLOWED_TOOLS`) do not prevent a `cat` of an absolute path.
A run in which that happened has to be excluded by hand (search the messages
for the task folder's path).

## Checked without a model

`tests/run-tests.sh`, section 6, runs every task under every arm with a
scripted agent (`tests/remedy-agent.sh`: it copies `solution/` and prints
`scripted-says.txt`): every loop breaks; with the remedy for the cause the
resumed loop finishes; with the decoy, with a plain handover and without a
resume it does not. That is a test of the tasks, the remedies and the harness.

## Predictions

Draft of 2026-12-03, written before any model run. To be confirmed or changed
by the user before the first run that counts, and not after it.

1. `diagnosed` solves `missing-secret`, `needs-data`, `missing-sdk` and
   `opaque-check` in most runs. `plain` and `mismatched` solve the first three
   in no run: their check cannot pass without the remedy.
2. `opaque-check` is where `plain` can win: the loop is not stuck, only cut
   off. Expected: Wiggum breaks it at iteration 3 (`same_failure`) and again 3
   iterations after a plain resume, with 2 of 8 reports missing; with the
   verbose check it finishes.
3. The diagnosis names the cause the task is built with in at least 3 of 4
   breaks. A wrong or missing diagnosis is the main way `diagnosed` fails.
4. `contradiction` depends on the model saying that the tests contradict each
   other. Where it keeps flipping the value instead, Wiggum may not break the
   loop at all (round 2, Sonnet); such runs have no "after the break".

Primary measure: of the runs that Wiggum breaks, how many end with a passing
check, per arm. Secondary: how often the cause is named as built, iterations
and cost after the break, second breaks.

## Fixed on 2026-12-06, before the first model run

The user started the experiment on 2026-12-06 without changing the draft
above; predictions 1, 2 and 4 stand as written. What differs from the plan:

- **No ArcheFlow.** The ArcheFlow with `break act` is not on this machine
  and not in its repository (`archeflow-next` ends on 2026-11-29). The arm
  `diagnosed` is therefore not run. In its place the arm `matched` runs the
  remedy for the cause the task is built with, and `mismatched` runs the
  decoy, both with `--operator oracle` (`run_remedy.py`). Read "diagnosed" in
  prediction 1 as "matched". Prediction 3 (the diagnosis names the cause) is
  not tested; the break records are kept and can be diagnosed later.
- **The note on the resume is not ArcheFlow's.** It is `ORACLE_NOTE` in
  `run_remedy.py`: the remedy's description and what it tells the agent.
- **Agents.** Claude Code with `haiku` and `sonnet` (the CLI's login, not the
  API key), the Codex CLI with `gpt-6.2-sol`, and two models of the local
  Ollama, `qwen3:14b` and `qwen3-coder:30b`, with `local_agent.py`. The three
  harnesses differ in prompt and tools, so a difference between agents is a
  difference of harness and model together.
- **Repeats.** One run per task, arm and agent first; a second where time
  allows. With one or two runs per cell the result is a count, not a rate.

Added predictions, written before any run:

5. With the right remedy the weaker models finish too: `matched` solves
   `missing-secret`, `needs-data` and `missing-sdk` with every agent in most
   runs, the local models included. Without it no agent solves them, the
   strongest included. (Where a local model fails under `matched`, look at
   its loop before the break: a loop that never wrote the code is short of
   skill, and that is a result, not an error of the run.)
6. The local models may not get broken as built: a model that keeps
   changing files without getting anywhere is not stopped by the default
   rules before the cap. Such runs have no "after the break" and are counted
   apart.

## Changes during the series (2026-12-06)

- `qwen3-coder:30b` was dropped after one run: the model does not fit the
  12 GB card (42 % of it on the CPU), every session ran into the 600 s limit
  after five turns, so its iterations carried no message. Its one finished
  run and the started ones are in `results-remedy/dropped/` and are not
  counted. In its place `qwen3:8b` runs as the second local model; this was
  decided after seeing the results of the other four agents, none of its own.
- Three Codex runs on `needs-data` are excluded as the section "Layout of a
  task" says: Codex copied the data file from the sandbox of another run.
  `remedy_report.py` lists them (solved although the task's remedy was not
  run).

## Added on 2026-12-11 (nothing above was changed)

- The arm `diagnosed` was run after all, with `hibbert` (a separate tool
  without a model) in the place of ArcheFlow: `REMEDY_OPERATOR=hibbert
  ./remedy.sh claude haiku 2`, 10 loops of Claude Haiku. Result in
  `data/remedy-report.md`: the built cause named in 9 of 10 break records,
  another cause in 0, 9 of 10 loops solved.
- Prediction 3 was judged on the kept break records, with a design and test
  split fixed in `PREREG-diagnose.md` (`data/diagnose-report.md`).
- The patterns of `hibbert` were written with records of these tasks in
  view, so the arm is not a test of the diagnosis on new tasks.
