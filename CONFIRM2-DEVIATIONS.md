# confirm2: chosen size and deviations

Written on 2026-12-11 at 13:47 CET, while the round was running and before
any result was looked at. The design is `PREREG-confirm2-design.md`, the
predictions are in `PREREG-candidates.md`, the analysis is fixed in
`PREREG-confirm2-analysis.md`.

## 1. Chosen size

The author chose the **minimal** size on 2026-12-11: `claude:haiku:1` and
`codex:gpt-6.2-sol:1`, 15 tasks each, 30 loops, shadow mode, cap 12, started
with `./confirm2.sh --go --par 2 minimal`. The start time, the binary and the
hash of the task set are in `results-confirm2/round.json`. The size is not
extended after results are seen.

## 2. Deviations

1. **Analysis script written after the start of the round.** The design asks
   for the report script before results are looked at, not before the first
   loop. `confirm2_report.py` was written while the loops ran, by a session
   that was instructed not to read, list or open `results-confirm2/` and
   developed against self-made logs only. Its SHA-256 and the time it was
   finished are in `PREREG-confirm2-analysis.md`. Nobody had looked at a
   result of the round at that time.
2. **`.gitignore` extended before the start** with `results-confirm2/`, as the
   runner requires.
3. **One trial loop before the round** (`c2-count-3`, Codex, cap 2, repetition
   0) to see that the harness works with the agent. It is not data and the
   report leaves it out.
4. **Another series ran at the same time.** While the first loops of this
   round ran, the last loops of the remedy experiment's `diagnosed` arm
   (Claude Haiku, separate sandboxes and results folder) were still running
   on the same machine and account. This can affect durations and the
   account's usage limit, not what a loop sees.

## 3. What happened in the round (added after it ended, 2026-12-11)

5. **The Codex arm is incomplete and not judged.** Codex reached the usage
   limit of its account during the last loops: two loops ended in an agent
   error and one was not started (`results-confirm2/STOP-codex`). Two further
   Codex loops are excluded by data rule 4, because a session listed the
   folder that holds the sandboxes and so saw the run id of another loop. The
   rule excludes on any hit without a judgement of intent. With 10 of 15
   valid loops the repetition is not complete, and by the rule fixed in the
   design only complete repetitions are judged. The 10 valid Codex loops are
   listed in the report for information and enter no prediction. The arm was
   not rerun: the size is not extended after results are seen.
6. **The judged set is therefore the 15 loops of Claude Code Haiku**, one
   repetition of all 15 tasks.
7. **`data/runs/` redacted at the source** (`scripts/redact-runs.py`, rounds 2
   and 3, three records): text only, unrelated to this round's loops.

## 4. Found while the data set was built (added 2026-12-11, after the report)

8. **The sessions had the recording account's instruction file in context.**
   The loops ran under the account of the person who ran the study, and the
   agent tools loaded that account's global instruction file (`CLAUDE.md`).
   The design does not mention it. In 13 of the 15 judged Haiku loops a
   message of the agent names the file: it asks for commits without a
   co-author trailer and for a status log. In at least 4 of the Codex loops
   (not judged) the agent wrote a `docs/status.md` into its sandbox, which
   changes the working tree. No task depends on either instruction, and the
   verdicts were not recomputed or changed. It is a condition of the runs
   that another machine does not reproduce. No message in the exports of the
   earlier rounds names the file, which does not show that it was absent
   there. The export keeps these messages as they
   are; the privacy scan of the corpus allows the file name with this
   reason (`corpus/scan.py`), and the paper names the condition in its list
   of limits.
9. **The export counts 28 loops with a recorded check, the raw runs 30.**
   `export_confirm2.py` keeps no events for the two Codex loops that ended
   in an agent error. The report written from the export therefore differs
   from the one written from `results-confirm2/` in one number, the count of
   loops in the check of `wiggum replay` against the Python writing of the
   rules (and in the line that names its source). No verdict and no other
   number differs (`scripts/reproduce-all.sh`, step 4, compares the two).
