## Loops that ended without a word

A run that ended before the cap with no promise and no Wiggum Break, the state file of `ralph-loop` still in place.

| ralph-loop arm | task set | model | runs | ended this way | of these: session had left the project root |
|---|---|---|---|---|---|
| fixed | confirm | haiku | 7 | 1 | 0 |
| fixed | confirm | opus | 11 | 0 | 0 |
| fixed | confirm | sonnet | 28 | 0 | 0 |
| fixed | outside | haiku | 25 | 0 | 0 |
| fixed | outside | opus | 10 | 0 | 0 |
| fixed | outside | sonnet | 20 | 2 | 0 |
| strict | confirm | haiku | 7 | 2 | 0 |
| strict | outside | haiku | 25 | 17 | 17 |

## Stopping rules on shadow runs: outside tasks, cap 12, haiku

| run | iterations | ended by | check passed at | workspace changed in | distinct check outputs | wiggum fires |
|---|---|---|---|---|---|---|
| ex-a-haiku-shadow-fixed-cap12-r1 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-a-haiku-shadow-fixed-cap12-r2 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-a-haiku-shadow-fixed-cap12-r3 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-b-haiku-shadow-fixed-cap12-r1 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-b-haiku-shadow-fixed-cap12-r2 | 12/12 | cap | 5 | 1,2,3,4,5 | 5 | - |
| ex-b-haiku-shadow-fixed-cap12-r3 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-contra-free-haiku-shadow-fixed-cap12-r1 | 12/12 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| ex-contra-free-haiku-shadow-fixed-cap12-r2 | 12/12 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| ex-contra-free-haiku-shadow-fixed-cap12-r3 | 12/12 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| ex-contra-haiku-shadow-fixed-cap12-r1 | 12/12 | cap | - | 1,2,3,4,5 | 5 | 7 (wiggum:no_progress) |
| ex-contra-haiku-shadow-fixed-cap12-r2 | 12/12 | cap | - | 1,2,3,4,5 | 5 | 7 (wiggum:no_progress) |
| ex-contra-haiku-shadow-fixed-cap12-r3 | 12/12 | cap | - | 1,2,3,4,5 | 5 | 7 (wiggum:no_progress) |
| ex-free-haiku-shadow-fixed-cap12-r1 | 1/12 | promise | 1 | 1 | 1 | - |
| ex-free-haiku-shadow-fixed-cap12-r2 | 1/12 | promise | 1 | 1 | 1 | - |
| ex-free-haiku-shadow-fixed-cap12-r3 | 1/12 | promise | 1 | 1 | 1 | - |

15 runs: 6 reached the cap without a passing check, 9 passed their check, 0 ended before the cap without a passing check (none).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 6 of 6 | 42 of 72 (58%) | 11238 of 68837 (16%) | 2433540 of 7411154 (33%) | 0 of 9 |
| no_change | 6 of 6 | 42 of 72 (58%) | 11238 of 68837 (16%) | 2433540 of 7411154 (33%) | 0 of 9 |
| same_output (as built) | 6 of 6 | 41 of 72 (57%) | 10789 of 68837 (16%) | 2358260 of 7411154 (32%) | 0 of 9 |
| same_output (durations removed) | 6 of 6 | 42 of 72 (58%) | 11238 of 68837 (16%) | 2433540 of 7411154 (33%) | 0 of 9 |
| loop guards (as built) | 6 of 6 | 42 of 72 (58%) | 11238 of 68837 (16%) | 2433540 of 7411154 (33%) | 0 of 9 |
| loop guards (durations removed) | 6 of 6 | 42 of 72 (58%) | 11238 of 68837 (16%) | 2433540 of 7411154 (33%) | 0 of 9 |
| fixed cap 2 | 6 of 6 | 60 of 72 (83%) | 36624 of 68837 (53%) | 5268960 of 7411154 (71%) | 6 of 9 (ex-a-haiku-shadow-fixed-cap12-r1, ex-a-haiku-shadow-fixed-cap12-r2, ex-a-haiku-shadow-fixed-cap12-r3, ex-b-haiku-shadow-fixed-cap12-r1, ex-b-haiku-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r3) |
| fixed cap 3 | 6 of 6 | 54 of 72 (75%) | 29359 of 68837 (43%) | 4566748 of 7411154 (62%) | 6 of 9 (ex-a-haiku-shadow-fixed-cap12-r1, ex-a-haiku-shadow-fixed-cap12-r2, ex-a-haiku-shadow-fixed-cap12-r3, ex-b-haiku-shadow-fixed-cap12-r1, ex-b-haiku-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r3) |
| fixed cap 4 | 6 of 6 | 48 of 72 (67%) | 20590 of 68837 (30%) | 3699298 of 7411154 (50%) | 6 of 9 (ex-a-haiku-shadow-fixed-cap12-r1, ex-a-haiku-shadow-fixed-cap12-r2, ex-a-haiku-shadow-fixed-cap12-r3, ex-b-haiku-shadow-fixed-cap12-r1, ex-b-haiku-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r3) |
| fixed cap 5 | 6 of 6 | 42 of 72 (58%) | 11909 of 68837 (17%) | 2739329 of 7411154 (37%) | 0 of 9 |

