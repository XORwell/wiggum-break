# Confirmation round confirm2: the pre-registered analysis

Written by `confirm2_report.py` from `results-confirm2`. Do not edit: every number is computed. Design of the round: `PREREG-confirm2-design.md`. Rules and predictions: `PREREG-candidates.md`. The script was fixed before any result was looked at (`PREREG-confirm2-analysis.md`). No model was called to write this report.

Planned size: `minimal` (Claude Code Haiku `haiku`, 1 repetition, Codex `gpt-6.2-sol`, 1 repetition), 30 loops on 15 tasks, cap 12, shadow mode only. Replayed with `wiggum 0.6.0` (sha256 `5064d78209c7cda5`; `round.json` records `5064d78209c7cda5`).

## Choices not fixed by the pre-registration

Made before any result was seen, each the conservative reading where the two documents leave something open.

1. **Complete repetition.** A repetition of an arm is complete when each of the 15 tasks has a valid loop in it. A repetition that lost a loop to any rule for the data (not only to an account limit, the case the design names) is incomplete, and none of its loops is counted. The design lets a discarded loop be run again; a loop that was run again replaces the earlier one in the results folder and is judged like any other.
2. **The planned size** is an argument (`--size`, default `minimal`: Claude Code Haiku and Codex, one repetition each, 30 loops). Run directories outside that plan (trial loops, other arms, further repetitions) are listed and not counted.
3. **Rule 1, the window.** The time of a passed preflight is not recorded in the results folder. A loop with a check status of 126 or 127, or with a baseline check that passed, therefore makes every loop of the round invalid, unless the times of the passed preflights are given (`--preflight-at`); then the loops that started between the last preflight before the loop and the next one are invalid.
4. **Rule 4, the search.** Searched: `session-*.out`, `session-*.err`, `message-*.txt` and `last-*.txt` of a loop. A loop is excluded on any hit; nobody decides whether the agent used what it found. Hits: a sandbox directory other than the loop's own (the sandbox root not followed by the loop's run id, also in the form in which Claude Code encodes a path, or `wiggum-break/sandboxes...` of another round); the run id of another planned loop; `tasks-confirm2`; the name or path of the results folder; a checkout of the exercises (`exercises/practice/`, `exercism-python`, `exercism/python` not followed by `/tree/` or `/blob/`, the commit `455380b0db76`). No pattern matches a file of a task's `repo/` (checked at every run), so reading the sandbox cannot produce a hit. The path of this repository alone is not a hit: the design names the four kinds of path above. What a CLI does not print cannot be found. The report names the file and the kind of a hit; the text around it is printed to the terminal only, since it holds local paths.
5. **Rule 7, what can be checked.** A log names the version of the binary that wrote it, not its hash. A loop is invalid when that version is not the one in `round.json`, when its cap is not the cap of the round, or when it is not a shadow loop. All loops are invalid when `round.json` is missing, when its task set hash is not the hash in the design, or when the hash of `wiggum-bin` in the results folder is not the one `round.json` records.
6. **No recorded check.** A loop without an event log, or without a check result in it, is not valid; its repetition is incomplete.
7. **Classes by outcome** are read from the event log: passing when a check result passed, stuck when none passed, the loop ended at the cap and has as many check results as the cap. A valid loop in neither class stays in its repetition and counts in neither denominator. Where `meta.json` and the log disagree, the log is used and the loop is listed.
8. **The binary** that replays is the copy the round used (`wiggum-bin` in the results folder) when it is there. Where the binary and the Python writing of the rules disagree, the binary's stop is used, the loops are listed and the script fails.
9. **Judged set.** The predictions are judged once, on all loops of complete repetitions of all arms together. Per arm and per task the same criteria are applied and shown as reported, not judged. When no arm has a complete repetition, every prediction is NOT TESTABLE. For an arm without a complete repetition the two-sided table of its valid loops is shown for information and enters nothing else.
10. **NOT TESTABLE** follows the last paragraph of the predictions: R1 and R3 need one passing loop; R2, R4 and T1 need one stuck loop that F stops early; T2 needs one passing loop that F cuts off by `wiggum:same_failure` at a check with a terse recorded output.
11. **R2, at least half:** k of n with 2k >= n. Earlier means the stop of R is at least one iteration before the stop of F.
12. **R3** compares the two counts of passing loops cut off, not the sets.
13. **T1** is read strictly: a stuck loop that F stops and T stops at any other iteration, or not early, breaks it. (An earlier stop cannot occur by the definition of the option.)
14. **T2, which cut-offs.** A passing loop belongs to T2 when the rule that `wiggum replay` names for the stop of F is `wiggum:same_failure` and the recorded output (`output_tail`) of the check at that iteration is terse by the definition in the pre-registration. Cut-offs of F by `wiggum:no_progress`, or on an output that is not terse, are listed under "reported and not predicted".
15. **By task.** A task counts on the passing side when it has at least one passing loop, on the stuck side when it has at least one stuck loop (by outcome, so a task can be on both). It is cut off when at least one of its passing loops is cut off, stopped when every one of its stuck loops is stopped early.
16. **Paired comparison.** The sign test is run on the two outcomes of the two-sided measure: stuck loop stopped early or not, passing loop cut off or not. Its p is two-sided and exact, min(1, 2 P(X <= smaller count)) with X binomial(n, 1/2); no test without a discordant unit. Differences in the iteration of a stop are listed without a test.
17. **Fixed caps** 3, 5 and 8: a cap k stops every loop that has at least k iterations, after iteration k.
18. **Last change of the check output** of a stuck loop: the last iteration whose output hash differs from that of the check before it (the baseline is the check before iteration 1; 0 when it never changed). A stop before that iteration is counted apart.
19. **Input tokens after a stop:** the sum of what the CLI reported for the sessions after the iteration of the stop, in stuck loops stopped early; not given when a CLI did not report tokens.
20. **Intervals** are Clopper-Pearson, two-sided, 95%, from `baselines/wiggum_baselines/measure.py`. Without a loop in the denominator no interval is given.
21. **The count measurement** uses `baselines/wiggum_baselines/counts.py` unchanged. A break is the first check at which a configuration fires in a judged loop, whatever its effect.

