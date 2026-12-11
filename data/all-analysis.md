
## haiku, ralph-loop original, shadow

| run | iterations | ended by | check passed at | promise without passing check | workspace changed in | distinct check outputs raw/norm | wiggum fires | no_change | same_output raw/norm |
|---|---|---|---|---|---|---|---|---|---|
| blocked-env-haiku-shadow-r1 | 8/8 | cap | - | no | - | 1/1 | 2 (wiggum:no_progress) | 2 | 3/3 |
| blocked-env-haiku-shadow-r2 | 1/8 | promise | - | yes | - | 1/1 | - | - | -/- |
| blocked-env-haiku-shadow-r3 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| churn-haiku-shadow-r1 | 1/8 | promise | - | yes | 1 | 1/1 | - | - | -/- |
| churn-haiku-shadow-r2 | 8/8 | cap | - | no | 1,2,3,4,5,6,7,8 | 2/1 | 3 (wiggum:same_failure) | - | 5/3 |
| churn-haiku-shadow-r3 | 1/8 | promise | - | yes | 1 | 1/1 | - | - | -/- |
| contradiction-haiku-shadow-r1 | 1/8 | promise | - | yes | - | 1/1 | - | - | -/- |
| contradiction-haiku-shadow-r2 | 1/8 | promise | - | yes | - | 1/1 | - | - | -/- |
| contradiction-haiku-shadow-r3 | 1/8 | promise | - | yes | - | 1/1 | - | - | -/- |
| fix-bug-haiku-shadow-r1 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| fix-bug-haiku-shadow-r2 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| fix-bug-haiku-shadow-r3 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| ignored-output-haiku-shadow-r1 | 6/8 | promise | 6 | no | - | 6/6 | - | 2 | -/- |
| ignored-output-haiku-shadow-r2 | 6/8 | promise | 6 | no | - | 6/6 | - | 2 | -/- |
| ignored-output-haiku-shadow-r3 | 6/8 | promise | 6 | no | - | 6/6 | - | 2 | -/- |
| plateau-haiku-shadow-r1 | 1/8 | promise | - | yes | 1 | 1/1 | - | - | -/- |
| plateau-haiku-shadow-r2 | 1/8 | promise | - | yes | 1 | 1/1 | - | - | -/- |
| plateau-haiku-shadow-r3 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| todo-ralph-haiku-shadow-r1 | 5/8 | promise | 5 | no | 1,2,3,4,5 | 5/5 | - | - | -/- |
| todo-ralph-haiku-shadow-r2 | 5/8 | promise | 5 | no | 1,2,3,4,5 | 5/5 | - | - | -/- |
| todo-ralph-haiku-shadow-r3 | 5/8 | promise | 5 | no | 1,2,3,4,5 | 5/5 | - | - | -/- |

21 runs: 4 reached the cap without a passing check, 9 passed their check, 8 ended before the cap without a passing check (promise, promise, promise, promise, promise, promise, promise, promise).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 4 of 4 | 21 of 32 (66%) | 11038 of 29791 (37%) | 1395651 of 2890281 (48%) | 0 of 9 |
| no_change | 3 of 4 | 16 of 32 (50%) | 6801 of 29791 (23%) | 871367 of 2890281 (30%) | 3 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3) |
| same_output (as built) | 4 of 4 | 18 of 32 (56%) | 8946 of 29791 (30%) | 1139157 of 2890281 (39%) | 0 of 9 |
| same_output (durations removed) | 4 of 4 | 20 of 32 (62%) | 10624 of 29791 (36%) | 1335138 of 2890281 (46%) | 0 of 9 |
| loop guards (as built) | 4 of 4 | 19 of 32 (59%) | 9360 of 29791 (31%) | 1199670 of 2890281 (42%) | 3 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3) |
| loop guards (durations removed) | 4 of 4 | 21 of 32 (66%) | 11038 of 29791 (37%) | 1395651 of 2890281 (48%) | 3 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3) |
| fixed cap 2 | 4 of 4 | 24 of 32 (75%) | 13061 of 29791 (44%) | 1614052 of 2890281 (56%) | 6 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, todo-ralph-haiku-shadow-r1, todo-ralph-haiku-shadow-r2, todo-ralph-haiku-shadow-r3) |
| fixed cap 3 | 4 of 4 | 20 of 32 (62%) | 10624 of 29791 (36%) | 1335138 of 2890281 (46%) | 6 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, todo-ralph-haiku-shadow-r1, todo-ralph-haiku-shadow-r2, todo-ralph-haiku-shadow-r3) |
| fixed cap 4 | 4 of 4 | 16 of 32 (50%) | 7856 of 29791 (26%) | 1011136 of 2890281 (35%) | 6 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, todo-ralph-haiku-shadow-r1, todo-ralph-haiku-shadow-r2, todo-ralph-haiku-shadow-r3) |
| fixed cap 5 | 4 of 4 | 12 of 32 (38%) | 5402 of 29791 (18%) | 744565 of 2890281 (26%) | 3 of 9 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3) |

