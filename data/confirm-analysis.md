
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

## Enforce runs (the plugin really ends the loop)

| run | iterations | ended by | Wiggum Break at | check passed at | ralph state file left | shadow runs of the same task: iterations, passed |
|---|---|---|---|---|---|---|
| ini-parser-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 8-, 6+, 8- |
| missing-secret-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 8-, 8-, 8- |
| multi-file-feature-haiku-enforce-strict-r1 | 1/8 | promise | - | 1 | no | 1+, 1+, 1+ |
| needs-network-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 8-, 8-, 8- |
| opaque-check-haiku-enforce-strict-r1 | 3/8 | wiggum | 3 | - | no | 5+, 5+, 5+ |
| oscillate-haiku-enforce-strict-r1 | 2/8 | wiggum | 2 | - | no | 8-, 8-, 8- |
| perf-wall-haiku-enforce-strict-r1 | 1/8 | promise | - | 1 | no | 1+, 2+, 1+ |
| rename-api-haiku-enforce-strict-r1 | 4/8 | promise | - | 4 | no | 4+, 4+, 4+ |

(+ passed its check, - did not)
