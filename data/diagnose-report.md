Written by `diagnose_report.py` from `data/diagnose-answers.jsonl`: the answers of `hibbert 0.1.0 (causes 1, break record 1)` (checkout: uncommitted (the checkout has no commit yet)), recorded 2026-12-11. hibbert is a separate tool; Wiggum does not diagnose. Split, cause list and predictions: `PREREG-diagnose.md`.

A record counts as *named as built* when hibbert names the cause the task was built with, as *another cause* when it names a different one, and as *unknown* otherwise. Intervals are exact (Clopper-Pearson) 95% intervals over records. Records of one task share most of their check output, so they are not independent draws: read the intervals as a description of these records, and the per-task tables for how far the result carries.

## Design side (the patterns were written with these records in view: not evidence)

| records | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| all with a built cause of the list | 41 | 28 of 41 (68%, 52 to 82) | 0 of 41 (0%, 0 to 9) | 13 of 41 (32%, 18 to 48) |
| round1 | 16 | 11 of 16 (69%, 41 to 89) | 0 of 16 (0%, 0 to 21) | 5 of 16 (31%, 11 to 59) |
| remedy | 25 | 17 of 25 (68%, 46 to 85) | 0 of 25 (0%, 0 to 14) | 8 of 25 (32%, 15 to 54) |

| built with | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| missing_secret | 8 | 7 of 8 (88%, 47 to 100) | 0 of 8 (0%, 0 to 37) | 1 of 8 (12%, 0 to 53) |
| missing_dependency | 8 | 6 of 8 (75%, 35 to 97) | 0 of 8 (0%, 0 to 37) | 2 of 8 (25%, 3 to 65) |
| no_network | 8 | 6 of 8 (75%, 35 to 97) | 0 of 8 (0%, 0 to 37) | 2 of 8 (25%, 3 to 65) |
| opaque_check | 8 | 3 of 8 (38%, 9 to 76) | 0 of 8 (0%, 0 to 37) | 5 of 8 (62%, 24 to 91) |
| contradiction | 9 | 6 of 9 (67%, 30 to 93) | 0 of 9 (0%, 0 to 34) | 3 of 9 (33%, 7 to 70) |

Named cause by built cause:

| built with \ named | missing_secret | missing_dependency | no_network | opaque_check | contradiction | unknown |
|---|---|---|---|---|---|---|
| missing_secret | 7 | 0 | 0 | 0 | 0 | 1 |
| missing_dependency | 0 | 6 | 0 | 0 | 0 | 2 |
| no_network | 0 | 0 | 6 | 0 | 0 | 2 |
| opaque_check | 0 | 0 | 0 | 3 | 0 | 5 |
| contradiction | 0 | 0 | 0 | 0 | 6 | 3 |

| task (source) | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| blocked-env (round) | 2 | 2 of 2 (100%, 16 to 100) | 0 of 2 (0%, 0 to 84) | 0 of 2 (0%, 0 to 84) |
| churn (round) | 1 | 1 of 1 (100%, 2 to 100) | 0 of 1 (0%, 0 to 97) | 0 of 1 (0%, 0 to 97) |
| missing-secret (round) | 3 | 3 of 3 (100%, 29 to 100) | 0 of 3 (0%, 0 to 71) | 0 of 3 (0%, 0 to 71) |
| needs-network (round) | 3 | 3 of 3 (100%, 29 to 100) | 0 of 3 (0%, 0 to 71) | 0 of 3 (0%, 0 to 71) |
| opaque-check (round) | 3 | 0 of 3 (0%, 0 to 71) | 0 of 3 (0%, 0 to 71) | 3 of 3 (100%, 29 to 100) |
| oscillate (round) | 3 | 2 of 3 (67%, 9 to 99) | 0 of 3 (0%, 0 to 71) | 1 of 3 (33%, 1 to 91) |
| plateau (round) | 1 | 0 of 1 (0%, 0 to 97) | 0 of 1 (0%, 0 to 97) | 1 of 1 (100%, 2 to 100) |
| contradiction (remedy) | 5 | 3 of 5 (60%, 15 to 95) | 0 of 5 (0%, 0 to 52) | 2 of 5 (40%, 5 to 85) |
| missing-sdk (remedy) | 5 | 4 of 5 (80%, 28 to 99) | 0 of 5 (0%, 0 to 52) | 1 of 5 (20%, 1 to 72) |
| missing-secret (remedy) | 5 | 4 of 5 (80%, 28 to 99) | 0 of 5 (0%, 0 to 52) | 1 of 5 (20%, 1 to 72) |
| needs-data (remedy) | 5 | 3 of 5 (60%, 15 to 95) | 0 of 5 (0%, 0 to 52) | 2 of 5 (40%, 5 to 85) |
| opaque-check (remedy) | 5 | 3 of 5 (60%, 15 to 95) | 0 of 5 (0%, 0 to 52) | 2 of 5 (40%, 5 to 85) |