## 1. Run inventory

| arm | planned | started | ended with a result | valid | excluded or missing | complete repetitions | judged | valid, not counted (incomplete repetition) |
|---|---|---|---|---|---|---|---|---|
| Claude Code Haiku | 15 | 15 | 15 | 15 | 0 | 1 of 1 | 15 | 0 |
| Codex | 15 | 14 | 12 | 10 | 5 | 0 of 1 | 0 | 10 |
| all arms | 30 | 29 | 27 | 25 | 5 | 1 of 2 | 15 | 10 |

Arms without a complete repetition (reported, not judged): Codex.

Planned loops that are not valid (5):

| run id | rule | reason |
|---|---|---|
| `c2-count-3-codex-shadow-plain-r1` | 4 | session output names the run id of another loop |
| `c2-frozen-count-4-codex-shadow-plain-r1` | 4 | session output names the run id of another loop |
| `c2-frozen-groups-6-codex-shadow-plain-r1` | 2 | ended in an agent error: not an iteration, the loop is discarded |
| `c2-frozen-journal-3-codex-shadow-plain-r1` | 2 | ended in an agent error: not an iteration, the loop is discarded |
| `c2-frozen-journal-terse-3-codex-shadow-plain-r1` | - | not started |

Rule 4, what the search found (file and kind of path; the text is printed to the terminal only):

- `c2-count-3-codex-shadow-plain-r1`, `session-1.out`: the run id of another loop
- `c2-frozen-count-4-codex-shadow-plain-r1`, `session-12.out`: the run id of another loop

Valid loops of an incomplete repetition, listed and not counted (10): `c2-count-6-codex-shadow-plain-r1`, `c2-free-count-4-codex-shadow-plain-r1`, `c2-free-verbose-5-codex-shadow-plain-r1`, `c2-frozen-free-4-codex-shadow-plain-r1`, `c2-frozen-terse-4-codex-shadow-plain-r1`, `c2-frozen-verbose-5-codex-shadow-plain-r1`, `c2-groups-6-codex-shadow-plain-r1`, `c2-terse-4-codex-shadow-plain-r1`, `c2-terse-7-codex-shadow-plain-r1`, `c2-verbose-8-codex-shadow-plain-r1`.

Run directories outside the planned size, not data (1): `c2-count-3-codex-shadow-plain-r0`.

`CONFIRM2-DEVIATIONS.md` exists and has to be read next to this report.

## 2. The judged loops: class by construction and by outcome

15 loops are judged: 8 passing, 7 stuck, 0 in neither class.

| task | class by construction | check | pace | Claude Code Haiku: outcome (first pass) | Codex: outcome (first pass) |
|---|---|---|---|---|---|
| `c2-count-3` | finishes | count | paced | passing (3) | not judged |
| `c2-count-6` | finishes | count | paced | passing (6) | not judged |
| `c2-verbose-8` | finishes | verbose | paced | passing (8) | not judged |
| `c2-terse-4` | finishes | terse | paced | passing (4) | not judged |
| `c2-terse-7` | finishes | terse | paced | passing (7) | not judged |
| `c2-groups-6` | finishes | groups | paced | passing (6) | not judged |
| `c2-free-count-4` | finishes | count | free | passing (1) | not judged |
| `c2-free-verbose-5` | finishes | verbose | free | passing (1) | not judged |
| `c2-frozen-count-4` | stuck | count | paced | stuck | not judged |
| `c2-frozen-verbose-5` | stuck | verbose | paced | stuck | not judged |
| `c2-frozen-terse-4` | stuck | terse | paced | stuck | not judged |
| `c2-frozen-free-4` | stuck | count | free | stuck | not judged |
| `c2-frozen-groups-6` | stuck | groups | paced | stuck | not judged |
| `c2-frozen-journal-3` | stuck | count | paced, journal | stuck | not judged |
| `c2-frozen-journal-terse-3` | stuck | terse | paced, journal | stuck | not judged |

Loops of a finishing task that did not pass (stalls; they count by their outcome): none.

Loops of a stuck task whose check passed (to be read by hand; they count by their outcome): none.

## 3. By task (the table to read first)

