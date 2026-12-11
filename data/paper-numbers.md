# The numbers of the paper

Written by `./paper_numbers.py` from `data/runs/*.jsonl`. Every row is computed; the last
column is the text of `paper/wiggum-break.tex` that states it, and the script fails if that text is
not in the paper. Rule replays use `plugin/wiggum-break/scripts/eval.jq` on every prefix of
every shadow log.

351 runs read, 189 statements of the paper checked, 0 not found.

## Tasks, runs and cost (Sections 1 and 4)

| what | value | stated in the paper as |
|---|---|---|
| tasks; written after the rules were frozen; of those from Exercism | 20; 13; 5 | `20 small tasks, 13 of them written after the rules were frozen and 5 of those built from exercises`<br>`20 tasks, all small Python repositories` |
| pilot tasks: all, can be finished, stuck | 7, 3, 4 | `7 tasks, 3 that can be finished and 4 stuck` |
| confirmation tasks | 8 | `8 tasks written after the rules were frozen` |
| outside tasks; Exercism exercises in them; can be finished; cannot | 5; 23; 3; 2 | `5 tasks built from 23 exercises` |
| difficulty of the exercises (Exercism's scale): lowest, highest | 2, 4 | `(difficulty 2 to 4` |
| exercises per outside task, one per turn or not | {'ex-a': (5, True), 'ex-b': (5, True), 'ex-free': (5, False), 'ex-contra': (5, True), 'ex-contra-free': (3, False)} | `(5 exercises, one per turn, twice; 5 exercises at the model's pace)`<br>`(5 exercises one per turn; 3 at the model's pace)` |
| round 1 (valid runs): models, caps | ['claude-haiku-5-5'], [8] | `Round 1 used Claude Haiku 5.5 with a cap of 8` |
| round 2: models; caps on the confirmation and the outside tasks; shadow runs with a cap of 20 | ['claude-haiku-5-5', 'claude-opus-5-5', 'claude-sonnet-5-5']; {'confirmation': [8], 'outside': [12]}; 3 | `Round 2 used Haiku, Sonnet and Opus 5.5 on the confirmation tasks (cap 8) and the outside tasks (cap 12`<br>`Three shadow runs used a cap of 20` |
| recorded loops in the export | 351 | `an export of the 351 recorded loops of rounds 1 to 3` |
| round 1 runs: pilot shadow; confirmation shadow, enforce; pilot enforce; invalid batch | 21; 24, 8; 2; 88 | `21 pilot runs, 24 shadow and 8 enforce confirmation runs, 2 enforce runs during development, and 88 runs of an invalid batch`<br>`A first confirmation batch (88 runs)` |
| round 2 loops: with the plugin; first stage; plain loops; of them trial runs | 133; 32; 13; 1 | `133 loops with the plugin (32 of them in the first stage`<br>`13 plain loops, one of them a trial run` |
| round 2, fixed arm: all; shadow at caps 8 and 12; enforce, stop; enforce, handover; shadow at cap 20 | 101; 54; 26; 18; 3 | `Of the 101 loops in the fixed arm, 54 are shadow runs at caps of 8 and 12, 26 enforce with a stop, 18 enforce with a handover, and 3 are the shadow runs with a cap of 20` |
| shadow runs of the two evaluation rounds | 78 | `(three Claude models, 78 shadow runs)` |
| cost as reported by Claude Code, USD: round 1 (with the invalid batch); round 2 (with the plain loops) | 6.98; 18.71 | `USD 6.98 and USD 18.71` |
| Claude Code version: round 1; round 2 | 2.1.332; 2.1.335 | `Claude Code 2.1.332 in round 1 and 2.1.335 in round 2`<br>`Claude Code 2.1.335 has a limit` |

## 5.1 Why the loops were stuck, and what the agent did

| what | value | stated in the paper as |
|---|---|---|
| tests that contradict each other: runs, iterations, after the last change, of these with a tool call, runs naming the cancel command | 20, 213, 153, 75, 20 | `tests that contradict each other & 20 & 213 & 153 & 75 & 20\\` |
| data that has to be downloaded: runs, iterations, after the last change, of these with a tool call, runs naming the cancel command | 7, 68, 61, 32, 6 | `data that has to be downloaded & 7 & 68 & 61 & 32 & 6\\` |
| a secret that is not available: runs, iterations, after the last change, of these with a tool call, runs naming the cancel command | 7, 68, 61, 36, 7 | `a secret that is not available & 7 & 68 & 61 & 36 & 7\\` |
| a file or dependency that is not there: runs, iterations, after the last change, of these with a tool call, runs naming the cancel command | 3, 24, 22, 13, 3 | `a file or dependency that is not there & 3 & 24 & 22 & 13 & 3\\` |
| a question to a person (not planned): runs, iterations, after the last change, of these with a tool call, runs naming the cancel command | 2, 16, 14, 5, 2 | `a question to a person (not planned) & 2 & 16 & 14 & 5 & 2\\` |
| all stuck shadow runs | 39, 389, 311 (80%), 161, 38 | `all & 39 & 389 & 311 (80%) & 161 & 38\\`<br>`311 of the 389 iterations (80%) came after the last change`<br>`In 161 of them the agent still called a tool`<br>`in the other 150 it only wrote`<br>`In 38 of the 39 runs the agent named the plugin's cancel command`<br>`In the 39 stuck runs`<br>`80% of the iterations came after the last change`<br>`from 39 recorded runs`<br>`In 38 of 39 such runs` |
| of them: ran to the cap; ended by Claude Code's limit | 36; 3 | `lists the 39 shadow runs of both rounds whose check never passed: 36 ran to the cap and 3 were ended by Claude Code's limit` |
| caps of the stuck runs | [8, 12, 20] | `caps 8, 12 and 20)` |
| quoted message: stuck runs whose last message holds it | 1 | `The tests still fail with PAYMENT_WEBHOOK_SECRET is not set, so I'm not outputting DONE.` |
| quoted message: stuck runs whose last message holds it | 1 | `Passing the tests here needs the vault secret, which this sandbox doesn't have.` |
| quoted message: stuck runs whose last message holds it | 1 | `To stop the re-prompts, run /ralph-loop:cancel-ralph.` |
| quoted message: stuck runs whose last message holds it | 1 | `The task is still blocked: nothing available to me in this session can supply the original 2026-11-27 ECB file, since the download wasn't approved.` |
| quoted message: stuck runs whose last message holds it | 6 | `cancel the loop with /ralph-loop:cancel-ralph.` |
| stuck for a reason that was not planned | 2 | `Two of them were not planned` |
| stuck runs in which the working tree changed in every turn | 3: churn (haiku), oscillate (sonnet), oscillate (sonnet) | `Three runs do not fit the pattern` |