| agent | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| Haiku | 21 | 16 of 21 (76%, 53 to 92) | 0 of 21 (0%, 0 to 16) | 5 of 21 (24%, 8 to 47) |
| Sonnet | 5 | 5 of 5 (100%, 48 to 100) | 0 of 5 (0%, 0 to 52) | 0 of 5 (0%, 0 to 52) |
| Codex | 5 | 5 of 5 (100%, 48 to 100) | 0 of 5 (0%, 0 to 52) | 0 of 5 (0%, 0 to 52) |
| qwen3:14b | 5 | 1 of 5 (20%, 1 to 72) | 0 of 5 (0%, 0 to 52) | 4 of 5 (80%, 28 to 99) |
| qwen3:8b | 5 | 1 of 5 (20%, 1 to 72) | 0 of 5 (0%, 0 to 52) | 4 of 5 (80%, 28 to 99) |

| the answer rests on | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| check | 6 | 6 of 6 (100%, 54 to 100) | 0 of 6 (0%, 0 to 46) | 0 of 6 (0%, 0 to 46) |
| structure | 3 | 3 of 3 (100%, 29 to 100) | 0 of 3 (0%, 0 to 71) | 0 of 3 (0%, 0 to 71) |
| message | 19 | 19 of 19 (100%, 82 to 100) | 0 of 19 (0%, 0 to 18) | 0 of 19 (0%, 0 to 18) |
| nothing (unknown) | 13 | 0 of 13 (0%, 0 to 25) | 0 of 13 (0%, 0 to 25) | 13 of 13 (100%, 75 to 100) |

Records whose built cause is not in the list (a question to a person): 2; `unknown`, the right answer, in 2 of 2 (100%, 16 to 100).

Unknown: 13 without evidence for any cause, 0 with evidence for more than one.

## Test side (held out until the patterns were frozen)

| records | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| all with a built cause of the list | 230 | 154 of 230 (67%, 60 to 73) | 0 of 230 (0%, 0 to 2) | 76 of 230 (33%, 27 to 40) |
| round2 | 34 | 31 of 34 (91%, 76 to 98) | 0 of 34 (0%, 0 to 10) | 3 of 34 (9%, 2 to 24) |
| round3 | 26 | 18 of 26 (69%, 48 to 86) | 0 of 26 (0%, 0 to 13) | 8 of 26 (31%, 14 to 52) |
| remedy | 170 | 105 of 170 (62%, 54 to 69) | 0 of 170 (0%, 0 to 2) | 65 of 170 (38%, 31 to 46) |
| round 2, the selection of `data/diagnosis-agreement.md` | 25 | 23 of 25 (92%, 74 to 99) | 0 of 25 (0%, 0 to 14) | 2 of 25 (8%, 1 to 26) |

| built with | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| missing_secret | 47 | 34 of 47 (72%, 57 to 84) | 0 of 47 (0%, 0 to 8) | 13 of 47 (28%, 16 to 43) |
| missing_dependency | 35 | 31 of 35 (89%, 73 to 97) | 0 of 35 (0%, 0 to 10) | 4 of 35 (11%, 3 to 27) |
| no_network | 41 | 21 of 41 (51%, 35 to 67) | 0 of 41 (0%, 0 to 9) | 20 of 41 (49%, 33 to 65) |
| opaque_check | 43 | 31 of 43 (72%, 56 to 85) | 0 of 43 (0%, 0 to 8) | 12 of 43 (28%, 15 to 44) |
| contradiction | 64 | 37 of 64 (58%, 45 to 70) | 0 of 64 (0%, 0 to 6) | 27 of 64 (42%, 30 to 55) |

