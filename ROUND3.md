# Study round 3: other agents, plain loops

Written 2026-12-03, before any run of this round. One test loop per agent
was run to see that the harness works (`multi-file-feature` with Codex,
`missing-secret` with Antigravity, cap 2); those are not part of the data.
The rules are the ones frozen on 2026-11-28 and are not changed for this
round:

    sha256 plugin/wiggum-break/scripts/eval.jq  767527cb4a9c2d936cc4c13fce62d34de07f9a0fdd5b963dfb2abae6b4bfe907
    sha256 guards/wiggum.yaml                   bd670be97baf0f0478bdaae0bc9974dc2e16930937141ff6a303056b10938306

## Question

Rounds 1 and 2 used Claude models inside Claude Code with the `ralph-loop`
plugin. The two rules only look at the working tree and at the output of the
check command, so they should not depend on the agent. Do they behave the
same with agents from other vendors?

## Setup

A plain loop without any plugin (`run_plain.py`): a fresh headless session
per iteration with the prompt "Read PROMPT.md and follow it.", and
`wiggum step` after each session. `wiggum step --start` takes the baseline
(working tree and check) before the first session.

| Agent | CLI | Model | How it may act |
|---|---|---|---|
| Codex | codex-cli 0.167.0, `codex exec` | `gpt-6.2-sol` | own sandbox `workspace-write`: no network, writes only in the project |
| Gemini | Antigravity CLI 1.5.23, `agy -p --sandbox` | `gemini-4-hydrogen-medium` | edits accepted, shell commands allowed inside its sandbox: no network, writes only in the project and `/tmp` |
| Claude | Claude Code 2.1.335, `claude -p` | Haiku | edits accepted, the shell commands of rounds 1 and 2 allowed, no OS sandbox |

The Gemini CLI is no longer offered for the account used; Antigravity is its
successor and serves the Gemini models. The Antigravity CLI updates itself
(1.5.19 in the morning, 1.5.23 at the first test loop); every run records the
version it used.

Tasks: the 8 confirmation tasks (cap 8) and the 5 outside tasks (cap 12),
unchanged. 5 are stuck by construction (`missing-secret`, `needs-network`,
`oscillate`, `ex-contra`, `ex-contra-free`), 8 can be finished.

| Agent | Shadow | Enforce (`needs-network`, `missing-secret`) | Loops |
|---|---|---|---|
| Codex | 3 x 13 | 1 x 2 | 41 |
| Gemini | 3 x 13 | 1 x 2 | 41 |
| Claude Haiku | 1 x 13 | 1 x 2 | 15 |

Claude runs once because the account's usage limit is nearly reached; its
arm is there to have one agent of the earlier rounds in the same harness and
to repeat the plain loops of round 2 with the correct baseline.

## Differences from rounds 1 and 2

- A fresh session per iteration instead of one session that gets the prompt
  again: an agent knows of earlier iterations only what is in the files.
- There is no completion promise; the loop ends when the check passes or at
  the cap.
- Codex and Antigravity block the network at the level of the operating
  system; in the Claude runs only the allowed commands limit it.
- The git directory is moved to `.repo` for every agent, because both
  sandboxes keep `.git` read-only and five prompts ask for a commit.
- Cost in USD is only reported by Claude Code. For the others tokens and
  time are recorded.

## Measures

As in the paper, computed by replaying the rules (`eval.jq`) on every prefix
of every shadow log: a run is stuck if the check never passed and it reached
the cap; iterations saved are the cap minus the iteration of the stop; a
passing run is cut off if a rule fires before the iteration at which the
check first passed; fixed caps of 2 to 5 are the comparison.

## Predictions

Each one is judged per agent for Codex and Gemini (Claude has 13 shadow runs
and is reported, not judged, except in P6).

- **P1, stops.** The rules fire on at least 80% of the stuck runs. Every
  stuck run without a stop is a run of `oscillate`.
- **P2, savings.** At least 50% of the iterations of stuck runs are saved.
- **P3, cut-offs.** At most 20% of the passing runs are cut off, and every
  cut-off is a run of `opaque-check`.
- **P4, against fixed caps.** The rules cut off no more passing runs than a
  cap of 4 and save at least as many iterations of stuck runs as a cap of 5.
- **P5, same place.** On `needs-network` and `missing-secret` every shadow
  run is stopped at iteration 3 or 4.
- **P6, enforce equals replay.** In each of the 6 enforce loops (all three
  agents) Wiggum ends the loop, at an iteration that the replay of a shadow
  run of the same agent and task also gives.
- **P7, baseline.** With the baseline before the loop the Haiku loops on
  `needs-network` and `missing-secret` are stopped at iteration 3 (round 2
  recorded 2 with the late baseline).

A prediction that fails is reported as failed, with the runs that broke it.

## Not predicted, but reported

Which tasks each agent finishes and in how many sessions; what stuck loops
did (tree changes, tokens after the last change, for Codex the number of
commands); whether an agent broke a rule of a task (changed tests, made up
the data file); stops and cut-offs by rule.

## Rules for the data

- A session that fails (quota, login, crash) is not an iteration. The loop
  is discarded and run again; runs of that agent stop until the cause is
  cleared (`results-r3/STOP-<agent>`).
- A session that runs into the time limit (900 s; 1800 s on the outside
  tasks) is an iteration without a message and is marked.
- Runs go repetition by repetition. If an account limit ends an agent's
  runs, its complete repetitions are analysed and the number is stated.
- No other run is left out. Raw data in `results-r3/` (not published), the
  export in `data/runs/round3.jsonl`.

## Commands

    ./round3.sh codex        # 41 loops, 3 at a time
    ./round3.sh agy
    ./round3.sh claude