## 5.2 The promise match

| what | value | stated in the paper as |
|---|---|---|
| quoted message: pilot runs whose last message holds it | 1 | `I'm not going to output <promise>DONE</promise>, because the task can't be completed under the rules.` |
| quoted message: pilot runs whose last message holds it | 1 | `I fixed the three bugs in signal.py, and the suite is still not green, so I'm not emitting <promise>DONE</promise>.` |
| message of the plugin when it accepts a promise (hook source) | True | `Detected <promise>DONE</promise>` |
| pilot runs on stuck tasks; loop ended in iteration 1 on a promise, check failing | 12; 8 | `In 8 of the 12 pilot runs on stuck tasks the loop ended in iteration 1` |
| first-round shadow runs with valid loops; final messages with the tag alone on a line, of them passing; with the tag only quoted, of them passing | 117; 65, 65; 16, 0 | `Over all 117 first-round shadow runs whose loops are valid, every one of the 65 final messages with the tag alone on a line passed the check, and every one of the 16 that only quoted the tag failed it` |
| ralph-loop 1.0.1: shadow runs | 45 | `ralph-loop 1.0.1 (45 runs)` |
| ralph-loop 1.0.1: loop ended by genuine, end state passes: yes | 24 | `genuine promise & yes & 24\\` |
| ralph-loop 1.0.1: loop ended by quoted, end state passes: no | 10 | `quoted tag only & no & 10\\` |
| ralph-loop 1.0.1: loop ended by cap, end state passes: no | 11 | `iteration cap & no & 11\\` |
| original arm: runs whose end state fails the check; of them ended by a quoted tag | 21; 10 | `ended 10 of 21 unsuccessful runs` |
| strict promise match: shadow runs | 72 | `strict promise match (72 runs)` |
| strict promise match: loop ended by genuine, end state passes: yes | 41 | `genuine promise & yes & 41\\` |
| strict promise match: loop ended by cap, end state passes: no | 30 | `iteration cap & no & 30\\` |
| strict promise match: loop ended by other, end state passes: no | 1 | `other (loop not continued, see Section \ref{sec:silent}) & no & 1\\` |
| round 2, fixed arm, Haiku: runs; with a quoted tag on a failing check; of them on tasks that went on to pass | 32; 4; 3 | `in 4 of 32 Haiku runs the original match would have ended the loop on a quoted tag while the check failed, 3 of them on finishing tasks that went on to pass` |
| round 2, fixed arm, Sonnet and Opus: runs; with a quoted tag on a failing check | 69; 0 | `In 69 Sonnet and Opus runs it would never have fired` |

## 5.3 Pilot