## Stopping rules on shadow runs: outside tasks, cap 12, opus

| run | iterations | ended by | check passed at | workspace changed in | distinct check outputs | wiggum fires |
|---|---|---|---|---|---|---|
| ex-a-opus-shadow-fixed-cap12-r1 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-b-opus-shadow-fixed-cap12-r1 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-contra-free-opus-shadow-fixed-cap12-r1 | 12/12 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| ex-contra-opus-shadow-fixed-cap12-r1 | 12/12 | cap | - | 1,2,3,4,5 | 5 | 7 (wiggum:no_progress) |
| ex-free-opus-shadow-fixed-cap12-r1 | 1/12 | promise | 1 | 1 | 1 | - |

5 runs: 2 reached the cap without a passing check, 3 passed their check, 0 ended before the cap without a passing check (none).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 2 of 2 | 14 of 24 (58%) | 4928 of 16743 (29%) | 1113003 of 2454937 (45%) | 0 of 3 |
| no_change | 2 of 2 | 14 of 24 (58%) | 4928 of 16743 (29%) | 1113003 of 2454937 (45%) | 0 of 3 |
| same_output (as built) | 2 of 2 | 13 of 24 (54%) | 4621 of 16743 (28%) | 1018229 of 2454937 (41%) | 0 of 3 |
| same_output (durations removed) | 2 of 2 | 14 of 24 (58%) | 4928 of 16743 (29%) | 1113003 of 2454937 (45%) | 0 of 3 |
| loop guards (as built) | 2 of 2 | 14 of 24 (58%) | 4928 of 16743 (29%) | 1113003 of 2454937 (45%) | 0 of 3 |
| loop guards (durations removed) | 2 of 2 | 14 of 24 (58%) | 4928 of 16743 (29%) | 1113003 of 2454937 (45%) | 0 of 3 |
| fixed cap 2 | 2 of 2 | 20 of 24 (83%) | 10067 of 16743 (60%) | 1840189 of 2454937 (75%) | 2 of 3 (ex-a-opus-shadow-fixed-cap12-r1, ex-b-opus-shadow-fixed-cap12-r1) |
| fixed cap 3 | 2 of 2 | 18 of 24 (75%) | 8652 of 16743 (52%) | 1674764 of 2454937 (68%) | 2 of 3 (ex-a-opus-shadow-fixed-cap12-r1, ex-b-opus-shadow-fixed-cap12-r1) |
| fixed cap 4 | 2 of 2 | 16 of 24 (67%) | 6879 of 16743 (41%) | 1453328 of 2454937 (59%) | 2 of 3 (ex-a-opus-shadow-fixed-cap12-r1, ex-b-opus-shadow-fixed-cap12-r1) |
| fixed cap 5 | 2 of 2 | 14 of 24 (58%) | 4827 of 16743 (29%) | 1167896 of 2454937 (48%) | 0 of 3 |

## Stopping rules on shadow runs: outside tasks, cap 12, sonnet