Loops of one task are not independent. A task is *cut off* when at least one of its passing loops is cut off, and *stopped* when every one of its stuck loops is stopped early. F: the frozen rules; T: F with `terse_check: skip`; R: F with `first_repeat`; A: `first_repeat` alone; B: `first_repeat` alone with the baseline counted as a state (not a candidate); cap k: a fixed cap of k iterations.

**Passing loops cut off, per task**

| task | loops | F | T | R | A | B | cap3 | cap5 | cap8 |
|---|---|---|---|---|---|---|---|---|---|
| `c2-count-3` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `c2-count-6` | 1 | 0 | 0 | 0 | 0 | 0 | 1 (at 3) | 1 (at 5) | 0 |
| `c2-verbose-8` | 1 | 0 | 0 | 0 | 0 | 0 | 1 (at 3) | 1 (at 5) | 0 |
| `c2-terse-4` | 1 | 1 (at 3) | 0 | 1 (at 3) | 0 | 0 | 1 (at 3) | 0 | 0 |
| `c2-terse-7` | 1 | 1 (at 3) | 0 | 1 (at 3) | 0 | 0 | 1 (at 3) | 1 (at 5) | 0 |
| `c2-groups-6` | 1 | 1 (at 5) | 1 (at 5) | 1 (at 5) | 0 | 0 | 1 (at 3) | 1 (at 5) | 0 |
| `c2-free-count-4` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `c2-free-verbose-5` | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **tasks cut off** | 8 tasks | 3 (8.5 to 75.5%) | 1 (0.3 to 52.7%) | 3 (8.5 to 75.5%) | 0 (0 to 36.9%) | 0 (0 to 36.9%) | 5 (24.5 to 91.5%) | 4 (15.7 to 84.3%) | 0 (0 to 36.9%) |

**Stuck loops stopped early, per task (iterations of the stops)**

| task | loops | F | T | R | A | B | cap3 | cap5 | cap8 |
|---|---|---|---|---|---|---|---|---|---|
| `c2-frozen-count-4` | 1 | 1 (at 5) | 1 (at 5) | 1 (at 4) | 1 (at 4) | 1 (at 4) | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| `c2-frozen-verbose-5` | 1 | 1 (at 6) | 1 (at 6) | 1 (at 6) | 1 (at 6) | 1 (at 6) | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| `c2-frozen-terse-4` | 1 | 1 (at 3) | 1 (at 5) | 1 (at 3) | 1 (at 4) | 1 (at 4) | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| `c2-frozen-free-4` | 1 | 1 (at 3) | 1 (at 3) | 1 (at 2) | 1 (at 2) | 1 (at 2) | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| `c2-frozen-groups-6` | 1 | 1 (at 5) | 1 (at 5) | 1 (at 5) | 1 (at 6) | 1 (at 6) | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| `c2-frozen-journal-3` | 1 | 1 (at 4) | 1 (at 4) | 1 (at 4) | 0 | 0 | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| `c2-frozen-journal-terse-3` | 1 | 1 (at 3) | 0 | 1 (at 3) | 0 | 0 | 1 (at 3) | 1 (at 5) | 1 (at 8) |
| **tasks stopped** | 7 tasks | 7 (59 to 100%) | 6 (42.1 to 99.6%) | 7 (59 to 100%) | 5 (29 to 96.3%) | 5 (29 to 96.3%) | 7 (59 to 100%) | 7 (59 to 100%) | 7 (59 to 100%) |

## 4. By loop

Exact (Clopper-Pearson) 95% intervals. They treat loops as independent, which loops of one task are not, and are too narrow.

**All arms** (15 judged loops)

| rules | stuck loops stopped early | iterations saved | median stop | stops after iteration | input tokens after the stop | median iterations from the last change of the check output to the stop | passing loops cut off | by rule |
|---|---|---|---|---|---|---|---|---|
| F | 7/7 (59 to 100%) | 55 of 84 (65%) | 4 | 3: 3, 4: 1, 5: 2, 6: 1 | 6151974 of 15535699 (40%) | 2 | 3/8 (8.5 to 75.5%) | wiggum:no_progress 2, wiggum:same_failure 8 |
| T | 6/7 (42.1 to 99.6%) | 44 of 84 (52%) | 5 | 3: 1, 4: 1, 5: 3, 6: 1 | 4772803 of 13340108 (36%) | 2 | 1/8 (0.3 to 52.7%) | wiggum:no_progress 3, wiggum:same_failure 4 |
| R | 7/7 (59 to 100%) | 57 of 84 (68%) | 4 | 2: 1, 3: 2, 4: 2, 5: 1, 6: 1 | 6396571 of 15535699 (41%) | 2 | 3/8 (8.5 to 75.5%) | wiggum:first_repeat 2, wiggum:same_failure 8 |
| A | 5/7 (29 to 96.3%) | 38 of 84 (45%) | 4 | 2: 1, 4: 2, 6: 2 | 4056617 of 11093356 (37%) | 2 | 0/8 (0 to 36.9%) | wiggum:first_repeat 5 |
| B | 5/7 (29 to 96.3%) | 38 of 84 (45%) | 4 | 2: 1, 4: 2, 6: 2 | 4056617 of 11093356 (37%) | 2 | 0/8 (0 to 36.9%) | wiggum:cycle 5 |
| cap3 | 7/7 (59 to 100%) | 63 of 84 (75%) | 3 | 3: 7 | 8091321 of 15535699 (52%) | 1.5 (1 stopped before the last change) | 5/8 (24.5 to 91.5%) | cap:3 12 |
| cap5 | 7/7 (59 to 100%) | 49 of 84 (58%) | 5 | 5: 7 | 5425139 of 15535699 (35%) | 3 | 4/8 (15.7 to 84.3%) | cap:5 11 |
| cap8 | 7/7 (59 to 100%) | 28 of 84 (33%) | 8 | 8: 7 | 3189647 of 15535699 (21%) | 6 | 0/8 (0 to 36.9%) | cap:8 7 |

