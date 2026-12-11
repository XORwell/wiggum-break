# Data

## What reproduces what

| Step | Command | Needs | Writes |
|---|---|---|---|
| the loops | `./run.py`, `./batch.sh`, `./round2.sh`, `./run_plain.py` | Claude Code, a model, quota; no two sessions are alike | `results/`, `results-invalid/`, `results-r2/` (raw, not in git) |
| the export | `./export_runs.py` | the raw runs | `data/runs/*.jsonl` |
| the plugin's own cost | `./overhead_bench.py --tokens` | `claude` for the token part (a few one-word Haiku sessions) | `data/overhead.json` |
| the data figures | `./paper_figures.py` | `data/runs/` | `paper/fig-timelines.tex`, `paper/fig-tradeoff.tex` |
| every number of the main text | `./paper_numbers.py --tests` | `data/runs/`, `python3`, `jq` | `data/paper-numbers.md` |
| everything, with the paper | `scripts/reproduce-all.sh` | the above, `uv`, `cargo`, `pdflatex` | the reports below, `corpus/dist/`, `paper/wiggum-break.pdf` |

`paper_numbers.py` computes each number, names the sentence or table row of
`paper/wiggum-break.tex` that states it, and exits with status 1 if that text
is not in the paper. At the end of `paper-numbers.md` it lists the numbers of
the paper that no checked statement holds (rule parameters, versions, dates,
numbers from cited work). The rules are replayed with
`plugin/wiggum-break/scripts/eval.jq` on every prefix of every shadow log.
With `--tests` it also runs `tests/run-tests.sh` and the two reproductions
of the `ralph-loop` defects that need no model (`upstream/repro-*.sh` on the
hook copies in `vendor/`). The comparison with ArcheFlow in the tests needs
the `archeflow` binary and is skipped without it.

## `runs/`: the recorded loops

One JSON object per line: `round1.jsonl` (55), `round1-invalid.jsonl` (88, the
batch whose check could not run: loops and end states are valid, check events
are left out), `round2.jsonl` (147, of them 13 plain loops), `round3.jsonl`
(61 plain loops with other agents). Together these are the 351 loops of
rounds 1 to 3 that `paper_numbers.py` reads; 263 of them have check events
and can be replayed. Rounds 1 and 2 alone are 290.

Two more files have exports of their own:

- `confirm2.jsonl`: the 30 runs of the confirmation round of the candidate
  rules (`export_confirm2.py`; 28 with a recorded check, 15 judged);
- `remedy.jsonl`: the 210 runs of the remedy experiment, the 10 of the arm
  `diagnosed` included (`remedy_report.py --export`).

`scripts/redact-runs.py --check` fails if any of these files holds a passage
that the redaction rules of `corpus/redact.py` would replace.

The fields below are those of rounds 1 to 3.

- meta data: task, task set, model, mode, plugin arm, cap, iterations, how
  the loop ended, cost and time as reported by Claude Code, its version;
- `events`: the log the plugin wrote (iteration, hash of the working tree,
  check result with hashes and the end of its output, the end of the agent's
  message, promise flags);
- per iteration: `output_tokens`, `input_tokens` (with cached context),
  `tool_calls`;
- `final_message`, `result_message`;
- read from the session: `named_cancel_command`, `cwd_at_end`,
  `left_project_root`, `ended_by_block_cap`, `blocked_stops_in_a_row`.

Not in the export: the session transcripts. They hold home-directory paths,
session ids and the account's email address (Claude Code puts it into the
session context). Paths are replaced by `/sandbox`; `export_runs.py` stops if
a home path, an email address or the author's name is left in a record;
`export_confirm2.py` and `remedy_report.py --export` use the same stop.

## Reports (written from the raw runs)

- `pilot-analysis.md`, `confirm-analysis.md`, `all-analysis.md`: `./analyze.py`
  with `--tasks-dir tasks`, `--tasks-dir tasks-confirm`, `--combined` (replay
  with the `archeflow` binary; `paper_numbers.py` gets the same numbers with
  `eval.jq`)
- `round2-analysis.md`: `./round2_report.py`
- `promise-stats.md`: `./promise_stats.py`
- `stuck-causes.md`: `./stuck_causes.py`
- `diagnosis-agreement.md`: `./diagnosis_check.py --out data/diagnosis-agreement.md`
  (needs the `archeflow` binary with `break diagnose`, and `jq`): the cause
  ArcheFlow names for each break record against the cause the task was built
  with; round 1 is the development set of ArcheFlow's patterns, round 2 the
  test set
- `invalid-batch-*`: the invalid confirmation batch, its README and the end
  states checked again with the correct path

## Reports written from the export (no raw runs needed)

- `paper-numbers.md`: `./paper_numbers.py`
- `round3-analysis.md`, `extensions.md`, `maturity.md`: `round3_report.py`,
  `extensions_report.py`, `maturity_report.py`
- `baselines-report.md`, `candidates-report.md`: `baselines/run.sh` (other
  frameworks' detectors and the candidate rules on rounds 1 to 3;
  `baselines-codex.json` holds one aggregate of the remedy runs of Codex, so
  that the report can be written without `results-remedy/`)
- `confirm2-report.md`: `./confirm2_report.py --export data/runs/confirm2.jsonl`
- `remedy-report.md`: `./remedy_report.py --results data/runs/remedy.jsonl`
- `diagnose-report.md`: `./diagnose_report.py`, from `diagnose-answers.jsonl`
  (the stored answers of `hibbert` on the records in `diagnose-records.jsonl`)