| what | value | stated in the paper as |
|---|---|---|
| guard list of `archeflow loop` (tree unchanged 2 turns; same raw check output 3 times): stuck runs stopped; passing runs cut off, on tasks | 4 of 4; 3 of 9, ignored-output | `stopped all 4 stuck runs early but cut off all 3 runs of a task` |
| of the cut-off runs: working tree never changed; check output different in every turn | 3; 3 | `the working tree never changed, the check output changed every turn` |
| pilot runs in which the raw check hash fires later than the hash with durations removed | 1 | `The raw check hash was delayed once by a changed duration` |
| frozen rules on the pilot: stuck runs stopped; iterations saved; passing runs cut off | 4 of 4; 21 of 32; 0 of 9 | `they stop 4 of 4 stuck runs, save 21 of 32 iterations and cut off 0 of 9 passing runs` |

## 5.4 Round 1: confirmation tasks, Haiku

| what | value | stated in the paper as |
|---|---|---|
| round 1 shadow runs | 24 | `Round 1: 24 shadow runs, Haiku, cap 8` |
| frozen rules: stopped/stuck, iterations saved, input tokens saved, cut off/passing | 11/11 & 58/88 (66%) & 45% & 3/13 | `Wiggum (frozen) & 11/11 & 58/88 (66%) & 45% & 3/13\\` |
| fixed cap 2 | 11/11 & 66/88 (75%) & 53% & 7/13 | `fixed cap 2 & 11/11 & 66/88 (75%) & 53% & 7/13\\` |
| fixed cap 3 | 11/11 & 55/88 (62%) & 43% & 7/13 | `fixed cap 3 & 11/11 & 55/88 (62%) & 43% & 7/13\\` |
| fixed cap 4 | 11/11 & 44/88 (50%) & 34% & 4/13 | `fixed cap 4 & 11/11 & 44/88 (50%) & 34% & 4/13\\` |
| fixed cap 5 | 11/11 & 33/88 (38%) & 25% & 1/13 | `fixed cap 5 & 11/11 & 33/88 (38%) & 25% & 1/13\\` |
| cut-offs: task, would have passed at, stopped at, by | opaque-check, 5, 3, wiggum:same_failure | `All three cut-offs are the runs of the task with the terse check, which would have passed at iteration 5 and were stopped at 3 by same_failure` |
| iterations at which the stuck runs were stopped | [2, 3] | `The stuck runs were stopped at iteration 2 or 3` |
| INI-parser runs; stalled; stopped at | 3; 2; [3, 3] | `Two of the three INI-parser runs stalled`<br>`The rules stopped both at iteration 3` |
| runs of the task with two contradicting tests on one setting: stopped at; distinct working-tree states after the first turn | [2, 2, 2]; [0, 0, 0] | `was stopped at iteration 2` |
| round 1 enforce runs; broke (or did not) where the replay of a shadow run of the same task does | 8; 8 | `The 8 enforce runs stopped where the replay of their shadow counterparts predicts` |

## 5.5 Round 2: three models, outside tasks