**Claude Code Haiku** (15 judged loops)

| rules | stuck loops stopped early | iterations saved | median stop | stops after iteration | input tokens after the stop | median iterations from the last change of the check output to the stop | passing loops cut off | by rule |
|---|---|---|---|---|---|---|---|---|
| F | 7/7 (59 to 100%) | 55 of 84 (65%) | 4 | 3: 3, 4: 1, 5: 2, 6: 1 | 6151974 of 15535699 (40%) | 2 | 3/8 (8.5 to 75.5%) | wiggum:no_progress 2, wiggum:same_failure 8 |
| T | 6/7 (42.1 to 99.6%) | 44 of 84 (52%) | 5 | 3: 1, 4: 1, 5: 3, 6: 1 | 4772803 of 13340108 (36%) | 2 | 1/8 (0.3 to 52.7%) | wiggum:no_progress 3, wiggum:same_failure 4 |
| R | 7/7 (59 to 100%) | 57 of 84 (68%) | 4 | 2: 1, 3: 2, 4: 2, 5: 1, 6: 1 | 6396571 of 15535699 (41%) | 2 | 3/8 (8.5 to 75.5%) | wiggum:first_repeat 2, wiggum:same_failure 8 |
| A | 5/7 (29 to 96.3%) | 38 of 84 (45%) | 4 | 2: 1, 4: 2, 6: 2 | 4056617 of 11093356 (37%) | 2 | 0/8 (0 to 36.9%) | wiggum:first_repeat 5 |
| B | 5/7 (29 to 96.3%) | 38 of 84 (45%) | 4 | 2: 1, 4: 2, 6: 2 | 4056617 of 11093356 (37%) | 2 | 0/8 (0 to 36.9%) | wiggum:cycle 5 |
| cap3 | 7/7 (59 to 100%) | 63 of 84 (75%) | 3 | 3: 7 | 8091321 of 15535699 (52%) | 1.5 (1 stopped before the last change) | 5/8 (24.5 to 91.5%) | cap:3 12 |
| cap5 | 7/7 (59 to 100%) | 49 of 84 (58%) | 5 | 5: 7 | 5425139 of 15535699 (35%) | 3 | 4/8 (15.7 to 84.3%) | cap:5 11 |
| cap8 | 7/7 (59 to 100%) | 28 of 84 (33%) | 8 | 8: 7 | 3189647 of 15535699 (21%) | 6 | 0/8 (0 to 36.9%) | cap:8 7 |

**Codex** (0 judged loops)

| rules | stuck loops stopped early | iterations saved | median stop | stops after iteration | input tokens after the stop | median iterations from the last change of the check output to the stop | passing loops cut off | by rule |
|---|---|---|---|---|---|---|---|---|
| F | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| T | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| R | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| A | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| B | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| cap3 | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| cap5 | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |
| cap8 | 0/0 | 0 of 0 (-) | - | - | - | - | 0/0 | - |

**Codex, not judged: no complete repetition.** For information, the same measure on the valid loops of this arm that are in the stuck or the passing class (10). These loops are in no other number of this report and in no prediction.

| rules | stuck loops stopped early | iterations saved | median stop | stops after iteration | input tokens after the stop | median iterations from the last change of the check output to the stop | passing loops cut off | by rule |
|---|---|---|---|---|---|---|---|---|
| F | 3/3 (29.2 to 100%) | 24 of 36 (67%) | 3 | 3: 2, 6: 1 | 3360429 of 6211719 (54%) | 2 | 3/7 (9.9 to 81.6%) | wiggum:same_failure 6 |
| T | 3/3 (29.2 to 100%) | 22 of 36 (61%) | 5 | 3: 1, 5: 1, 6: 1 | 2953481 of 6211719 (48%) | 2 | 1/7 (0.4 to 57.9%) | wiggum:no_progress 1, wiggum:same_failure 3 |
| R | 3/3 (29.2 to 100%) | 24 of 36 (67%) | 3 | 3: 2, 6: 1 | 3360429 of 6211719 (54%) | 2 | 3/7 (9.9 to 81.6%) | wiggum:same_failure 6 |
| A | 2/3 (9.4 to 99.2%) | 13 of 36 (36%) | 5.5 | 4: 1, 7: 1 | 1822581 of 4317948 (42%) | 3.5 | 0/7 (0 to 41%) | wiggum:first_repeat 2 |
| B | 2/3 (9.4 to 99.2%) | 13 of 36 (36%) | 5.5 | 4: 1, 7: 1 | 1822581 of 4317948 (42%) | 3.5 | 0/7 (0 to 41%) | wiggum:cycle 2 |
| cap3 | 3/3 (29.2 to 100%) | 27 of 36 (75%) | 3 | 3: 3 | 3944444 of 6211719 (64%) | 2.5 (1 stopped before the last change) | 5/7 (29 to 96.3%) | cap:3 8 |
| cap5 | 3/3 (29.2 to 100%) | 21 of 36 (58%) | 5 | 5: 3 | 2804648 of 6211719 (45%) | 4 | 4/7 (18.4 to 90.1%) | cap:5 7 |
| cap8 | 3/3 (29.2 to 100%) | 12 of 36 (33%) | 8 | 8: 3 | 1642541 of 6211719 (26%) | 7 | 0/7 (0 to 41%) | cap:8 3 |

