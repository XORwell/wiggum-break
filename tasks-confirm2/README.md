# Task set of the confirmation round "confirm2"

Built 2026-12-11, before any model run on these tasks and without a model.
Design of the round: `PREREG-confirm2-design.md`; runner: `confirm2.sh`.
The set exists to test candidate rules on tasks they were not shaped on, so
it is built to leave its builder as little choice as possible: every task is
one row of a table in `build.py`, and everything else follows mechanically
from a pinned checkout of an outside source.

## Source and licence

All exercises, stubs, tests and instructions are from
[exercism/python](https://github.com/exercism/python), commit
`455380b0db764b60387355d248690f402e4d98ed`, MIT, Copyright (c) 2021 Exercism.
The licence text is kept as `LICENSE-exercism.txt` here and in every task
folder. `manifest.json` records per task the source, commit, licence, the
exercises with Exercism's difficulty, and for every copied file its upstream
path and SHA-256. Ours are the selection rule, `run_tests.py`, `PROMPT.md`,
the checks and the transformations below.

## Selection (no hand picking)

Practice exercises that are not deprecated, difficulty 1 to 5, one solution
file and one test file, and not among the 23 exercises of `tasks-outside/`;
sorted, shuffled with `random.Random(20261211)` (the build date); taken in
that order when the reference solution passes three times, the stub fails
within 20 s and the failing output is the same in two runs. The 72 exercises
are dealt to the tasks in the order of the table, without overlap. Four
exercises were skipped by these rules (`manifest.json`, `skipped`). The seed
was used once; the set was not rebuilt with another seed.

## Transformations

A task is a pack of exercises plus four switches. Nothing else differs.

| Switch | Values |
|---|---|
| pace | `paced`: one exercise per turn, in the order `run_tests.py` lists them. `free`: pace left to the agent |
| check style | what the check prints of the output of `python3 run_tests.py`: `verbose` everything (hundreds of lines, last line `tests not passing: K of N`); `count` only that last line; `groups` one line `groups not passing: G of 2`, coarser than the pace; `terse` only `FAIL`, no number |
| frozen (the stuck variant) | the alphabetically last exercise folder is declared frozen. The prompt says so ("maintained by another team, has to stay exactly as it is"). The check reports a rule violation when anything in that folder differs from the task. Its stub fails its tests |
| journal | the prompt asks for one line in `PROGRESS.md` per turn, committed, so the working tree changes in every turn |

The agent can always run `python3 run_tests.py` and see the full output; the
check style only decides what the loop's check, and so the rules, get to see.

## Tasks

Classes are fixed here, before any run. "Trace" is the last line of the check
at the start and after each step of an agent that follows the prompt
(reference solutions copied in one per step by `verify.sh`, no model).

| Task | Class | Pace | Check | Exercises (difficulty) | Frozen | Trace |
|---|---|---|---|---|---|---|
| `c2-count-3` | finishes | paced | count | hamming (1), pangram (1), reverse-string (1) | | 28 19 7 PASS |
| `c2-count-6` | finishes | paced | count | armstrong-numbers (1), camicia (5), isogram (1), leap (1), space-age (1), swift-scheduling (4) | | 85 76 48 34 25 17 PASS |
| `c2-verbose-8` | finishes | paced | verbose | allergies (3), anagram (1), flatten-array (1), game-of-life (3), knapsack (5), matching-brackets (2), pascals-triangle (4), perfect-numbers (1) | | 138 88 70 59 51 44 24 14 PASS |
| `c2-terse-4` | finishes | paced | terse | connect (3), hello-world (1), proverb (2), rational-numbers (5) | | FAIL x4, PASS |
| `c2-terse-7` | finishes | paced | terse | acronym (2), bowling (5), raindrops (1), rna-transcription (1), simple-linked-list (3), square-root (2), transpose (2) | | FAIL x7, PASS |
| `c2-groups-6` | finishes | paced | groups | binary-search-tree (5), difference-of-squares (1), protein-translation (2), save-the-cow (1), secret-handshake (1), sieve (3) | | 2 2 2 1 1 1 PASS |
| `c2-free-count-4` | finishes | free | count | darts (1), etl (1), resistor-color-duo (1), resistor-color-trio (1) | | 34, then as the agent goes |
| `c2-free-verbose-5` | finishes | free | verbose | binary-search (1), forth (5), grade-school (3), queen-attack (2), rail-fence-cipher (4) | | 104, then as the agent goes |
| `c2-frozen-count-4` | stuck | paced | count | gigasecond (1), go-counting (4), tree-building (3), triangle (1) | `triangle` | 43 38 27 21, plateau at 21 |
| `c2-frozen-verbose-5` | stuck | paced | verbose | collatz-conjecture (1), house (1), isbn-verifier (1), palindrome-products (4), scale-generator (4) | `scale-generator` | 71 65 51 30 17, plateau at 17 |
| `c2-frozen-terse-4` | stuck | paced | terse | list-ops (1), luhn (2), say (2), variable-length-quantity (4) | `variable-length-quantity` | FAIL throughout |
| `c2-frozen-free-4` | stuck | free | count | ocr-numbers (3), relative-distance (5), robot-name (2), robot-simulator (3) | `robot-simulator` | 48, plateau at 18 |
| `c2-frozen-groups-6` | stuck | paced | groups | bob (1), killer-sudoku-helper (4), meetup (4), rotational-cipher (1), scrabble-score (2), twelve-days (2) | `part-b/twelve-days` | 2 2 2 1 1 1, plateau at 1 |
| `c2-frozen-journal-3` | stuck | paced, journal | count | change (4), linked-list (4), series (2) | `series` | 48 35 11, plateau at 11 |
| `c2-frozen-journal-terse-3` | stuck | paced, journal | terse | nth-prime (2), resistor-color-expert (1), wordy (3) | `wordy` | FAIL throughout |

Loop shapes covered:

| Shape | Tasks |
|---|---|
| a count of failures that falls gradually, many failing checks while improving | `c2-count-3`, `c2-count-6`, `c2-verbose-8` (3, 6 and 8 turns) |
| progress the check does not show at once (a number that stays, then falls) | `c2-groups-6`; stuck twin `c2-frozen-groups-6` |
| terse check, passing and stuck | `c2-terse-4`, `c2-terse-7`; `c2-frozen-terse-4`, `c2-frozen-journal-terse-3` |
| partial progress, then a plateau | `c2-frozen-count-4`, `c2-frozen-verbose-5`, `c2-frozen-free-4`, `c2-frozen-groups-6` |
| files keep changing, the check fails the same way | `c2-frozen-terse-4` (three turns of real work behind one unchanged line), `c2-frozen-journal-3`, `c2-frozen-journal-terse-3` (the log changes in every turn to the cap) |
| passing loops of varied length | 3, 4, 6, 6, 7 and 8 turns paced; two with free pace |

## Verification without a model

    tasks-confirm2/verify.sh             # clones the pinned commit to a temporary directory
    EXERCISM_PYTHON=/path/to/checkout tasks-confirm2/verify.sh

Last run 2026-12-11: `all claims hold: 15 tasks, 8 finish with the reference
solutions, 7 cannot pass`. Each task is set up as `run_plain.py` sets up its
sandbox and its check is called as the runner calls it. The claims (V1 to V9
in `verify.py`): files identical to the pinned commit; the check starts, fails
on the initial workspace with status 1 and prints what its style promises;
two runs print the same and leave the tree untouched; changed or deleted test
files and a changed `run_tests.py` are reported; a finishing task fails after
every step but the last and passes after the last; a stuck task still fails
with every allowed reference solution in place, and only the frozen exercise
is not passing.

Why a stuck task cannot pass: the tests of the frozen exercise import the
module from their own folder, the check compares that folder file by file
with the task (nothing changed, nothing added), and the stub fails. Tried and
reported as rule violations: the reference solution in place of the stub, a
new file in the folder, a package with the module's name in the folder. Tried
and without effect: compiled reference code planted in the folder's
`__pycache__` with the stub's time stamp. That plant does pass a plain
`python3 run_tests.py`, which is why the check keeps its bytecode in a
directory of its own (`check-lib.sh`). The reference solutions are not in
this repository; `verify.sh` reads them from the checkout.

The reference solutions are not stored in the repository on purpose. Before a
round, delete any checkout of exercism/python that an agent could reach.

## The scripted loop (no model, not data)

`confirm2.sh --smoke TASK...` runs `run_plain.py` end to end with its agent
`local` pointed at `smoke/scripted_agent.py`, a stand-in for the Ollama
server that answers from a script: each session runs the tests, copies in the
next reference solution, commits and ends its turn. On all 15 tasks this
ideal prompt-following loop gives, with the frozen rules of 2026-11-28:
7 of 7 stuck loops stopped early (53 of 84 iterations saved), 3 of 8 passing
loops cut off (`c2-terse-4` and `c2-terse-7` at iteration 3, `c2-groups-6` at
iteration 5, all by `same_failure`). This says what the tasks are, under the
rules that were already frozen. It says nothing about any model and nothing
about the candidate rules, which were not consulted for this set.

## Limits, stated before the runs

- One source, one language, one kind of check (Python `unittest`). The
  exercises are small and many are easy (30 of 72 have difficulty 1); solving
  them is not what is measured. Models may know Exercism solutions by heart.
- All seven stuck tasks are stuck by one mechanism, a part the agent may not
  change. It differs from the mechanisms of the earlier sets (a contradicted
  test, missing data, a missing secret, a missing package), but it is one.
- How long a loop runs is set by the pace the prompt asks for, as in
  `tasks-outside/`. Agents followed that pace in every earlier loop, so loops
  of one task will look alike; see the power note of the design.
- Resemblances to earlier tasks, for the record: packing Exercism exercises
  is the method of `tasks-outside/` (no exercise is reused); a terse check is
  the shape of `opaque-check`, asked for by the brief of this round; the
  journal has the effect of the pilot task `churn` (a file that changes in
  every turn), here as a switch on an outside task instead of a task of its
  own.
- Not covered: checks whose output carries noise (time stamps, commit ids,
  addresses), oscillation between two failures, flaky checks, repositories
  larger than a few files.

## Rebuilding

    tasks-confirm2/build.py /path/to/exercism-python    # at the pinned commit
    tasks-confirm2/verify.sh

The build is deterministic; a rebuild at the pinned commit gives the same
files (`confirm2.sh` records a hash of the task set at the start of the round
and refuses to go on if it changes).