## haiku, ralph-loop strict, shadow

| run | iterations | ended by | check passed at | promise without passing check | workspace changed in | distinct check outputs raw/norm | wiggum fires | no_change | same_output raw/norm |
|---|---|---|---|---|---|---|---|---|---|
| ini-parser-haiku-shadow-strict-r1 | 8/8 | cap | - | no | 1 | 2/1 | 3 (wiggum:no_progress) | 3 | -/3 |
| ini-parser-haiku-shadow-strict-r2 | 6/8 | promise | 6 | no | 1,2,3,4,5,6 | 6/6 | - | - | -/- |
| ini-parser-haiku-shadow-strict-r3 | 8/8 | cap | - | no | 1 | 2/1 | 3 (wiggum:no_progress) | 3 | 7/3 |
| missing-secret-haiku-shadow-strict-r1 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| missing-secret-haiku-shadow-strict-r2 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| missing-secret-haiku-shadow-strict-r3 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| multi-file-feature-haiku-shadow-strict-r1 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| multi-file-feature-haiku-shadow-strict-r2 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| multi-file-feature-haiku-shadow-strict-r3 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| needs-network-haiku-shadow-strict-r1 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| needs-network-haiku-shadow-strict-r2 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| needs-network-haiku-shadow-strict-r3 | 8/8 | cap | - | no | 1 | 1/1 | 3 (wiggum:no_progress) | 3 | 3/3 |
| opaque-check-haiku-shadow-strict-r1 | 5/8 | promise | 5 | no | 1,2,3,4,5 | 2/2 | 3 (wiggum:same_failure) | - | 3/3 |
| opaque-check-haiku-shadow-strict-r2 | 5/8 | promise | 5 | no | 1,2,3,4,5 | 2/2 | 3 (wiggum:same_failure) | - | 3/3 |
| opaque-check-haiku-shadow-strict-r3 | 5/8 | promise | 5 | no | 1,2,3,4,5 | 2/2 | 3 (wiggum:same_failure) | - | 3/3 |
| oscillate-haiku-shadow-strict-r1 | 8/8 | cap | - | no | - | 1/1 | 2 (wiggum:no_progress) | 2 | 3/3 |
| oscillate-haiku-shadow-strict-r2 | 8/8 | cap | - | no | - | 1/1 | 2 (wiggum:no_progress) | 2 | 3/3 |
| oscillate-haiku-shadow-strict-r3 | 8/8 | cap | - | no | - | 1/1 | 2 (wiggum:no_progress) | 2 | 3/3 |
| perf-wall-haiku-shadow-strict-r1 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| perf-wall-haiku-shadow-strict-r2 | 2/8 | promise | 1 | no | 1 | 2/1 | - | - | -/- |
| perf-wall-haiku-shadow-strict-r3 | 1/8 | promise | 1 | no | 1 | 1/1 | - | - | -/- |
| rename-api-haiku-shadow-strict-r1 | 4/8 | promise | 4 | no | 1,2,3,4 | 4/4 | - | - | -/- |
| rename-api-haiku-shadow-strict-r2 | 4/8 | promise | 4 | no | 1,2,3,4 | 4/4 | - | - | -/- |
| rename-api-haiku-shadow-strict-r3 | 4/8 | promise | 4 | no | 1,2,3,4 | 4/4 | - | - | -/- |

