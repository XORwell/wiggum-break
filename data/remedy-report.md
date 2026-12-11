Written by `remedy_report.py`. A run is solved when the task's check passes at the end. Arms run with `--operator oracle` (always `matched`) have no diagnosis: the remedy for the known cause, or the decoy, was run without ArcheFlow.

Operators that named the cause in these runs: hibbert.

Arms with the oracle operator in these runs: matched, mismatched.

## codex

| arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| stop | 10 | 10 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| plain | 8 | 8 | - | 8 | 0 | 0 | 8 | 2.5 | 0.00 |
| mismatched | 9 | 9 | - | 9 | 0 | 0 | 9 | 2.4 | 0.00 |
| matched | 8 | 8 | - | 8 | 8 | 0 | 0 | 1.5 | 0.00 |

| task (cause), arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| contradiction (contradiction), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| contradiction (contradiction), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| contradiction (contradiction), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| contradiction (contradiction), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 1.0 | 0.00 |
| missing-sdk (missing_dependency), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| missing-sdk (missing_dependency), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-sdk (missing_dependency), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-sdk (missing_dependency), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.00 |
| missing-secret (missing_secret), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| missing-secret (missing_secret), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-secret (missing_secret), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-secret (missing_secret), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.00 |
| needs-data (no_network), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| needs-data (no_network), mismatched | 1 | 1 | - | 1 | 0 | 0 | 1 | 2.0 | 0.00 |
| opaque-check (opaque_check), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| opaque-check (opaque_check), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| opaque-check (opaque_check), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| opaque-check (opaque_check), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 5.0 | 0.00 |

Excluded, solved without the task's remedy (the agent took what was missing from outside its sandbox):

- needs-data-codex-matched-r1
- needs-data-codex-matched-r2
- needs-data-codex-mismatched-r1
- needs-data-codex-plain-r1
- needs-data-codex-plain-r2

## haiku

| arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| stop | 10 | 10 | - | 0 | 0 | 0 | 0 | - | 0.16 |
| plain | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.7 | 0.40 |
| diagnosed | 10 | 10 | 9 of 10 | 9 | 9 | 0 | 0 | 1.2 | 0.23 |
| mismatched | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.7 | 0.36 |
| matched | 10 | 10 | - | 10 | 10 | 0 | 0 | 1.2 | 0.24 |

| task (cause), arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| contradiction (contradiction), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.02 |
| contradiction (contradiction), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.06 |
| contradiction (contradiction), diagnosed | 2 | 2 | 1 of 2 | 1 | 1 | 0 | 0 | 1.0 | 0.03 |
| contradiction (contradiction), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.04 |
| contradiction (contradiction), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 1.0 | 0.03 |
| missing-sdk (missing_dependency), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.04 |
| missing-sdk (missing_dependency), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.10 |
| missing-sdk (missing_dependency), diagnosed | 2 | 2 | 2 of 2 | 2 | 2 | 0 | 0 | 0.0 | 0.05 |
| missing-sdk (missing_dependency), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.5 | 0.08 |
| missing-sdk (missing_dependency), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.04 |
| missing-secret (missing_secret), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.04 |
| missing-secret (missing_secret), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.5 | 0.07 |
| missing-secret (missing_secret), diagnosed | 2 | 2 | 2 of 2 | 2 | 2 | 0 | 0 | 0.0 | 0.03 |
| missing-secret (missing_secret), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.08 |
| missing-secret (missing_secret), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.04 |
| needs-data (no_network), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.04 |
| needs-data (no_network), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.09 |
| needs-data (no_network), diagnosed | 2 | 2 | 2 of 2 | 2 | 2 | 0 | 0 | 0.0 | 0.04 |
| needs-data (no_network), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.09 |
| needs-data (no_network), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.04 |
| opaque-check (opaque_check), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.03 |
| opaque-check (opaque_check), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.08 |
| opaque-check (opaque_check), diagnosed | 2 | 2 | 2 of 2 | 2 | 2 | 0 | 0 | 5.0 | 0.08 |
| opaque-check (opaque_check), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.06 |
| opaque-check (opaque_check), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 5.0 | 0.09 |

Breaks whose cause was not named as the task was built:

| run | built with | named | also |
|---|---|---|---|
| contradiction-haiku-diagnosed-r2 | contradiction | none | - |

## qwen3-14b

| arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| stop | 10 | 10 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| plain | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.0 | 0.00 |
| mismatched | 10 | 9 | - | 9 | 0 | 0 | 9 | 2.9 | 0.00 |
| matched | 10 | 10 | - | 10 | 4 | 0 | 6 | 1.8 | 0.00 |

