# Pre-registration: the analysis of the confirmation round "confirm2"

Written 2026-12-11 at 13:46 CET by Claude, in an agent session whose only
task was the analysis script of the round. The round was running at that
time and wrote to `results-confirm2/`. Git HEAD:
`b2402d385cfc5c292c4bdb48a3c5d4116cef97f0`, with the work of this and of
other sessions not committed.

The script was written without access to the results. Nothing under
`results-confirm2/` was read, listed, searched or opened in this session,
and the script was not run on that folder. One shell glob (`results*`)
matched the name of the folder while other result folders were looked for;
its content was not listed.

## The files and their SHA-256

```
bab18df9f76ab1b522dfb9bf8361393ffef0372f76cea57238bafa5500c9f326  confirm2_report.py
a037e5e7536eccff59a7692a7af3065919f756e842d25a3a0a52fda9bb1e3b6d  confirm2_selftest.py
9080798ec9c24691ea25178ab2deea5ecb3b4b4653745be981b1a6575cbeb3a0  export_confirm2.py
c2dd100526d18f9a33e957421262aaa0b55d222477002c0470b320c932182aa7  paper/sec-confirm2.tex
```

What they were written against:

```
912e94a99e860ce4138f8e9131818b4e0a76158722517f745d3f4796955dca27  PREREG-candidates.md
72bf2a7f27678bf8549c22f13850ff0636b6a549a27468d6923a47e182b0a037  PREREG-confirm2-design.md
5064d78209c7cda52404c2b04366a7df76accf0bbc04a448a019c6763f1d5dec  cli/target-loop/release/wiggum (wiggum 0.6.0)
ca2f79cdc651cf259262cc8bf88f9888b908a9cebe59313b0206a9816020dc32  baselines/wiggum_baselines/detectors/wiggum.py
66b3a448f670c3f11f1582e119e72bf23d18992dc769a26830b8cb3d06ab1cdc  baselines/wiggum_baselines/counts.py
bb3868dcf5025f69f02cd522bfe4fba59e384e0bd048830fec7a083590566b0d  baselines/wiggum_baselines/measure.py
5e1925db682720803a976aa179ca803c1b17f7b7d514367976c44343234a9aee  export_runs.py
9247f634614d9ee35502cc868151925987ee4a8c85750dc6675df6b892246e65  corpus/redact.py
```

The hashes of `detectors/wiggum.py` and `counts.py` are the ones
`PREREG-candidates.md` names. The task set hash computed from
`tasks-confirm2/` is the one `PREREG-confirm2-design.md` names (`086f2cd3...`).

## What the script was developed on

No log of the round. Two kinds of logs made in a temporary directory:

- logs written by hand in the format `wiggum step` records, for scripted
  loops whose verdicts were worked out from the rules in words before the
  script was run on them (`confirm2_selftest.py` lists the scenarios and the
  expected values);
- the same scripted loops recorded by the real binary (`wiggum step --start`
  and `wiggum step --message` on a small git repository), which is what
  `run_plain.py` calls.

`./confirm2.sh --smoke` was not run. It needs a checkout of exercism/python,
and the design says that no such checkout is to be on the machine during the
round, which was running. No model was called.

Self-test at the time of writing: `./confirm2_report.py --selftest`, 128
checks, 0 failed, with `wiggum 0.6.0`. It covers every prediction as HOLDS
and as FAILS, four of them as NOT TESTABLE by a missing kind of loop and all
six as NOT TESTABLE without a complete repetition, the rules for the data
(1, 2, 4, 7, complete repetitions), the export, and the paper section with
the numbers of two scenarios.

## What is fixed here

- The rules for the data and the complete repetitions, the replay of F, T, R
  and A with the options `PREREG-candidates.md` names (and of the variant with
  the baseline counted as a state and of the fixed caps 3, 5 and 8, which are
  reported), the tables by task and by loop with exact 95% intervals, the
  paired comparison, and the verdict of each prediction, all as
  `confirm2_report.py` computes them.
- The choices that the two pre-registration documents leave open. They are
  the list `CHOICES` in `confirm2_report.py` (21 entries) and are printed at
  the top of the report under "Choices not fixed by the pre-registration".
  Each takes the conservative reading.
- The prose of `paper/sec-confirm2.tex`. Every number and every verdict word
  in it is a macro that the script writes; no sentence says how the round
  came out.

A change to `confirm2_report.py` after a result has been seen changes its
hash and has to be recorded in `CONFIRM2-DEVIATIONS.md` with the reason. The
design of the round asks for the same for anything else that does not go as
planned.

## Commands after the round has ended

    ./confirm2_report.py --selftest        # still passes; touches no result
    ./export_confirm2.py                   # results-confirm2/ -> data/runs/confirm2.jsonl
    ./confirm2_report.py                   # data/confirm2-report.md, paper/confirm2-numbers.tex,
                                           # paper/confirm2-table.tex; checks paper/sec-confirm2.tex
    ./confirm2_report.py --export data/runs/confirm2.jsonl --out /tmp/confirm2-from-export.md --paper /tmp
                                           # the same from the export, to compare

`--tex FILE` names another section to check. `--size` is `minimal` unless
another size was chosen before the first loop. If a loop broke rule 1 of the
rules for the data, `--preflight-at TIME` (repeatable, UTC as in the logs)
bounds what it makes invalid; without it every loop is invalid.