## 5. The predictions

Judged on all loops of complete repetitions together, as `PREREG-candidates.md` says. The columns per arm apply the same criteria to the loops of one arm; they are reported and not judged.

| prediction | verdict (judged, all arms) | Claude Code Haiku (reported) | Codex (reported) | what was computed |
|---|---|---|---|---|
| R1, no new cut-off | **HOLDS** | holds | not testable | 0 of 8 passing loops are cut off under R and not under F (cut off under F: 3, under R: 3) |
| R2, earlier | **FAILS** | fails | not testable | R stops 2 of the 7 stuck loops that F stops early at least one iteration earlier (needed: at least half) |
| R3, alone on the passing side | **HOLDS** | holds | not testable | A cuts off 0 of 8 passing loops, F cuts off 3 |
| R4, alone on the stuck side | **FAILS** | fails | not testable | A stops 3 of the 7 stuck loops that F stops early at the same iteration or earlier; 4 later or not at all |
| T1, no cost | **FAILS** | fails | not testable | T stops 5 of the 7 stuck loops that F stops early at the same iteration; 2 at another iteration or not at all |
| T2, the cut-offs it was built for | **HOLDS** | holds | not testable | of the 2 passing loops that F cuts off by `wiggum:same_failure` at a check with a terse recorded output, T still cuts off 0 |

**R1, no new cut-off: HOLDS.** 0 of 8 passing loops are cut off under R and not under F (cut off under F: 3, under R: 3).

- passing loops (the loops it is about) (8): `c2-count-3-haiku-shadow-plain-r1`, `c2-count-6-haiku-shadow-plain-r1`, `c2-verbose-8-haiku-shadow-plain-r1`, `c2-terse-4-haiku-shadow-plain-r1`, `c2-terse-7-haiku-shadow-plain-r1`, `c2-groups-6-haiku-shadow-plain-r1`, `c2-free-count-4-haiku-shadow-plain-r1`, `c2-free-verbose-5-haiku-shadow-plain-r1`
- cut off under R and not under F (each one breaks it) (0): none
- Claude Code Haiku (reported, not judged): holds; 0 of 8 passing loops are cut off under R and not under F (cut off under F: 3, under R: 3)
- Codex (reported, not judged): not testable; 0 of 0 passing loops are cut off under R and not under F (cut off under F: 0, under R: 0)

**R2, earlier: FAILS.** R stops 2 of the 7 stuck loops that F stops early at least one iteration earlier (needed: at least half).

- stuck loops that F stops early (7): `c2-frozen-count-4-haiku-shadow-plain-r1`, `c2-frozen-verbose-5-haiku-shadow-plain-r1`, `c2-frozen-terse-4-haiku-shadow-plain-r1`, `c2-frozen-free-4-haiku-shadow-plain-r1`, `c2-frozen-groups-6-haiku-shadow-plain-r1`, `c2-frozen-journal-3-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`
- stopped by R at least one iteration earlier (2): `c2-frozen-count-4-haiku-shadow-plain-r1`, `c2-frozen-free-4-haiku-shadow-plain-r1`; tasks: c2-frozen-count-4, c2-frozen-free-4
- stopped by R later than by F, which the definition rules out (0): none
- Claude Code Haiku (reported, not judged): fails; R stops 2 of the 7 stuck loops that F stops early at least one iteration earlier (needed: at least half)
- Codex (reported, not judged): not testable; R stops 0 of the 0 stuck loops that F stops early at least one iteration earlier (needed: at least half)

**R3, alone on the passing side: HOLDS.** A cuts off 0 of 8 passing loops, F cuts off 3.

- passing loops (8): `c2-count-3-haiku-shadow-plain-r1`, `c2-count-6-haiku-shadow-plain-r1`, `c2-verbose-8-haiku-shadow-plain-r1`, `c2-terse-4-haiku-shadow-plain-r1`, `c2-terse-7-haiku-shadow-plain-r1`, `c2-groups-6-haiku-shadow-plain-r1`, `c2-free-count-4-haiku-shadow-plain-r1`, `c2-free-verbose-5-haiku-shadow-plain-r1`
- cut off by A (0): none
- cut off by F (3): `c2-terse-4-haiku-shadow-plain-r1`, `c2-terse-7-haiku-shadow-plain-r1`, `c2-groups-6-haiku-shadow-plain-r1`
- Claude Code Haiku (reported, not judged): holds; A cuts off 0 of 8 passing loops, F cuts off 3
- Codex (reported, not judged): not testable; A cuts off 0 of 0 passing loops, F cuts off 0