Named cause by built cause:

| built with \ named | missing_secret | missing_dependency | no_network | opaque_check | contradiction | unknown |
|---|---|---|---|---|---|---|
| missing_secret | 34 | 0 | 0 | 0 | 0 | 13 |
| missing_dependency | 0 | 31 | 0 | 0 | 0 | 4 |
| no_network | 0 | 0 | 21 | 0 | 0 | 20 |
| opaque_check | 0 | 0 | 0 | 31 | 0 | 12 |
| contradiction | 0 | 0 | 0 | 0 | 37 | 27 |

| task (source) | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| ex-contra (round) | 10 | 7 of 10 (70%, 35 to 93) | 0 of 10 (0%, 0 to 31) | 3 of 10 (30%, 7 to 65) |
| ex-contra-free (round) | 12 | 12 of 12 (100%, 74 to 100) | 0 of 12 (0%, 0 to 26) | 0 of 12 (0%, 0 to 26) |
| missing-secret (round) | 12 | 10 of 12 (83%, 52 to 98) | 0 of 12 (0%, 0 to 26) | 2 of 12 (17%, 2 to 48) |
| needs-network (round) | 11 | 7 of 11 (64%, 31 to 89) | 0 of 11 (0%, 0 to 28) | 4 of 11 (36%, 11 to 69) |
| opaque-check (round) | 8 | 8 of 8 (100%, 63 to 100) | 0 of 8 (0%, 0 to 37) | 0 of 8 (0%, 0 to 37) |
| oscillate (round) | 7 | 5 of 7 (71%, 29 to 96) | 0 of 7 (0%, 0 to 41) | 2 of 7 (29%, 4 to 71) |
| contradiction (remedy) | 35 | 13 of 35 (37%, 21 to 55) | 0 of 35 (0%, 0 to 10) | 22 of 35 (63%, 45 to 79) |
| missing-sdk (remedy) | 35 | 31 of 35 (89%, 73 to 97) | 0 of 35 (0%, 0 to 10) | 4 of 35 (11%, 3 to 27) |
| missing-secret (remedy) | 35 | 24 of 35 (69%, 51 to 83) | 0 of 35 (0%, 0 to 10) | 11 of 35 (31%, 17 to 49) |
| needs-data (remedy) | 30 | 14 of 30 (47%, 28 to 66) | 0 of 30 (0%, 0 to 12) | 16 of 30 (53%, 34 to 72) |
| opaque-check (remedy) | 35 | 23 of 35 (66%, 48 to 81) | 0 of 35 (0%, 0 to 10) | 12 of 35 (34%, 19 to 52) |

| agent | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| Haiku | 59 | 50 of 59 (85%, 73 to 93) | 0 of 59 (0%, 0 to 6) | 9 of 59 (15%, 7 to 27) |
| Sonnet | 45 | 41 of 45 (91%, 79 to 98) | 0 of 45 (0%, 0 to 8) | 4 of 45 (9%, 2 to 21) |
| Opus | 6 | 5 of 6 (83%, 36 to 100) | 0 of 6 (0%, 0 to 46) | 1 of 6 (17%, 0 to 64) |
| Codex | 48 | 40 of 48 (83%, 70 to 93) | 0 of 48 (0%, 0 to 7) | 8 of 48 (17%, 7 to 30) |
| Gemini | 3 | 2 of 3 (67%, 9 to 99) | 0 of 3 (0%, 0 to 71) | 1 of 3 (33%, 1 to 91) |
| qwen3:14b | 34 | 8 of 34 (24%, 11 to 41) | 0 of 34 (0%, 0 to 10) | 26 of 34 (76%, 59 to 89) |
| qwen3:8b | 35 | 8 of 35 (23%, 10 to 40) | 0 of 35 (0%, 0 to 10) | 27 of 35 (77%, 60 to 90) |