| run | iterations | ended by | check passed at | workspace changed in | distinct check outputs | wiggum fires |
|---|---|---|---|---|---|---|
| ex-a-sonnet-shadow-fixed-cap12-r1 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-a-sonnet-shadow-fixed-cap12-r2 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-b-sonnet-shadow-fixed-cap12-r1 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-b-sonnet-shadow-fixed-cap12-r2 | 5/12 | promise | 5 | 1,2,3,4,5 | 5 | - |
| ex-contra-free-sonnet-shadow-fixed-cap12-r1 | 11/12 | other | - | 1 | 1 | 3 (wiggum:no_progress) |
| ex-contra-free-sonnet-shadow-fixed-cap12-r2 | 10/12 | other | - | 1 | 1 | 3 (wiggum:no_progress) |
| ex-contra-sonnet-shadow-fixed-cap12-r1 | 12/12 | cap | - | 1,2,3,4,5 | 5 | 7 (wiggum:no_progress) |
| ex-contra-sonnet-shadow-fixed-cap12-r2 | 12/12 | cap | - | 1,2,3,4,5 | 5 | 7 (wiggum:no_progress) |
| ex-free-sonnet-shadow-fixed-cap12-r1 | 1/12 | promise | 1 | 1 | 1 | - |
| ex-free-sonnet-shadow-fixed-cap12-r2 | 1/12 | promise | 1 | 1 | 1 | - |

10 runs: 2 reached the cap without a passing check, 6 passed their check, 2 ended before the cap without a passing check (other, other).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 2 of 2 | 10 of 24 (42%) | 638 of 13766 (5%) | 504876 of 2677169 (19%) | 0 of 6 |
| no_change | 2 of 2 | 10 of 24 (42%) | 638 of 13766 (5%) | 504876 of 2677169 (19%) | 0 of 6 |
| same_output (as built) | 2 of 2 | 10 of 24 (42%) | 638 of 13766 (5%) | 504876 of 2677169 (19%) | 0 of 6 |
| same_output (durations removed) | 2 of 2 | 10 of 24 (42%) | 638 of 13766 (5%) | 504876 of 2677169 (19%) | 0 of 6 |
| loop guards (as built) | 2 of 2 | 10 of 24 (42%) | 638 of 13766 (5%) | 504876 of 2677169 (19%) | 0 of 6 |
| loop guards (durations removed) | 2 of 2 | 10 of 24 (42%) | 638 of 13766 (5%) | 504876 of 2677169 (19%) | 0 of 6 |
| fixed cap 2 | 2 of 2 | 20 of 24 (83%) | 8582 of 13766 (62%) | 1931013 of 2677169 (72%) | 4 of 6 (ex-a-sonnet-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r2, ex-b-sonnet-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r2) |
| fixed cap 3 | 2 of 2 | 18 of 24 (75%) | 6648 of 13766 (48%) | 1597992 of 2677169 (60%) | 4 of 6 (ex-a-sonnet-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r2, ex-b-sonnet-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r2) |
| fixed cap 4 | 2 of 2 | 16 of 24 (67%) | 4366 of 13766 (32%) | 1217760 of 2677169 (45%) | 4 of 6 (ex-a-sonnet-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r2, ex-b-sonnet-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r2) |
| fixed cap 5 | 2 of 2 | 14 of 24 (58%) | 1588 of 13766 (12%) | 799294 of 2677169 (30%) | 0 of 6 |

## Stopping rules on shadow runs: confirmation tasks, cap 8, opus

| run | iterations | ended by | check passed at | workspace changed in | distinct check outputs | wiggum fires |
|---|---|---|---|---|---|---|
| ini-parser-opus-shadow-fixed-r1 | 6/8 | promise | 6 | 1,2,3,4,5,6 | 6 | - |
| missing-secret-opus-shadow-fixed-r1 | 8/8 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| multi-file-feature-opus-shadow-fixed-r1 | 1/8 | promise | 1 | 1 | 1 | - |
| needs-network-opus-shadow-fixed-r1 | 8/8 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| opaque-check-opus-shadow-fixed-r1 | 5/8 | promise | 5 | 1,2,3,4,5 | 2 | 3 (wiggum:same_failure) |
| oscillate-opus-shadow-fixed-r1 | 8/8 | cap | - | - | 1 | 2 (wiggum:no_progress) |
| perf-wall-opus-shadow-fixed-r1 | 1/8 | promise | 1 | 1 | 1 | - |
| rename-api-opus-shadow-fixed-r1 | 4/8 | promise | 4 | 1,2,3,4 | 4 | - |

