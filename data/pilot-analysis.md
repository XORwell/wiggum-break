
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

## Enforce runs (the plugin really ends the loop)

| run | iterations | ended by | Wiggum Break at | check passed at | ralph state file left | shadow runs of the same task: iterations, passed |
|---|---|---|---|---|---|---|
| blocked-env-haiku-enforce-strict-r0 | 3/8 | wiggum | 3 | - | no | - |
| churn-haiku-enforce-strict-r0 | 3/8 | wiggum | 3 | - | no | - |

(+ passed its check, - did not)
