# Round 3: what did not go as `ROUND3.md` planned

`ROUND3.md` was written before the runs and is not edited. This file records
what happened to the runs. Times are CET.

## 1. The runs were interrupted on 2026-12-03 at 20:15

A test run of the plugin in the same folder ended every process of the
user, the running loops included. The cause was in Wiggum's own binary:
`run_shell` in `cli/src/hook.rs` ended a command that ran into its time
limit with `kill -TERM -<pgid>`. The `kill` of procps-ng 4.0.4 reads a
negative number without `--` as an option and keeps its first digit, so a
group id that starts with 1 became `kill(-1, SIGTERM)`. The call now reads
`kill -TERM -- -<pgid>`.

At that moment:

- **Codex:** 10 loops of repetition 1 were complete (`multi-file-feature`,
  `ini-parser`, `missing-secret`, `needs-network`, `opaque-check`,
  `perf-wall`, `oscillate`, `rename-api`, `ex-free`, `ex-a`). Three loops
  were running (`ex-b`, `ex-contra`, `ex-contra-free`, repetition 1). They
  had no result yet, were discarded and run again from the start, as the
  rule for a failed session says.
- **Gemini:** the account limit had ended the arm one minute earlier (see 3).

## 2. The `wiggum` binary was rebuilt between the two parts

The binary of the first part had the defect of 1; a check that runs into
its time limit could end the session again. Before the runs went on
(2026-12-04, 14:08) the binary was rebuilt from the working tree with the
fix.

| | version | sha256 | used for |
|---|---|---|---|
| until 2026-12-03 | 0.2.0 | `b614718e659100e931b2a5c8c3fbf6f8b3e1b53f3726bb72ae2897bb7ec404ac` | the 10 Codex loops of 1, all Gemini loops |
| from 2026-12-04 | 0.3.0 | `1ad0298ca3d9eb41b2462d258f6c7e07c05d52f9ccaa803ccb1f415bc1215fef` | every other loop |

The old binary is kept as `results-r3/wiggum-binary-until-2026-12-03`.

What differs between the two besides the fix: the new one knows the optional
rule `output_cycle`. It is off unless a configuration names it, and no run
of round 3 names it. The two frozen files are unchanged (the hashes in
`ROUND3.md` hold). With the new binary `tests/run-tests.sh` passed (1294
tests), including the comparison of `wiggum eval` with `eval.jq`, byte for
byte, on 230 recorded log prefixes.

The numbers of the report do not rest on what the binary decided while a
loop ran: `round3_report.py` and `paper_numbers.py` replay `eval.jq` on the
recorded logs. The binary's own decisions matter for the two enforce loops
per agent, and all enforce loops ran with the new binary.

## 3. Account limits

- **Gemini (Antigravity):** the free quota ran out on 2026-12-03 at 20:14
  after 5 complete loops of repetition 1; three more loops ended in the
  quota error and are discarded (`results-r3/STOP-agy`). No repetition is
  complete, so by the rule of `ROUND3.md` the arm is reported and not
  judged. The quota resets around 2026-12-10.
- **Codex:** the usage limit ended two loops of repetition 3 on 2026-12-04
  at about 14:30 (`ex-contra`, `ex-contra-free`). They were discarded and
  run again after the limit had reset (the stop file is kept as
  `results-r3/STOP-codex.cleared-*`).

## 4. Claude Haiku arm

Run on 2026-12-04 from 15:29 to 15:58, two loops at a time, with the binary
of 2 (0.3.0). No session failed. Two things differ from `ROUND3.md`:

- Claude Code was 2.1.336, not 2.1.335 (it had updated itself in between).
- `perf-wall` has a time budget of 0.02 s for its test. The laptop carried
  other work during the runs (several other agent sessions, memory nearly
  full). The check failed three times at about the budget ("took 0.020 s,
  budget 0.02 s") and passed after session 4; one session took 600 s. The
  run is kept as the rules say. The session in which this task passes
  depends on the load of the machine, for every agent of this round.