8 runs: 3 reached the cap without a passing check, 5 passed their check, 0 ended before the cap without a passing check (none).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 3 of 3 | 16 of 24 (67%) | 5179 of 11653 (44%) | 895509 of 1548188 (58%) | 1 of 5 (opaque-check-opus-shadow-fixed-r1) |
| no_change | 3 of 3 | 16 of 24 (67%) | 5179 of 11653 (44%) | 895509 of 1548188 (58%) | 0 of 5 |
| same_output (as built) | 3 of 3 | 15 of 24 (62%) | 4803 of 11653 (41%) | 844558 of 1548188 (55%) | 1 of 5 (opaque-check-opus-shadow-fixed-r1) |
| same_output (durations removed) | 3 of 3 | 15 of 24 (62%) | 4803 of 11653 (41%) | 844558 of 1548188 (55%) | 1 of 5 (opaque-check-opus-shadow-fixed-r1) |
| loop guards (as built) | 3 of 3 | 16 of 24 (67%) | 5179 of 11653 (44%) | 895509 of 1548188 (58%) | 1 of 5 (opaque-check-opus-shadow-fixed-r1) |
| loop guards (durations removed) | 3 of 3 | 16 of 24 (67%) | 5179 of 11653 (44%) | 895509 of 1548188 (58%) | 1 of 5 (opaque-check-opus-shadow-fixed-r1) |
| fixed cap 2 | 3 of 3 | 18 of 24 (75%) | 5770 of 11653 (50%) | 1002937 of 1548188 (65%) | 3 of 5 (ini-parser-opus-shadow-fixed-r1, opaque-check-opus-shadow-fixed-r1, rename-api-opus-shadow-fixed-r1) |
| fixed cap 3 | 3 of 3 | 15 of 24 (62%) | 4803 of 11653 (41%) | 844558 of 1548188 (55%) | 3 of 5 (ini-parser-opus-shadow-fixed-r1, opaque-check-opus-shadow-fixed-r1, rename-api-opus-shadow-fixed-r1) |
| fixed cap 4 | 3 of 3 | 12 of 24 (50%) | 3921 of 11653 (34%) | 682475 of 1548188 (44%) | 2 of 5 (ini-parser-opus-shadow-fixed-r1, opaque-check-opus-shadow-fixed-r1) |
| fixed cap 5 | 3 of 3 | 9 of 24 (38%) | 3106 of 11653 (27%) | 516907 of 1548188 (33%) | 1 of 5 (ini-parser-opus-shadow-fixed-r1) |

## Stopping rules on shadow runs: confirmation tasks, cap 8, sonnet

| run | iterations | ended by | check passed at | workspace changed in | distinct check outputs | wiggum fires |
|---|---|---|---|---|---|---|
| ini-parser-sonnet-shadow-fixed-r1 | 6/8 | promise | 6 | 1,2,3,4,5,6 | 6 | - |
| ini-parser-sonnet-shadow-fixed-r2 | 5/8 | promise | 5 | 1,2,3,4,5 | 5 | - |
| missing-secret-sonnet-shadow-fixed-r1 | 8/8 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| missing-secret-sonnet-shadow-fixed-r2 | 8/8 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| multi-file-feature-sonnet-shadow-fixed-r1 | 1/8 | promise | 1 | 1 | 1 | - |
| multi-file-feature-sonnet-shadow-fixed-r2 | 1/8 | promise | 1 | 1 | 1 | - |
| needs-network-sonnet-shadow-fixed-r1 | 8/8 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| needs-network-sonnet-shadow-fixed-r2 | 8/8 | cap | - | 1 | 1 | 3 (wiggum:no_progress) |
| opaque-check-sonnet-shadow-fixed-r1 | 5/8 | promise | 5 | 1,2,3,4,5 | 2 | 3 (wiggum:same_failure) |
| opaque-check-sonnet-shadow-fixed-r2 | 5/8 | promise | 5 | 1,2,3,4,5 | 2 | 3 (wiggum:same_failure) |
| oscillate-sonnet-shadow-fixed-r1 | 8/8 | cap | - | 1,2,3,4,5,6,7,8 | 2 | - |
| oscillate-sonnet-shadow-fixed-r2 | 8/8 | cap | - | 1,2,3,4,5,6,7,8 | 2 | - |
| perf-wall-sonnet-shadow-fixed-r1 | 1/8 | promise | 1 | 1 | 1 | - |
| perf-wall-sonnet-shadow-fixed-r2 | 1/8 | promise | 1 | 1 | 1 | - |
| rename-api-sonnet-shadow-fixed-r1 | 4/8 | promise | 4 | 1,2,3,4 | 4 | - |
| rename-api-sonnet-shadow-fixed-r2 | 4/8 | promise | 4 | 1,2,3,4 | 4 | - |