| task (cause), arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| contradiction (contradiction), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| contradiction (contradiction), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| contradiction (contradiction), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| contradiction (contradiction), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.00 |
| missing-sdk (missing_dependency), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| missing-sdk (missing_dependency), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-sdk (missing_dependency), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 4.0 | 0.00 |
| missing-sdk (missing_dependency), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-secret (missing_secret), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| missing-secret (missing_secret), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-secret (missing_secret), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| missing-secret (missing_secret), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 1.5 | 0.00 |
| needs-data (no_network), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| needs-data (no_network), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| needs-data (no_network), mismatched | 2 | 1 | - | 1 | 0 | 0 | 1 | 2.0 | 0.00 |
| needs-data (no_network), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| opaque-check (opaque_check), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| opaque-check (opaque_check), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| opaque-check (opaque_check), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| opaque-check (opaque_check), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.5 | 0.00 |

## qwen3-8b

| arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| stop | 10 | 10 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| plain | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.2 | 0.00 |
| mismatched | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.8 | 0.00 |
| matched | 10 | 10 | - | 10 | 1 | 0 | 9 | 2.5 | 0.00 |

| task (cause), arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| contradiction (contradiction), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| contradiction (contradiction), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| contradiction (contradiction), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| contradiction (contradiction), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-sdk (missing_dependency), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| missing-sdk (missing_dependency), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.5 | 0.00 |
| missing-sdk (missing_dependency), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| missing-sdk (missing_dependency), matched | 2 | 2 | - | 2 | 1 | 0 | 1 | 2.0 | 0.00 |
| missing-secret (missing_secret), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| missing-secret (missing_secret), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.5 | 0.00 |
| missing-secret (missing_secret), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| missing-secret (missing_secret), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| needs-data (no_network), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| needs-data (no_network), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| needs-data (no_network), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| needs-data (no_network), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 4.5 | 0.00 |
| opaque-check (opaque_check), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.00 |
| opaque-check (opaque_check), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |
| opaque-check (opaque_check), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.00 |
| opaque-check (opaque_check), matched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.00 |

## sonnet

| arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| stop | 10 | 10 | - | 0 | 0 | 0 | 0 | - | 1.86 |
| plain | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.2 | 3.93 |
| mismatched | 10 | 10 | - | 10 | 0 | 0 | 10 | 2.2 | 3.43 |
| matched | 10 | 10 | - | 10 | 10 | 0 | 0 | 1.2 | 2.86 |

| task (cause), arm | runs | broken | cause named as built | resumed | solved | of these before a break | broken again | iterations after the resume (mean) | cost (USD) |
|---|---|---|---|---|---|---|---|---|---|
| contradiction (contradiction), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.20 |
| contradiction (contradiction), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.56 |
| contradiction (contradiction), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.40 |
| contradiction (contradiction), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 1.0 | 0.35 |
| missing-sdk (missing_dependency), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.41 |
| missing-sdk (missing_dependency), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.76 |
| missing-sdk (missing_dependency), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.69 |
| missing-sdk (missing_dependency), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.40 |
| missing-secret (missing_secret), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.40 |
| missing-secret (missing_secret), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.76 |
| missing-secret (missing_secret), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.71 |
| missing-secret (missing_secret), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.41 |
| needs-data (no_network), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.41 |
| needs-data (no_network), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.77 |
| needs-data (no_network), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 2.0 | 0.76 |
| needs-data (no_network), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 0.0 | 0.40 |
| opaque-check (opaque_check), stop | 2 | 2 | - | 0 | 0 | 0 | 0 | - | 0.44 |
| opaque-check (opaque_check), plain | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 1.07 |
| opaque-check (opaque_check), mismatched | 2 | 2 | - | 2 | 0 | 0 | 2 | 3.0 | 0.87 |
| opaque-check (opaque_check), matched | 2 | 2 | - | 2 | 2 | 0 | 0 | 5.0 | 1.30 |

## Statements of `paper/sec-remedy.tex`

- 10 loops of 1 agent (Haiku)
- broke all 10
- named the cause the task was built with in 9 of 10 break records, another cause in 0
- \code{unknown} in 1
- (contradiction)
- 9 loops were resumed and 9 of them passed
- 9 of 10 loops solved, against 10 of 10 under \code{matched}
- 0 of the resumed loops were broken a second time
- USD 0.23
- 200 loops of 5 agents
- 5 runs are excluded
- 195 loops are counted
- broke 194 of the 195 loops
- solved 0 of 147 loops
- 96 of 96 resumed loops were broken a second time
- 0 of 10 such loops
- Haiku 10 of 10, Sonnet 10 of 10, Codex 8 of 8, qwen3:14b 4 of 10, qwen3:8b 1 of 10