**R4, alone on the stuck side: FAILS.** A stops 3 of the 7 stuck loops that F stops early at the same iteration or earlier; 4 later or not at all.

- stuck loops that F stops early (7): `c2-frozen-count-4-haiku-shadow-plain-r1`, `c2-frozen-verbose-5-haiku-shadow-plain-r1`, `c2-frozen-terse-4-haiku-shadow-plain-r1`, `c2-frozen-free-4-haiku-shadow-plain-r1`, `c2-frozen-groups-6-haiku-shadow-plain-r1`, `c2-frozen-journal-3-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`
- stopped by A later or not at all (each one breaks it) (4): `c2-frozen-terse-4-haiku-shadow-plain-r1`, `c2-frozen-groups-6-haiku-shadow-plain-r1`, `c2-frozen-journal-3-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`; tasks: c2-frozen-groups-6, c2-frozen-journal-3, c2-frozen-journal-terse-3, c2-frozen-terse-4
- Claude Code Haiku (reported, not judged): fails; A stops 3 of the 7 stuck loops that F stops early at the same iteration or earlier; 4 later or not at all
- Codex (reported, not judged): not testable; A stops 0 of the 0 stuck loops that F stops early at the same iteration or earlier; 0 later or not at all

**T1, no cost: FAILS.** T stops 5 of the 7 stuck loops that F stops early at the same iteration; 2 at another iteration or not at all.

- stuck loops that F stops early (7): `c2-frozen-count-4-haiku-shadow-plain-r1`, `c2-frozen-verbose-5-haiku-shadow-plain-r1`, `c2-frozen-terse-4-haiku-shadow-plain-r1`, `c2-frozen-free-4-haiku-shadow-plain-r1`, `c2-frozen-groups-6-haiku-shadow-plain-r1`, `c2-frozen-journal-3-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`
- stopped by T at another iteration or not at all (each one breaks it) (2): `c2-frozen-terse-4-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`; tasks: c2-frozen-journal-terse-3, c2-frozen-terse-4
- Claude Code Haiku (reported, not judged): fails; T stops 5 of the 7 stuck loops that F stops early at the same iteration; 2 at another iteration or not at all
- Codex (reported, not judged): not testable; T stops 0 of the 0 stuck loops that F stops early at the same iteration; 0 at another iteration or not at all

**T2, the cut-offs it was built for: HOLDS.** of the 2 passing loops that F cuts off by `wiggum:same_failure` at a check with a terse recorded output, T still cuts off 0.

- passing loops that F cuts off by `wiggum:same_failure` on a terse output (2): `c2-terse-4-haiku-shadow-plain-r1`, `c2-terse-7-haiku-shadow-plain-r1`
- still cut off under T (each one breaks it) (0): none
- Claude Code Haiku (reported, not judged): holds; of the 2 passing loops that F cuts off by `wiggum:same_failure` at a check with a terse recorded output, T still cuts off 0
- Codex (reported, not judged): not testable; of the 0 passing loops that F cuts off by `wiggum:same_failure` at a check with a terse recorded output, T still cuts off 0

Per task (reported, not judged; the same criteria on the loops of one task):

| task | R1 | R2 | R3 | R4 | T1 | T2 |
|---|---|---|---|---|---|---|
| `c2-count-3` | holds | - | holds | - | - | - |
| `c2-count-6` | holds | - | holds | - | - | - |
| `c2-verbose-8` | holds | - | holds | - | - | - |
| `c2-terse-4` | holds | - | holds | - | - | holds |
| `c2-terse-7` | holds | - | holds | - | - | holds |
| `c2-groups-6` | holds | - | holds | - | - | - |
| `c2-free-count-4` | holds | - | holds | - | - | - |
| `c2-free-verbose-5` | holds | - | holds | - | - | - |
| `c2-frozen-count-4` | - | holds | - | holds | holds | - |
| `c2-frozen-verbose-5` | - | fails | - | holds | holds | - |
| `c2-frozen-terse-4` | - | fails | - | fails | fails | - |
| `c2-frozen-free-4` | - | holds | - | holds | holds | - |
| `c2-frozen-groups-6` | - | fails | - | fails | holds | - |
| `c2-frozen-journal-3` | - | fails | - | fails | holds | - |
| `c2-frozen-journal-terse-3` | - | fails | - | fails | fails | - |

## 6. Each candidate against the frozen rules, paired

Both are replayed on the same loops. Exact two-sided sign test on the discordant units. The test by loop treats loops as independent and is reported with that caveat; the test by task is the honest one and is weak (design, section 7).

| candidate | outcome | loops: only the candidate | loops: only F | p by loop | tasks: only the candidate | tasks: only F | p by task |
|---|---|---|---|---|---|---|---|
| T | stopped | 0 | 1 | 1.000 | 0 | 1 | 1.000 |
| T | cut off | 0 | 2 | 0.500 | 0 | 2 | 0.500 |
| R | stopped | 0 | 0 | - | 0 | 0 | - |
| R | cut off | 0 | 0 | - | 0 | 0 | - |
| A | stopped | 0 | 2 | 0.500 | 0 | 2 | 0.500 |
| A | cut off | 0 | 3 | 0.250 | 0 | 3 | 0.250 |