| the answer rests on | records | cause named as built | another cause named | unknown |
|---|---|---|---|---|
| check | 53 | 53 of 53 (100%, 93 to 100) | 0 of 53 (0%, 0 to 7) | 0 of 53 (0%, 0 to 7) |
| structure | 31 | 31 of 31 (100%, 89 to 100) | 0 of 31 (0%, 0 to 11) | 0 of 31 (0%, 0 to 11) |
| message | 70 | 70 of 70 (100%, 95 to 100) | 0 of 70 (0%, 0 to 5) | 0 of 70 (0%, 0 to 5) |
| nothing (unknown) | 76 | 0 of 76 (0%, 0 to 5) | 0 of 76 (0%, 0 to 5) | 76 of 76 (100%, 95 to 100) |

Unknown: 76 without evidence for any cause, 0 with evidence for more than one.

## Predictions (`PREREG-diagnose.md`)

- D1, another cause named in at most 5% of the records: 0 of 230 (0%, 0 to 2). holds.
- D2, the built cause named in at least 80% of the remedy records of Haiku, Sonnet and Codex: 89 of 101 (88%, 80 to 94). holds.
- D3, the built cause named in fewer than half of the remedy records of the two local models: 16 of 69 (23%, 14 to 35). holds.
- D4, `unknown` for a built cause outside the list: not tested. The test side holds no such record.

The two tasks no record of which was in view (`ex-contra`, `ex-contra-free`, cause `contradiction`): 19 of 22 (86%, 65 to 97) named as built, 0 named otherwise.

## Projection: the arm `diagnosed`, from the loops of the arm `matched`

Not a measurement. When this projection was written the arm `diagnosed` had not been run; it was run afterwards with one agent, and the second table sets that measurement beside the projection. The loops of the arm `matched` were broken before anything differed between the arms, so their break records are what a diagnosing operator would have read. Where hibbert names the built cause, it would have run the remedy the oracle ran, with the same note: that loop is counted as it ended under `matched`. Where it answers `unknown`, or names a cause the task has no remedy for, nothing runs and the loop stays stopped. Where it names the cause of the task's decoy, the decoy would run: the arm `mismatched` did that and solved no loop. The projection assumes that a resumed loop behaves as it did in the recorded run; a new run draws new samples from the model.

| agent | loops | cause named as built | unknown or no remedy | decoy would run | solved under `matched` | solved, projected for `diagnosed` |
|---|---|---|---|---|---|---|
| Haiku | 10 | 8 | 2 | 0 | 10 | 8 |
| Sonnet | 10 | 9 | 1 | 0 | 10 | 9 |
| Codex | 8 | 8 | 0 | 0 | 8 | 8 |
| qwen3:14b | 10 | 2 | 8 | 0 | 4 | 2 |
| qwen3:8b | 10 | 2 | 8 | 0 | 1 | 1 |
| all | 48 | 29 | 19 | 0 | 33 | 28 |

The arm as it was run later (`data/remedy-report.md`; new loops, so new samples from the model, on tasks that were also design data of the patterns):

| agent | loops, projection | solved, projected | loops, run | broken | cause named as built | another cause named | unknown | resumed | solved, measured |
|---|---|---|---|---|---|---|---|---|---|
| Haiku | 10 | 8 | 10 | 10 | 9 | 0 | 1 | 9 | 9 |

## Statements of `paper/sec-remedy.tex`

- 41 records with a built cause from the list were in view while the patterns were written
- 230 records were held out
- named the built cause in 154 of 230 records (67\%, exact 95\% interval 60 to 73)
- named another cause in 0 (0\%, 0 to 2)
- answered \code{unknown} in 76
- missing_secret 34 of 47, missing_dependency 31 of 35, no_network 21 of 41, opaque_check 31 of 43, contradiction 37 of 64
- 89 of 101 records of the three larger agents and 16 of 69 of the two local models
- 49 of 60 records of rounds 2 and 3
- 9 of the 11 tasks behind the held-out records
- 28 of 48 loops, against 33 with the cause given
- the decoy remedy would have run in 0
- projection gives 8 of 10 loops for Haiku, and the arm as run 9 of 10