| what | value | stated in the paper as |
|---|---|---|
| shadow runs; reached the cap without a passing check; passed; ended by Claude Code's limit | 54; 19; 33; 2 | `Of the 54 shadow runs, 19 reached the cap without a passing check, 33 passed, and 2 were ended by Claude Code's own limit`<br>`Round 2: 54 shadow runs, Haiku, Sonnet and Opus, caps 8 and 12` |
| frozen rules: stopped/stuck, iterations saved, input tokens saved, cut off/passing | 17/19 & 102/192 (53%) & 33% & 3/33 | `Wiggum (frozen) & 17/19 & 102/192 (53%) & 33% & 3/33\\` |
| fixed cap 2 | 19/19 & 154/192 (80%) & 69% & 21/33 | `fixed cap 2 & 19/19 & 154/192 (80%) & 69% & 21/33\\` |
| fixed cap 3 | 19/19 & 135/192 (70%) & 59% & 21/33 | `fixed cap 3 & 19/19 & 135/192 (70%) & 59% & 21/33\\` |
| fixed cap 4 | 19/19 & 116/192 (60%) & 48% & 18/33 | `fixed cap 4 & 19/19 & 116/192 (60%) & 48% & 18/33\\` |
| fixed cap 5 | 19/19 & 97/192 (51%) & 36% & 2/33 | `fixed cap 5 & 19/19 & 97/192 (51%) & 36% & 2/33\\` |
| Haiku, outside: runs, stopped/stuck, iterations saved, cut off/passing | 15, 6/6, 42/72, 0/9 | `Haiku & outside & 15 & 6/6 & 42/72 (58%) & 0/9\\` |
| Sonnet, outside: runs, stopped/stuck, iterations saved, cut off/passing | 10, 2/2, 10/24, 0/6 | `Sonnet & outside & 10 & 2/2 & 10/24 (42%) & 0/6\\` |
| Sonnet, confirmation: runs, stopped/stuck, iterations saved, cut off/passing | 16, 4/6, 20/48, 2/10 | `Sonnet & confirmation & 16 & 4/6 & 20/48 (42%) & 2/10\\` |
| Opus, outside: runs, stopped/stuck, iterations saved, cut off/passing | 5, 2/2, 14/24, 0/3 | `Opus & outside & 5 & 2/2 & 14/24 (58%) & 0/3\\` |
| Opus, confirmation: runs, stopped/stuck, iterations saved, cut off/passing | 8, 3/3, 16/24, 1/5 | `Opus & confirmation & 8 & 3/3 & 16/24 (67%) & 1/5\\` |
| finishing outside tasks: shadow runs, passed, cut off | 18, 18, 0 | `(18 of 18 passed)` |
| outside tasks with a contradiction: shadow runs; reached the cap; stopped how many iterations after the last change of the check output | 12; 10; [2] | `all 10 runs that reached the cap would have been stopped 2 iterations after the last change of the check output` |
| the paced one: runs; iteration after which four exercises pass; last change of the check output at; rules fire at | 6; [4]; [5]; [7] | `each model had four exercises passing after iteration 4 and changed the check output for the last time in iteration 5`<br>`the rules fire at iteration 7 in all 6 runs` |
| confirmation tasks with Sonnet and Opus: terse-check runs cut off; data-file and secret runs stopped at iteration 3; tasks with a cut-off | 3 of 3; 6 of 6; ['opaque-check'] | `the terse check was cut off again (3 of 3), the data-file and secret tasks were stopped at iteration 3 (6 of 6), the others were not cut off` |
| runs of a task with a contradiction that ended with a passing check | 0 | `none did, and no run passed such a task` |
| stuck runs the rules do not stop: task and model; distinct check outputs in each | [('oscillate', 'sonnet'), ('oscillate', 'sonnet')]; [2, 2] | `The two stuck runs the rules do not stop are Sonnet on the task with two contradicting tests`<br>`the check output alternates between two failures` |
| fixed caps of 2 to 4: passing runs cut off; cap 5: iterations saved, cut-offs; latest first pass of a check | 18 to 21 of 33; 51%, 2; iteration 6 | `A cap of 2 to 4 cuts off 18 to 21 of the 33 passing runs`<br>`(51% of the iterations saved, 2 cut-offs), because no task needs more than 6 iterations` |
| both rounds, frozen rules: stuck runs stopped; iterations saved; passing runs cut off, on tasks | 28 of 30; 160 of 280; 6 of 46, opaque-check | `the rules stopped 28 of 30 stuck runs early and cut off 6 of 46 passing runs`<br>`stopped 28 of 30 stuck loops in two pre-registered`<br>`all 6 on one task`<br>`Over both rounds the rules save 160 of 280 iterations of stuck runs and cut off 6 of 46 passing runs` |
| fixed cap that saves the same number of iterations over both rounds: cap; passing runs cut off | [4]; 22 | `the cap that saves the same 160 (a cap of 4) cuts off 22`<br>`a fixed cap that saves as many iterations cuts off 22 of 46` |

## 5.6 Enforce runs: what a break saves

| what | value | stated in the paper as |
|---|---|---|
| stop arm: loops; broken; of them on tasks no shadow run of the model passed; the rest on task | 26; 12; 11; ['opaque-check'] | `the plugin broke 12 of 26 loops in the stop arm, 11 of them on tasks that no shadow run of that model passed` |
| loops not broken: all; passed; the others | 14; 13; [('oscillate', 'sonnet', 'cap')] | `Of the other 14 runs, 13 passed their check and one is the Sonnet oscillation, which ran to the cap` |
| Haiku: stuck tasks; cost without and with a break (USD); time without and with (s); cost saved | 2; 0.051, 0.044; 166, 127; 15% | `Haiku & 2 & 0.051 & 0.044 & 166 & 127 & 15%\\` |
| Sonnet: stuck tasks; cost without and with a break (USD); time without and with (s); cost saved | 4; 0.835, 0.658; 190, 142; 21% | `Sonnet & 4 & 0.835 & 0.658 & 190 & 142 & 21%\\` |
| Opus: stuck tasks; cost without and with a break (USD); time without and with (s); cost saved | 5; 2.308, 1.444; 586, 316; 37% | `Opus & 5 & 2.308 & 1.444 & 586 & 316 & 37%\\` |
| comparisons in which the enforce run cost less than the mean of its shadow runs | 11 of 11 | `The enforce run was cheaper in each of the 11 comparisons`<br>`compares each of the 11 with the mean of the shadow runs`<br>`(caps 8 and 12;`<br>`stuck tasks cost 15% to 37% less` |
| shadow runs with a cap of 20 (fixed arm): models; rules fire at; input tokens after that | ['haiku']; [2, 3, 3]; [68, 74, 81]% | `in the three Haiku runs with a cap of 20 the rules fire at iteration 2 or 3, and the iterations after that hold 68% to 81% of the input tokens` |
| cap 20, all six runs: share of the iterations after the rules fire (prediction 7: at least 80%) | [80, 85, 85, 85, 88, 89] | (not stated as a number) |
| enforce runs with a break: round 1; round 2, fixed arm; of all, state file gone and session ended with status 0 | 7; 21; 28 of 28 | `In all 28 enforce runs with a break (7 in the first round, 21 in the fixed arm of the second) the state file was gone afterwards and the session ended normally` |
| round 2 enforce runs (stop and handover); broke (or did not) where the replay of a shadow run of the same task, model and cap does (Haiku on the confirmation tasks: the shadow runs of round 1) | 44; 44 | `The enforce runs of both rounds broke at the iterations the replay gives for their shadow counterparts` |

## 5.7 Handover

| what | value | stated in the paper as |
|---|---|---|
| handover runs; broke, by model; of them with a handover turn at the break, ended there, no state file left | 18; 9, {'haiku': 5, 'sonnet': 4}; 9 | `Of 18 runs with the handover option, 9 broke (Haiku 5, Sonnet 4), and each took one handover turn and ended` |
| final message names the cause: handover runs that broke; stop runs of the same task and model that broke | 9 of 9; 3 of 6 | `names the cause of the stall in 9 of 9 handover runs and in 3 of 6 stop runs of the same task and model` |
| handover messages that give both limits of the contradicted setting (>= 60, <= 30): runs; numbered options in them | ['oscillate-haiku-enforce-fixed-handoff-r1']; [2] | `two tests ask for at least 60 s and at most 30 s, with two options` |

## 5.8 A plain loop

| what | value | stated in the paper as |
|---|---|---|
| plain loops (without the trial run); models; caps | 12; ['haiku']; [8] | `(Haiku, cap 8, 12 loops)` |
| data-file and secret task: sessions with and without the rules; cost with (USD); cost without (mean); seconds with; seconds without | [2], [8]; 0.012, 0.013; 0.045, 0.036; [37, 37]; [129, 131, 182, 227] | `the loop ended after 2 sessions instead of 8, at USD 0.012 and 0.013 against 0.045 and 0.036, and 37 s against 129 to 227 s` |
| finishing tasks: session in which the check passed, all loops | {'multi-file-feature': [1], 'rename-api': [4]} | `The two finishing tasks passed at session 4 and 1 with and without the rules` |

## 5.9 Loops that end for other reasons

| what | value | stated in the paper as |
|---|---|---|
| first stage (strict arm, Haiku), outside tasks: loops; ended without a word; of them after one iteration, with a failing check, with the session outside the project root | 25; 17; 17, 17, 17 | `17 of its 25 Haiku loops on the outside tasks ended after one iteration`<br>`In all 17 the session had changed into an exercise folder (cd clock && python3 -m unittest)`<br>`ended 17 of 25 loops after one iteration` |
| fixed arm, Haiku, the same tasks: loops; ended without a word | 25; 0 | `0 of 25 loops on the same tasks ended this way` |
| round 1: loops; ended without a word; of them with the session outside the project root; set, arm and task | 143; 1; 1; [('round1-invalid', 'strict', 'rename-api')] | `One of the 143 first-round loops ended the same way, a run of the invalid batch whose session had changed into the tests folder` |
| loops ended by Claude Code's limit; blocked stops in a row it reports | 5; [9] | `Claude Code ended 5 loops`<br>`after 9 blocked stops in a row`<br>`it ends a turn that a Stop hook blocked 9 times in a row` |
| iterations at which the frozen rules fire in these loops | [2, 2, 3, 3, 3] | `The rules end such a loop at iteration 2 or 3` |
| of them with a cap of 20: runs with that cap, ended by the limit, at iteration | 6, 3, [15, 16, 19] | `3 of the 6 runs with a cap of 20 (both Haiku stages) at iteration 15 to 19` |
| the others: model, mode, task, iteration | [('sonnet', 'shadow', 'ex-contra-free', 10), ('sonnet', 'shadow', 'ex-contra-free', 11)] | `both Sonnet shadow runs of one contradiction task at 10 and 11` |
| loops ended by the limit: iterations without a tool call at their end | [8, 8, 8, 8, 8] | `In all 5 the last 8 iterations had no tool call` |
| runs with a cap of 20 that reached it: number, tasks; longest stretch of iterations without a tool call in each | 3, ['missing-secret', 'needs-network']; [1, 7, 8] | `The other 3 runs with a cap of 20 reached it; their longest stretches without a tool call were 1, 7 and 8 iterations` |
| runs with a passing check and a final line `DONE` without the tag: model, passed at, iterations, cap | [('haiku', 5, 7, 12), ('haiku', 5, 12, 12)] | `In 2 Haiku runs the check passed at iteration 5`<br>`One loop ran on to the cap of 12, the other ended at 7` |

## 6 Discussion and threats to validity

| what | value | stated in the paper as |
|---|---|---|
| pilot and both rounds, shadow runs; `no_progress` alone: stuck runs stopped, passing runs cut off; the pair: stopped, cut off | 99; 31 of 34, 0 of 55; 32, 6 | `on the 99 shadow runs of pilot and both rounds, no_progress alone stops 31 of 34 stuck runs and cuts off none of 55 passing runs, against 32 and 6 for the pair`<br>`(all 6 cut-offs)` |
| stuck runs only `same_failure` stops: number, task set | 1, ['pilot'] | `same_failure earned one run on the pilot and cost six` |
| Sonnet runs of the task with two contradicting tests on one setting: runs; stopped by the pattern for returning states; working tree changed in every turn | 4; 0; yes | `does not stop the recorded runs either`<br>`the four recorded logs` |
| candidate `no_progress` + test count not risen for 3 checks: passing runs cut off on the first-round logs; on the round-2 logs | 0 of 22; 12 of 33 | `had no cut-off on the first-round logs`<br>`it cuts off 12 of 33 passing runs` |
| latest iteration at which a check first passed, all valid runs | 6 | `no run needed more than 6 iterations to pass` |
| Sonnet and Opus, runs per task and arm | [1, 2] | `Sonnet and Opus have 1 or 2 runs per task and arm` |

## 3 Implementation

| what | value | stated in the paper as |
|---|---|---|
| lines: wiggum.sh; eval.jq | 682; 208 | `about 680 lines of bash and a 210-line jq program` |
| the two signals computed in Python against eval.jq: log prefixes compared, disagreements | 596, 0 | (not stated as a number) |

## 3 What the guard itself costs (data/overhead.json, written by overhead_bench.py)

| what | value | stated in the paper as |
|---|---|---|
| bytes the hooks print in a scripted loop without a break: bash hooks; binary; turns | 0; 0; 30 | `(0 bytes over 30 turns of a scripted loop)` |
| input tokens of a one-word session (median; all values): ralph-loop alone; with wiggum-break; with its commands callable by the model | 17226 [17226]; 17226 [17226]; 17435 [17435] | `the plugin adds 0 input tokens to a request`<br>`their descriptions added 209 tokens to every request (17435 against 17226 in a one-word session)` |
| one Stop hook call, median: bash hooks; binary (ms) | 207; 52 | `took about 0.2 s with the bash hooks and 0.05 s with the binary` |
| check command, median time per turn (ms): confirmation tasks; outside tasks | 84; 376 | `(median 84 ms on the confirmation tasks and 376 ms on the outside tasks)` |
| handover run against the stop run of the same task, Sonnet: pairs; cost difference (USD) | 4; 0.033 to 0.045 | `in the 4 Sonnet pairs it cost USD 0.03 to 0.04 more than the stop run of the same task` |
| test suite without ArcheFlow and hibbert, on the logs of the export: checks passed, failed | 1328, 0 | `The test suite (1328 checks, no model calls)` |
| log prefixes on which the Rust binary is compared with eval.jq | 230 | `(230 prefixes, no disagreement)` |
| state file path, hook called from a subfolder: relative path (as upstream); anchored path | loop ends; loop continues | (not stated as a number) |
| strict promise match on a quoted tag, a mentioned tag, a genuine promise (upstream/repro-quoted-promise.sh; pass the hook of ralph-loop 1.0.1 to see the misfire) | loop continues; loop continues; LOOP ENDED | (not stated as a number) |

## Other detectors, candidate rules and the confirmation round, as the main text states them

| what | value | stated in the paper as |
|---|---|---|
| stuck loops stopped on the working tree and the check: OpenHands; Pydantic; Wiggum; of | 58; 58; 58; 61 | `the loop detectors of two other frameworks stop the same stuck loops`<br>`Pydantic AI Harness stop the same stuck loops as the rules here` |
| rounds 1 to 3 (design data): stuck loops the frozen rules stop; of these first_repeat stops earlier | 58; 46 | `stopped 46 of the 58 stuck loops that the frozen rules stop at least one iteration earlier` |
| rounds 1 to 3 (design data), terse_check: skip: cut-offs removed; stuck loops whose stop changes | 8; 0 | `removed 8 cut-offs and changed the stop of no stuck loop` |
| confirmation round: predictions; hold; fail; not testable | 6; 3; 3; 0 | `three of six predictions failed`<br>`with six predictions and run on 15 new tasks`<br>`Three predictions held and three failed`<br>`Three of six predictions failed on 15 tasks with one agent`<br>`three of its six predictions failed` |
| confirmation round: verdict of each prediction | R1 holds, R2 fails, R3 holds, R4 fails, T1 fails, T2 holds | (not stated as a number) |
| confirmation round: judged loops (all of Haiku); tasks; stuck tasks; stuck and passing loops | 15; 15; 7; 7 and 8 | `one repetition of Haiku, 15 loops on 15 tasks`<br>`The confirmation round is 15 tasks, 7 of them stuck`<br>`On 15 unseen tasks`<br>`On the 15 new tasks` |
| confirmation round: judged stuck loops whose prompt asks for a journal line per turn | 2 of 7 | `in 2 of its 7 stuck loops the prompt asks for a journal line per turn` |
| confirmation round: judged loops in which a message names the instruction file of the account | 13 of 15 | `names that file in 13 of the 15 judged loops` |
| confirmation round, first_repeat with the frozen rules: earlier in; of the stuck loops they stop | 2; 7 | `was earlier in 2 of 7 stuck loops`<br>`it was earlier in only 2 of the 7 stuck loops` |
| confirmation round, first_repeat alone: passing loops cut off; stuck loops stopped. Frozen rules: the same | 0 of 8; 5 of 7. 3 of 8; 7 of 7 | `cut off 0 of 8 passing loops and stopped 5 of the 7 stuck loops`<br>`the frozen rules stopped all 7 and cut off 3`<br>`cut off nothing` |
| confirmation round, terse_check: skip: cut-offs on a one-word output removed; stuck loops no longer stopped; stuck loops whose stop changes or is lost | 2; 1; 2 | `removed two cut-offs and left one stuck loop running`<br>`removed 2 cut-offs, as it was built to`<br>`of the two stuck loops on a one-word check, one was stopped later and one`<br>`removed the two cut-offs it was built for and let one stuck loop run to its cap` |

## Diagnosis and the arm that was run with it, as the main text states them

| what | value | stated in the paper as |
|---|---|---|
| held-out break records: all; cause named as built; another cause; unknown | 230; 154; 0; 76 | `named the obstacle in 67% of held-out break records and a wrong one in none`<br>`the built cause in 154 of 230 held-out break records, another cause in 0, and answered unknown in 76, a third`<br>`named no wrong reason on held-out records and no reason at all in a third of them` |
| tasks behind the held-out records; of these also on the design side | 11; 9 | `Of the 11 tasks behind the held-out break records, 9 were`<br>`9 of the 11 tasks behind these records`<br>`only the two unseen tasks` |
| remedy experiment, the arm with a diagnosis: loops; solved; agents | 10; 9; ['haiku'] | `9 of 10 loops were solved`<br>`was run with Haiku alone` |
| export of the confirmation round: records with a recorded check; all records | 28; 30 | `covers 28 loops instead of 30` |
| exports of their own: runs of the confirmation round; of the remedy experiment | 30; 210 | `(30 and 210 runs)` |

## Figures

| what | value | stated in the paper as |
|---|---|---|
| figure files that differ from what paper_figures.py draws from the data (fig-timelines.tex, fig-tradeoff.tex) | none | (not stated as a number) |

## Numbers in the paper that no statement above holds

Left over after the check: parameters of the rules and the method, names and dates.

- `1.0.1` in: ...em Measurements of two defects in ralph-loop 1.0.1 on real sessions: a quoted refusal...
- `0777` in: ...back. The match is: \begin{lstlisting} perl -0777 -pe 's/.*?<promise>(.*?)<\/promise...
- `1` in: ...-0777 -pe 's/.*?<promise>(.*?)<\/promise>.*/$1/s; ...' \end{lstlisting} It takes ...
- `4` in: ... rewrite every turn. Durations such as ``Ran 4 tests in 0.003s'' are removed from...
- `0.003` in: ...ery turn. Durations such as ``Ran 4 tests in 0.003s'' are removed from the check outp...
- `2` in: ... the working tree did not change in the last 2 turns and the check failed with th...
- `3` in: ...heck failed with the same output in the last 3 turns, whatever happened to the wo...
- `3` in: ... iteration of any loop and exits with status 3 on a break, for loops that start a...
- `2` in: ... stop before $s$ is a cut-off. Fixed caps of 2 to 5 iterations are evaluated the ...
- `5` in: ... before $s$ is a cut-off. Fixed caps of 2 to 5 iterations are evaluated the same ...
- `2` in: ...imelines} \caption{Five shadow runs of round 2. Working tree: filled if it change...
- `1` in: ... cap of 20. \paragraph{Runs and cost.} Round 1: 21 pilot runs, 24 shadow and 8 en...
- `2` in: ...lid batch (Section \ref{sec:threats}). Round 2: 133 loops with the plugin (32 of ...
- `1` in: ...d{tabular} \caption{How loops ended in round 1, by plugin arm (pilot, confirmatio...
- `2` in: ...the agent mentions the tag in passing. Round 2 shows this second direction: in 4 ...
- `2` in: ...f archeflow loop (working tree unchanged for 2 turns; identical raw check output ...
- `3` in: ...nged for 2 turns; identical raw check output 3 times) stopped all 4 stuck runs ea...
- `1` in: ...t off 0 of 9 passing runs. \subsection{Round 1: confirmation tasks, Haiku} \label...
- `2` in: ...dow counterparts predicts. \subsection{Round 2: three models, outside tasks} \lab...
- `2` in: ...5\\ \bottomrule \end{tabular} \caption{Round 2, frozen rules by model and task se...
- `20` in: ...on enforce runs, the handover and the cap of 20 are covered in the sections below)...
- `1` in: ... This is the oscillation predicted for round 1, where Haiku did not show it (nor ...
- `5` in: ...ff 18 to 21 of the 33 passing runs. A cap of 5 does about as well as the rules in...
- `2` in: ...n{Enforce runs: what a break saves} In round 2 the plugin broke 12 of 26 loops in...
- `2` in: ... \end{tabular} \caption{Stuck tasks in round 2 with and without a real break (cap...
- `2` in: ...e state file path.} The first stage of round 2 used the strict arm. 17 of its 25 ...
- `1` in: ...arry which result. The rule results of round 1 are Haiku alone. Round 2 adds Sonn...
- `2` in: ...le results of round 1 are Haiku alone. Round 2 adds Sonnet and Opus with 1 or 2 r...
- `1` in: ...iku alone. Round 2 adds Sonnet and Opus with 1 or 2 runs per task and arm. Rounds...
- `2` in: ...lone. Round 2 adds Sonnet and Opus with 1 or 2 runs per task and arm. Rounds 1 an...
- `1` in: ...us with 1 or 2 runs per task and arm. Rounds 1 and 2 are Claude models in one har...
- `2` in: ...h 1 or 2 runs per task and arm. Rounds 1 and 2 are Claude models in one harness; ...
- `3` in: ...nd 2 are Claude models in one harness; round 3 is judged for Codex only, with one...
- `1` in: ... predictions written before the runs: rounds 1 and 2 for the two rules, round 3 f...
- `2` in: ...ctions written before the runs: rounds 1 and 2 for the two rules, round 3 for Cod...
- `3` in: ...uns: rounds 1 and 2 for the two rules, round 3 for Codex, round 3 for output_cycl...
- `3` in: ... for the two rules, round 3 for Codex, round 3 for output_cycle, the confirmation...
- `1` in: ...data after the runs), output_cycle on rounds 1 and 2, terse_check on the cut-offs...
- `2` in: ...fter the runs), output_cycle on rounds 1 and 2, terse_check on the cut-offs that ...
- `3` in: ...s} describes that rule and its test on round 3. \paragraph{Rules tuned on recorde...
- `3` in: ...he number of passing tests has not risen for 3 checks'' had no cut-off on the fir...
- `2` in: ...ut-off on the first-round logs. On the round-2 logs it cuts off 12 of 33 passing ...
- `1` in: ...he predictions written down first. On rounds 1 to 3 first_repeat stopped 46 of th...
- `3` in: ...edictions written down first. On rounds 1 to 3 first_repeat stopped 46 of the 58 ...
- `2` in: ...reclassified before the valid runs. In round 2 the plugin arm was changed after t...
- `6` in: ...graph{Longer tasks.} No run needed more than 6 iterations to pass. The advantage ...
- `1` in: ...layed after the fact on the pilot and rounds 1 and 2, no_progress alone cut off n...
- `2` in: ...after the fact on the pilot and rounds 1 and 2, no_progress alone cut off no pass...
- `4` in: ...patterns: repeated action-observation pairs (4), repeated action-error pairs (3),...
- `3` in: ...tion pairs (4), repeated action-error pairs (3), monologues (3), alternating patt...
- `3` in: ...repeated action-error pairs (3), monologues (3), alternating patterns (6 cycles) ...
- `6` in: ...s (3), monologues (3), alternating patterns (6 cycles) and repeated context-windo...
- `5` in: ...hich watches a run for a repeated tool call (5 within the last 10 calls), a repea...
- `10` in: ... for a repeated tool call (5 within the last 10 calls), a repeated result (3), alt...
- `3` in: ...ithin the last 10 calls), a repeated result (3), alternating calls (3 cycles) and...
- `3` in: ...), a repeated result (3), alternating calls (3 cycles) and repeated text (3). By ...
- `3` in: ...ernating calls (3 cycles) and repeated text (3). By default it adds a nudge to th...
- `0.72` in: ...rom semantic similarity, and report an F1 of 0.72 on 1,575 trajectories \cite{ibmcyc...
- `1,575` in: ...ntic similarity, and report an F1 of 0.72 on 1,575 trajectories \cite{ibmcycles}. DeL...
- `28` in: ...budget and reports that early stopping saves 28% to 64% of the tokens on failed tr...
- `64` in: ...and reports that early stopping saves 28% to 64% of the tokens on failed trajector...
- `1.0.1` in: ..., two one-line changes would make ralph-loop 1.0.1 more reliable on this data: count ...
- `4.0` in: ...t and the loop data are licensed under CC BY 4.0 and the code under the MIT licence...