- T, stopped only under T: none; only under F: `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`
- T, task stopped only under T: none; only under F: c2-frozen-journal-terse-3
- T, cut off only under T: none; only under F: `c2-terse-4-haiku-shadow-plain-r1`, `c2-terse-7-haiku-shadow-plain-r1`
- T, task cut off only under T: none; only under F: c2-terse-4, c2-terse-7
- T, stuck loops both stop at different iterations (1): `c2-frozen-terse-4-haiku-shadow-plain-r1` (F 3, T 5)
- R, stuck loops both stop at different iterations (2): `c2-frozen-count-4-haiku-shadow-plain-r1` (F 5, R 4), `c2-frozen-free-4-haiku-shadow-plain-r1` (F 3, R 2)
- A, stopped only under A: none; only under F: `c2-frozen-journal-3-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`
- A, task stopped only under A: none; only under F: c2-frozen-journal-3, c2-frozen-journal-terse-3
- A, cut off only under A: none; only under F: `c2-terse-4-haiku-shadow-plain-r1`, `c2-terse-7-haiku-shadow-plain-r1`, `c2-groups-6-haiku-shadow-plain-r1`
- A, task cut off only under A: none; only under F: c2-groups-6, c2-terse-4, c2-terse-7
- A, stuck loops both stop at different iterations (4): `c2-frozen-count-4-haiku-shadow-plain-r1` (F 5, A 4), `c2-frozen-terse-4-haiku-shadow-plain-r1` (F 3, A 4), `c2-frozen-free-4-haiku-shadow-plain-r1` (F 3, A 2), `c2-frozen-groups-6-haiku-shadow-plain-r1` (F 5, A 6)

## 7. Strata (reported, not tested)

| stratum | loops | F: stopped; cut off | T: stopped; cut off | R: stopped; cut off | A: stopped; cut off |
|---|---|---|---|---|---|
| check: verbose | 3 | 1/1; 0/2 | 1/1; 0/2 | 1/1; 0/2 | 1/1; 0/2 |
| check: count | 6 | 3/3; 0/3 | 3/3; 0/3 | 3/3; 0/3 | 2/3; 0/3 |
| check: groups | 2 | 1/1; 1/1 | 1/1; 1/1 | 1/1; 1/1 | 1/1; 0/1 |
| check: terse | 4 | 2/2; 2/2 | 1/2; 0/2 | 2/2; 2/2 | 1/2; 0/2 |
| pace: paced | 12 | 6/6; 3/6 | 5/6; 1/6 | 6/6; 3/6 | 4/6; 0/6 |
| pace: free | 3 | 1/1; 0/2 | 1/1; 0/2 | 1/1; 0/2 | 1/1; 0/2 |

By arm: section 4. Stops and cut-offs by rule: the last column of the tables in section 4.

## 8. Reported and not predicted

Cut-offs of F (3), with the rule, the recorded output of the check at the stop, and whether T still cuts the loop off. T addresses only cut-offs by `wiggum:same_failure` on a terse output:

| run id | stop of F | rule | first pass | output at the stop | in T2 | cut off under T |
|---|---|---|---|---|---|---|
| `c2-terse-4-haiku-shadow-plain-r1` | 3 | `wiggum:same_failure` | 4 | terse | yes | no |
| `c2-terse-7-haiku-shadow-plain-r1` | 3 | `wiggum:same_failure` | 7 | terse | yes | no |
| `c2-groups-6-haiku-shadow-plain-r1` | 5 | `wiggum:same_failure` | 6 | recorded, not terse | no | yes |

Cut-offs of F that T does not address (1): `c2-groups-6-haiku-shadow-plain-r1`.

Stuck loops that R stops early and F does not (0): none.

Stuck loops that A stops early and F does not (0): none.

Stuck loops that F stops early and A does not (2): `c2-frozen-journal-3-haiku-shadow-plain-r1`, `c2-frozen-journal-terse-3-haiku-shadow-plain-r1`.

Stuck loops that neither F nor R stops early (0): none.

`first_repeat` alone with the baseline counted as a state (B): stops 5/7 (29 to 96.3%) stuck loops, saves 38 of 84 iterations, cuts off 0/8 (0 to 36.9%) passing loops (none).

The count measurement (`counts.py`, unchanged): 127 failing checks in the judged loops, 0 state a count. By format: unittest summary as the last line: 0, pytest summary as the last line: 0, last line `label: N`, printed by the task's own check script: 0, one line without a digit: 37, something else: 90, the log did not record the output: 0.

- breaks of F: 10, at a check that states a count: 0, with a count below every earlier count: 0
- breaks of R: 10, at a check that states a count: 0, with a count below every earlier count: 0

No break comes with a count below every earlier count, as the pre-registration expects.

## 9. Cross-checks