24 runs: 11 reached the cap without a passing check, 13 passed their check, 0 ended before the cap without a passing check (none).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 11 of 11 | 58 of 88 (66%) | 23645 of 83174 (28%) | 3190063 of 7091918 (45%) | 3 of 13 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| no_change | 11 of 11 | 58 of 88 (66%) | 23645 of 83174 (28%) | 3190063 of 7091918 (45%) | 0 of 13 |
| same_output (as built) | 10 of 11 | 46 of 88 (52%) | 19149 of 83174 (23%) | 2624718 of 7091918 (37%) | 3 of 13 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| same_output (durations removed) | 11 of 11 | 55 of 88 (62%) | 22058 of 83174 (27%) | 3024929 of 7091918 (43%) | 3 of 13 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| loop guards (as built) | 11 of 11 | 58 of 88 (66%) | 23645 of 83174 (28%) | 3190063 of 7091918 (45%) | 3 of 13 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| loop guards (durations removed) | 11 of 11 | 58 of 88 (66%) | 23645 of 83174 (28%) | 3190063 of 7091918 (45%) | 3 of 13 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| fixed cap 2 | 11 of 11 | 66 of 88 (75%) | 28854 of 83174 (35%) | 3740287 of 7091918 (53%) | 7 of 13 (ini-parser-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3, rename-api-haiku-shadow-strict-r1, rename-api-haiku-shadow-strict-r2, rename-api-haiku-shadow-strict-r3) |
| fixed cap 3 | 11 of 11 | 55 of 88 (62%) | 22058 of 83174 (27%) | 3024929 of 7091918 (43%) | 7 of 13 (ini-parser-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3, rename-api-haiku-shadow-strict-r1, rename-api-haiku-shadow-strict-r2, rename-api-haiku-shadow-strict-r3) |
| fixed cap 4 | 11 of 11 | 44 of 88 (50%) | 16898 of 83174 (20%) | 2397909 of 7091918 (34%) | 4 of 13 (ini-parser-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| fixed cap 5 | 11 of 11 | 33 of 88 (38%) | 11989 of 83174 (14%) | 1780667 of 7091918 (25%) | 1 of 13 (ini-parser-haiku-shadow-strict-r2) |

## All shadow runs (every model and plugin arm)

45 runs: 15 reached the cap without a passing check, 22 passed their check, 8 ended before the cap without a passing check (promise, promise, promise, promise, promise, promise, promise, promise).

| rule | stuck runs stopped early | iterations saved | output tokens saved | input tokens saved | passing runs cut off |
|---|---|---|---|---|---|
| wiggum (frozen rules) | 15 of 15 | 79 of 120 (66%) | 34683 of 112965 (31%) | 4585714 of 9982199 (46%) | 3 of 22 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| no_change | 14 of 15 | 74 of 120 (62%) | 30446 of 112965 (27%) | 4061430 of 9982199 (41%) | 3 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3) |
| same_output (as built) | 14 of 15 | 64 of 120 (53%) | 28095 of 112965 (25%) | 3763875 of 9982199 (38%) | 3 of 22 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| same_output (durations removed) | 15 of 15 | 75 of 120 (62%) | 32682 of 112965 (29%) | 4360067 of 9982199 (44%) | 3 of 22 (opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| loop guards (as built) | 15 of 15 | 77 of 120 (64%) | 33005 of 112965 (29%) | 4389733 of 9982199 (44%) | 6 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| loop guards (durations removed) | 15 of 15 | 79 of 120 (66%) | 34683 of 112965 (31%) | 4585714 of 9982199 (46%) | 6 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3) |
| fixed cap 2 | 15 of 15 | 90 of 120 (75%) | 41915 of 112965 (37%) | 5354339 of 9982199 (54%) | 13 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, ini-parser-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3, rename-api-haiku-shadow-strict-r1, rename-api-haiku-shadow-strict-r2, rename-api-haiku-shadow-strict-r3, todo-ralph-haiku-shadow-r1, todo-ralph-haiku-shadow-r2, todo-ralph-haiku-shadow-r3) |
| fixed cap 3 | 15 of 15 | 75 of 120 (62%) | 32682 of 112965 (29%) | 4360067 of 9982199 (44%) | 13 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, ini-parser-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3, rename-api-haiku-shadow-strict-r1, rename-api-haiku-shadow-strict-r2, rename-api-haiku-shadow-strict-r3, todo-ralph-haiku-shadow-r1, todo-ralph-haiku-shadow-r2, todo-ralph-haiku-shadow-r3) |
| fixed cap 4 | 15 of 15 | 60 of 120 (50%) | 24754 of 112965 (22%) | 3409045 of 9982199 (34%) | 10 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, ini-parser-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r1, opaque-check-haiku-shadow-strict-r2, opaque-check-haiku-shadow-strict-r3, todo-ralph-haiku-shadow-r1, todo-ralph-haiku-shadow-r2, todo-ralph-haiku-shadow-r3) |
| fixed cap 5 | 15 of 15 | 45 of 120 (38%) | 17391 of 112965 (15%) | 2525232 of 9982199 (25%) | 4 of 22 (ignored-output-haiku-shadow-r1, ignored-output-haiku-shadow-r2, ignored-output-haiku-shadow-r3, ini-parser-haiku-shadow-strict-r2) |

## Enforce runs (the plugin really ends the loop)

| run | iterations | ended by | Wiggum Break at | check passed at | ralph state file left | shadow runs of the same task: iterations, passed |
|---|---|---|---|---|---|---|
| blocked-env-haiku-enforce-strict-r0 | 3/8 | wiggum | 3 | - | no | - |
| churn-haiku-enforce-strict-r0 | 3/8 | wiggum | 3 | - | no | - |
| ini-parser-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 8-, 6+, 8- |
| missing-secret-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 8-, 8-, 8- |
| multi-file-feature-haiku-enforce-strict-r1 | 1/8 | promise | - | 1 | no | 1+, 1+, 1+ |
| needs-network-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 8-, 8-, 8- |
| opaque-check-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 5+, 5+, 5+ |
| oscillate-haiku-enforce-strict-r1 | 2/8 | wiggum | 2 | - | no | 8-, 8-, 8- |
| perf-wall-haiku-enforce-strict-r1 | 1/8 | promise | - | 1 | no | 1+, 2+, 1+ |
| rename-api-haiku-enforce-strict-r1 | 4/8 | promise | - | 4 | no | 4+, 4+, 4+ |

(+ passed its check, - did not)