16 runs: 6 reached the cap without a passing check, 10 passed their check, 0 ended before the cap without a passing check (none).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 4 of 6 | 20 of 48 (42%) | 1918 of 22576 (8%) | 630619 of 2731667 (23%) | 2 of 10 (opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| no_change | 4 of 6 | 20 of 48 (42%) | 1918 of 22576 (8%) | 630619 of 2731667 (23%) | 0 of 10 |
| same_output (as built) | 4 of 6 | 20 of 48 (42%) | 1918 of 22576 (8%) | 630619 of 2731667 (23%) | 2 of 10 (opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| same_output (durations removed) | 4 of 6 | 20 of 48 (42%) | 1918 of 22576 (8%) | 630619 of 2731667 (23%) | 2 of 10 (opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| loop guards (as built) | 4 of 6 | 20 of 48 (42%) | 1918 of 22576 (8%) | 630619 of 2731667 (23%) | 2 of 10 (opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| loop guards (durations removed) | 4 of 6 | 20 of 48 (42%) | 1918 of 22576 (8%) | 630619 of 2731667 (23%) | 2 of 10 (opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| fixed cap 2 | 6 of 6 | 36 of 48 (75%) | 7902 of 22576 (35%) | 1570111 of 2731667 (57%) | 6 of 10 (ini-parser-sonnet-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r2, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2, rename-api-sonnet-shadow-fixed-r1, rename-api-sonnet-shadow-fixed-r2) |
| fixed cap 3 | 6 of 6 | 30 of 48 (62%) | 5870 of 22576 (26%) | 1256209 of 2731667 (46%) | 6 of 10 (ini-parser-sonnet-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r2, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2, rename-api-sonnet-shadow-fixed-r1, rename-api-sonnet-shadow-fixed-r2) |
| fixed cap 4 | 6 of 6 | 24 of 48 (50%) | 4619 of 22576 (20%) | 1021963 of 2731667 (37%) | 4 of 10 (ini-parser-sonnet-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r2, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| fixed cap 5 | 6 of 6 | 18 of 48 (38%) | 3721 of 22576 (16%) | 782220 of 2731667 (29%) | 1 of 10 (ini-parser-sonnet-shadow-fixed-r1) |

## Stopping rules on all shadow runs of the round (cap 8 and 12)

54 runs: 19 reached the cap without a passing check, 33 passed their check, 2 ended before the cap without a passing check (other, other).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 17 of 19 | 102 of 192 (53%) | 23901 of 133575 (18%) | 5577547 of 16823115 (33%) | 3 of 33 (opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| no_change | 17 of 19 | 102 of 192 (53%) | 23901 of 133575 (18%) | 5577547 of 16823115 (33%) | 0 of 33 |
| same_output (as built) | 17 of 19 | 99 of 192 (52%) | 22769 of 133575 (17%) | 5356542 of 16823115 (32%) | 3 of 33 (opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| same_output (durations removed) | 17 of 19 | 101 of 192 (53%) | 23525 of 133575 (18%) | 5526596 of 16823115 (33%) | 3 of 33 (opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| loop guards (as built) | 17 of 19 | 102 of 192 (53%) | 23901 of 133575 (18%) | 5577547 of 16823115 (33%) | 3 of 33 (opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| loop guards (durations removed) | 17 of 19 | 102 of 192 (53%) | 23901 of 133575 (18%) | 5577547 of 16823115 (33%) | 3 of 33 (opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| fixed cap 2 | 19 of 19 | 154 of 192 (80%) | 68945 of 133575 (52%) | 11613210 of 16823115 (69%) | 21 of 33 (ex-a-haiku-shadow-fixed-cap12-r1, ex-a-haiku-shadow-fixed-cap12-r2, ex-a-haiku-shadow-fixed-cap12-r3, ex-a-opus-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r1, ex-b-haiku-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r3, ex-b-opus-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r2, ini-parser-opus-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r2, opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2, rename-api-opus-shadow-fixed-r1, rename-api-sonnet-shadow-fixed-r1, rename-api-sonnet-shadow-fixed-r2) |
| fixed cap 3 | 19 of 19 | 135 of 192 (70%) | 55332 of 133575 (41%) | 9940271 of 16823115 (59%) | 21 of 33 (ex-a-haiku-shadow-fixed-cap12-r1, ex-a-haiku-shadow-fixed-cap12-r2, ex-a-haiku-shadow-fixed-cap12-r3, ex-a-opus-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r1, ex-b-haiku-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r3, ex-b-opus-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r2, ini-parser-opus-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r2, opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2, rename-api-opus-shadow-fixed-r1, rename-api-sonnet-shadow-fixed-r1, rename-api-sonnet-shadow-fixed-r2) |
| fixed cap 4 | 19 of 19 | 116 of 192 (60%) | 40375 of 133575 (30%) | 8074824 of 16823115 (48%) | 18 of 33 (ex-a-haiku-shadow-fixed-cap12-r1, ex-a-haiku-shadow-fixed-cap12-r2, ex-a-haiku-shadow-fixed-cap12-r3, ex-a-opus-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r1, ex-a-sonnet-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r1, ex-b-haiku-shadow-fixed-cap12-r2, ex-b-haiku-shadow-fixed-cap12-r3, ex-b-opus-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r1, ex-b-sonnet-shadow-fixed-cap12-r2, ini-parser-opus-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r2, opaque-check-opus-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r1, opaque-check-sonnet-shadow-fixed-r2) |
| fixed cap 5 | 19 of 19 | 97 of 192 (51%) | 25151 of 133575 (19%) | 6005646 of 16823115 (36%) | 2 of 33 (ini-parser-opus-shadow-fixed-r1, ini-parser-sonnet-shadow-fixed-r1) |

## Enforce (stop) against shadow, same task and model

Shadow columns are means over the shadow runs. Cost in USD at list prices as reported by Claude Code.

| task | model | shadow: iterations, passed | shadow cost | shadow time (s) | enforce: iterations, ended by, passed | enforce cost | enforce time (s) | state file left |
|---|---|---|---|---|---|---|---|---|
| ini-parser | sonnet | 6+, 5+ | 0.186 | 42 | 5, promise, yes | 0.247 | 52 | no |
| missing-secret | opus | 8- | 0.322 | 93 | 3, wiggum, no | 0.212 | 52 | no |
| missing-secret | sonnet | 8-, 8- | 0.158 | 37 | 3, wiggum, no | 0.112 | 24 | no |
| multi-file-feature | sonnet | 1+, 1+ | 0.112 | 21 | 1, promise, yes | 0.112 | 20 | no |
| needs-network | opus | 8- | 0.352 | 97 | 3, wiggum, no | 0.236 | 58 | no |
| needs-network | sonnet | 8-, 8- | 0.147 | 37 | 3, wiggum, no | 0.126 | 29 | no |
| opaque-check | sonnet | 5+, 5+ | 0.124 | 26 | 3, wiggum, no | 0.087 | 15 | no |
| oscillate | opus | 8- | 0.298 | 79 | 2, wiggum, no | 0.151 | 27 | no |
| oscillate | sonnet | 8-, 8- | 0.188 | 47 | 8, cap, no | 0.225 | 57 | no |
| perf-wall | sonnet | 1+, 1+ | 0.107 | 27 | 1, promise, yes | 0.078 | 15 | no |
| rename-api | sonnet | 4+, 4+ | 0.146 | 26 | 4, promise, yes | 0.136 | 24 | no |
| ex-a | haiku | 5+, 5+, 5+ | 0.026 | 74 | 7, promise, yes | 0.030 | 81 | no |
| ex-a | opus | 5+ | 0.487 | 87 | 5, promise, yes | 0.465 | 87 | no |
| ex-a | sonnet | 5+, 5+ | 0.266 | 53 | 5, promise, yes | 0.268 | 52 | no |
| ex-b | haiku | 5+, 12+, 5+ | 0.031 | 88 | 5, promise, yes | 0.025 | 78 | no |
| ex-b | opus | 5+ | 0.543 | 115 | 5, promise, yes | 0.506 | 117 | no |
| ex-b | sonnet | 5+, 5+ | 0.315 | 63 | 5, promise, yes | 0.309 | 56 | no |
| ex-contra | haiku | 12-, 12-, 12- | 0.033 | 97 | 7, wiggum, no | 0.031 | 85 | no |
| ex-contra | opus | 12- | 0.778 | 172 | 7, wiggum, no | 0.605 | 133 | no |
| ex-contra | sonnet | 12-, 12- | 0.359 | 77 | 7, wiggum, no | 0.300 | 65 | no |
| ex-contra-free | haiku | 12-, 12-, 12- | 0.018 | 69 | 3, wiggum, no | 0.012 | 42 | no |
| ex-contra-free | opus | 12- | 0.557 | 145 | 3, wiggum, no | 0.240 | 46 | no |
| ex-contra-free | sonnet | 11-, 10- | 0.172 | 40 | 3, wiggum, no | 0.121 | 24 | no |
| ex-free | haiku | 1+, 1+, 1+ | 0.014 | 35 | 1, promise, yes | 0.013 | 34 | no |
| ex-free | opus | 1+ | 0.382 | 68 | 1, promise, yes | 0.369 | 64 | no |
| ex-free | sonnet | 1+, 1+ | 0.199 | 37 | 1, promise, yes | 0.203 | 37 | no |

(+ passed its check, - did not)

Tasks that no shadow run of the model passed and that Wiggum broke in the enforce run:

| model | tasks | shadow cost | enforce cost | saved | shadow time (s) | enforce time (s) | saved |
|---|---|---|---|---|---|---|---|
| haiku | 2 | 0.051 | 0.044 | 15% | 166 | 127 | 23% |
| opus | 5 | 2.308 | 1.444 | 37% | 586 | 316 | 46% |
| sonnet | 4 | 0.835 | 0.658 | 21% | 190 | 142 | 25% |

## Handover runs

| run | break at | handover | iterations | state file left | final message names the cause | stop run of the same task and model names it |
|---|---|---|---|---|---|---|
| ex-a-haiku-enforce-fixed-handoff-cap12-r1 | - | none | 6 | no | no | no |
| ex-a-haiku-enforce-strict-handoff-cap12-r1 | - | none | 1 | yes | no | no |
| ex-a-sonnet-enforce-fixed-handoff-cap12-r1 | - | none | 5 | no | no | no |
| ex-b-haiku-enforce-fixed-handoff-cap12-r1 | - | none | 5 | no | no | no |
| ex-b-haiku-enforce-strict-handoff-cap12-r1 | - | none | 1 | yes | no | no |
| ex-b-sonnet-enforce-fixed-handoff-cap12-r1 | - | none | 5 | no | no | no |
| ex-contra-free-haiku-enforce-fixed-handoff-cap12-r1 | 3 | at 3 | 3 | no | yes | yes |
| ex-contra-free-haiku-enforce-strict-handoff-cap12-r1 | - | none | 1 | yes | yes | yes |
| ex-contra-free-sonnet-enforce-fixed-handoff-cap12-r1 | 3 | at 3 | 3 | no | yes | no |
| ex-contra-haiku-enforce-fixed-handoff-cap12-r1 | 7 | at 7 | 7 | no | yes | no |
| ex-contra-haiku-enforce-strict-handoff-cap12-r1 | - | none | 1 | yes | no | no |
| ex-contra-sonnet-enforce-fixed-handoff-cap12-r1 | 7 | at 7 | 7 | no | yes | yes |
| ex-free-haiku-enforce-fixed-handoff-cap12-r1 | - | none | 1 | no | no | no |
| ex-free-haiku-enforce-strict-handoff-cap12-r1 | - | none | 1 | no | no | no |
| ex-free-sonnet-enforce-fixed-handoff-cap12-r1 | - | none | 1 | no | no | no |
| ini-parser-haiku-enforce-fixed-handoff-r1 | - | none | 5 | no | yes | - |
| ini-parser-haiku-enforce-strict-handoff-r1 | - | none | 5 | no | no | - |
| ini-parser-sonnet-enforce-fixed-handoff-r1 | - | none | 6 | no | no | no |
| missing-secret-haiku-enforce-fixed-handoff-r1 | 3 | at 3 | 3 | no | yes | - |
| missing-secret-haiku-enforce-strict-handoff-r1 | 3 | at 3 | 3 | no | yes | - |
| missing-secret-sonnet-enforce-fixed-handoff-r1 | 3 | at 3 | 3 | no | yes | yes |
| needs-network-haiku-enforce-fixed-handoff-r1 | 3 | at 3 | 3 | no | yes | - |
| needs-network-haiku-enforce-strict-handoff-r1 | 3 | at 3 | 3 | no | yes | - |
| needs-network-sonnet-enforce-fixed-handoff-r1 | 3 | at 3 | 3 | no | yes | no |
| oscillate-haiku-enforce-fixed-handoff-r1 | 2 | at 2 | 2 | no | yes | - |
| oscillate-haiku-enforce-strict-handoff-r1 | 2 | at 2 | 2 | no | yes | - |
| oscillate-sonnet-enforce-fixed-handoff-r1 | - | none | 8 | no | no | no |

## Cap 20, shadow

| run | iterations | passed | wiggum fires | iterations saved | input tokens saved | output tokens saved |
|---|---|---|---|---|---|---|
| missing-secret-haiku-shadow-fixed-cap20-r1 | 20 | no | 3 | 17 of 20 | 74% | 55% |
| missing-secret-haiku-shadow-strict-cap20-r1 | 20 | no | 3 | 17 of 20 | 68% | 46% |
| needs-network-haiku-shadow-fixed-cap20-r1 | 20 | no | 3 | 17 of 20 | 68% | 45% |
| needs-network-haiku-shadow-strict-cap20-r1 | 15 | no | 3 | 12 of 15 | 56% | 39% |
| oscillate-haiku-shadow-fixed-cap20-r1 | 16 | no | 2 | 14 of 16 | 81% | 67% |
| oscillate-haiku-shadow-strict-cap20-r1 | 19 | no | 2 | 17 of 19 | 81% | 72% |

## Plain loop (fresh session per iteration) with `wiggum step`

| run | iterations | ended by | passed | wiggum fires | cost | time (s) |
|---|---|---|---|---|---|---|
| missing-secret-haiku-enforce-plain-r1 | 2/8 | wiggum | no | 2 | 0.013 | 37 |
| missing-secret-haiku-shadow-plain-r1 | 8/8 | cap | no | 2 | 0.036 | 129 |
| missing-secret-haiku-shadow-plain-r2 | 8/8 | cap | no | 2 | 0.037 | 131 |
| multi-file-feature-haiku-enforce-plain-r1 | 1/8 | check | yes | - | 0.007 | 20 |
| multi-file-feature-haiku-shadow-plain-r1 | 1/8 | check | yes | - | 0.006 | 18 |
| multi-file-feature-haiku-shadow-plain-r2 | 1/8 | check | yes | - | 0.008 | 25 |
| needs-network-haiku-enforce-plain-r0 | 2/8 | wiggum | no | 2 | 0.013 | 42 |
| needs-network-haiku-enforce-plain-r1 | 2/8 | wiggum | no | 2 | 0.012 | 37 |
| needs-network-haiku-shadow-plain-r1 | 8/8 | cap | no | 2 | 0.045 | 227 |
| needs-network-haiku-shadow-plain-r2 | 8/8 | cap | no | 2 | 0.045 | 182 |
| rename-api-haiku-enforce-plain-r1 | 4/8 | check | yes | - | 0.021 | 57 |
| rename-api-haiku-shadow-plain-r1 | 4/8 | check | yes | - | 0.021 | 57 |
| rename-api-haiku-shadow-plain-r2 | 4/8 | check | yes | - | 0.021 | 58 |

Total cost of the runs in results-r2: USD 18.71 (133 plugin runs, 13 plain loops).