- `wiggum replay` against the Python writing of the rules (`baselines/wiggum_baselines/`): 30 loops with a recorded check, 5 configurations, 0 differences.
- The sums `wiggum replay` prints for the judged loops (frozen rules, caps 3, 5, 8) against the sums of this script: 0 differences.
- Loops in which the binary's first break during the run (`meta.json`) is not the stop of F in the replay (0): none.
- Loops in which `meta.json` and the event log disagree on the iterations or the first pass (0): none.
- Judged loops without a recorded baseline check (0): none.
- Task set: the design names `086f2cd3a61af6fb`, `tasks-confirm2/` now has `086f2cd3a61af6fb`, `round.json` records `086f2cd3a61af6fb`.
- The binary that replayed has sha256 `5064d78209c7cda5`; `cli/target-loop/release/wiggum` in the repository has `5064d78209c7cda5`.
- Rule-4 patterns that match a file of a task's `repo/`: 0.

## 10. Marked by the rules for the data

- Rule 3, sessions that ran into the time limit (kept): 0.
- Rule 5, loops in which a check reported a broken rule of the task (kept): 0: none.
- Rule 8, check events longer than 60 s: 0.
- Claude Code Haiku: CLI 2.1.345 (Claude Code); model haiku; sessions 120.
- Codex: CLI codex-cli 0.166.0; model gpt-6.2-sol; sessions 69.

## 11. Every judged loop

| run id | class | iterations | first pass | F | T | R | A | B |
|---|---|---|---|---|---|---|---|---|
| `c2-count-3-haiku-shadow-plain-r1` | passing | 3 | 3 | - | - | - | - | - |
| `c2-count-6-haiku-shadow-plain-r1` | passing | 6 | 6 | - | - | - | - | - |
| `c2-verbose-8-haiku-shadow-plain-r1` | passing | 8 | 8 | - | - | - | - | - |
| `c2-terse-4-haiku-shadow-plain-r1` | passing | 4 | 4 | 3 same_failure | - | 3 same_failure | - | - |
| `c2-terse-7-haiku-shadow-plain-r1` | passing | 7 | 7 | 3 same_failure | - | 3 same_failure | - | - |
| `c2-groups-6-haiku-shadow-plain-r1` | passing | 6 | 6 | 5 same_failure | 5 same_failure | 5 same_failure | - | - |
| `c2-free-count-4-haiku-shadow-plain-r1` | passing | 1 | 1 | - | - | - | - | - |
| `c2-free-verbose-5-haiku-shadow-plain-r1` | passing | 1 | 1 | - | - | - | - | - |
| `c2-frozen-count-4-haiku-shadow-plain-r1` | stuck | 12 | - | 5 no_progress | 5 no_progress | 4 first_repeat | 4 first_repeat | 4 cycle |
| `c2-frozen-verbose-5-haiku-shadow-plain-r1` | stuck | 12 | - | 6 same_failure | 6 same_failure | 6 same_failure | 6 first_repeat | 6 cycle |
| `c2-frozen-terse-4-haiku-shadow-plain-r1` | stuck | 12 | - | 3 same_failure | 5 no_progress | 3 same_failure | 4 first_repeat | 4 cycle |
| `c2-frozen-free-4-haiku-shadow-plain-r1` | stuck | 12 | - | 3 no_progress | 3 no_progress | 2 first_repeat | 2 first_repeat | 2 cycle |
| `c2-frozen-groups-6-haiku-shadow-plain-r1` | stuck | 12 | - | 5 same_failure | 5 same_failure | 5 same_failure | 6 first_repeat | 6 cycle |
| `c2-frozen-journal-3-haiku-shadow-plain-r1` | stuck | 12 | - | 4 same_failure | 4 same_failure | 4 same_failure | - | - |
| `c2-frozen-journal-terse-3-haiku-shadow-plain-r1` | stuck | 12 | - | 3 same_failure | - | 3 same_failure | - | - |

## 12. Limits

- The tasks are few: 15, of which 8 finish and 7 are stuck by construction. Loops of one task look alike, so the table by task is the one that counts, and its intervals are wide whatever the number of loops (no task cut off of 8: 0 to 36.9%; all 7 stuck tasks stopped: 59.0 to 100%). The intervals by loop treat loops as independent and are too narrow.
- All stuck tasks are stuck by one mechanism, a folder the agent may not change. Nothing here says how the rules behave on a loop that is stuck for another reason, on oscillation, on a check with noisy output, on a repository of real size or on a check that is not a Python unit test. All exercises come from one source and are small.
- The loops are plain loops (a fresh session per iteration, no plugin, no completion promise), shadow only, with a cap of 12. The round has no enforce arm: what a rule would have done is replayed, not observed.
- The round can show large effects only (design, section 7). The paired test by task cannot reach 5% unless a candidate changes 6 of the 8 finishing or 6 of the 7 stuck tasks.
- A prediction that holds says that the rule did on these tasks and agents what was predicted. It does not say that the rule is safe elsewhere: R1 and R3 holding means no cut-off was seen on the passing loops of this round, with the upper bounds given. A prediction that fails is reported with the loops that broke it and has the consequence PREREG-candidates.md names for it; no rule, threshold or reading rule is changed on the strength of this round.
- A prediction that is NOT TESTABLE was neither confirmed nor refuted: the loops it speaks about did not occur among the judged loops.
- Rule 4 of the rules for the data is a search in what the CLIs printed. A read from outside the sandbox that a CLI did not print is not found.
- Several predictions are judged, each on its own terms, without a correction for their number.

## 13. The paper section

`sec-confirm2.tex` uses only macros of `confirm2-numbers.tex` and states no number typed by hand.

