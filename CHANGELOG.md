# Changelog

The plugin and the `wiggum` binary are versioned separately: the plugin in
`plugin/wiggum-break/.claude-plugin/plugin.json`, the binary in
`cli/Cargo.toml`.

## Unreleased

- First public snapshot: plugin 0.1.0, binary 0.5.0.
- Binary 0.6.0: `resources`, limits on the processes and the disk space a
  loop leaves behind (`wiggum:process_growth`, `wiggum:disk_growth`). The
  bash hooks hand over to a binary of 0.6 or later only.
- After the break (2026-12-11): Wiggum stays "break only". Naming the cause
  of a break and running a remedy is the job of a separate tool, `hibbert`,
  wired in through `on_break` and the break record; no change to the plugin
  or the binary. Documented in both READMEs; tests in section 6h (skipped
  without `HIBBERT_BIN`).
- Study: `run_remedy.py --operator hibbert` (the arm `diagnosed` without
  ArcheFlow, tested with a scripted agent and run on 2026-12-11 with Claude
  Haiku, 10 loops: `data/remedy-report.md`); `diagnose_report.py` judges `hibbert diagnose` on recorded break
  records with a design and test split fixed in `PREREG-diagnose.md`
  (`data/diagnose-report.md`), and checks the new subsection of
  `paper/sec-remedy.tex`.
- Binary: the optional pattern `first_repeat` (`rules`, `--rules
  '{"first_repeat":{"turns":1}}'`), off unless named. It breaks after the
  first iteration that leaves the working tree and the failing check output
  where an earlier iteration left them. Binary only; the bash hooks drop it
  and say so. `wiggum doctor` knows the name. Without the option every
  output is as before. The version is still 0.6.0, so the hooks cannot tell
  a binary with the rule from one without.
- `baselines/run.sh` also replays the candidate rules (`terse_check: skip`,
  `first_repeat`, a count in the check output) on the evaluation sample and
  writes `data/candidates-report.md` and the numbers of
  `paper/sec-candidates.tex`. Design data; the predictions for a
  confirmation round are in `PREREG-candidates.md`.
- Study: the confirmation round of the candidate rules (15 new tasks,
  `tasks-confirm2/`, `confirm2.sh`, `confirm2_report.py`,
  `data/confirm2-report.md`, `paper/sec-confirm2.tex`). Three of six
  predictions failed; `first_repeat` and `terse_check: skip` stay options
  that are off by default, and the frozen rules are unchanged.
- Study: `baselines/run.sh` replays the detectors of OpenHands and Pydantic
  AI Harness on the recorded loops (`data/baselines-report.md`,
  `paper/sec-baselines.tex`); `corpus/` builds the recorded loops as a data
  set with schema, scan and card; `integrations/inspect/` ports the task set
  to Inspect AI.
- Study: `scripts/reproduce-all.sh` and `scripts/build-paper.sh` check every
  section of the paper against the data and build it, without a model.
  `remedy_report.py --export` stops when a private string is left in a
  record; `diagnose_report.py --verify` runs `hibbert` again and compares
  with the stored answers.
- No version change on 2026-12-11: the binary stays 0.6.0 and the plugin
  0.1.0. Nothing in `cli/src/` or the hooks changed with the work of that
  day, 0.6.0 is not released yet, and the confirmation round records the
  version and the hash of the binary it was replayed with
  (`PREREG-confirm2-analysis.md`, `data/confirm2-report.md`); a new version
  string would change that binary.
