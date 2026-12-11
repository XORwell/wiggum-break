# Upstream report: quoted promise ends a ralph-loop

Material for a bug report to Anthropic about `ralph-loop`'s promise match.
Nothing here has been posted.

| file | what it is | needs a model |
|---|---|---|
| `issue-quoted-promise.md` | issue text for `anthropics/claude-code` | |
| `comment-pr5605.md` | short comment for `claude-plugins-official#5605`, after the issue exists | |
| `repro-quoted-promise.sh HOOK` | 3-case reproduction against any `stop-hook.sh` | no |
| `promise-match.test.sh HOOK` | 23 cases end to end through the hook, incl. the cases of #5605 and 2 known limits | no |
| `replay_transcripts.py HOOK...` | cuts each recorded transcript in `results/` at every Stop and replays it through each hook; compares with the check result of that iteration | no (needs the local raw runs) |
| `e2e/run-e2e.sh PLUGIN_DIR [MODEL] [RUNS] [CAP]` | real Ralph loop on an unfinishable task with only `ralph-loop` loaded; `--report DIR` re-evaluates | yes |
| `patch/on-top-of-main.diff`, `patch/on-top-of-pr5605.diff` | the one-line fix | |
| `drift-check.sh [--ref REF]`, `ralph-loop.pin` | has upstream `ralph-loop` changed since the pinned commit, and do the interface, the vendored hunks and the fix still fit it; weekly in `.github/workflows/upstream-drift.yml` | no |
| `evidence/false-completions.md`, `evidence/tagged-iterations.jsonl` | the 38 false completions with excerpts; all 63 tagged iterations with check result (paths removed) | |

## State 2026-11-29

| hook | replay: correct / false / missed | `promise-match.test.sh` pass / fail | #5605 tests | e2e Haiku, early false end |
|---|---|---|---|---|
| main `0fbfda5` | 25 / 38 / 0 | 14 / 7 | n/a | 2 of 3 |
| main + #5605 | 25 / 38 / 0 | 16 / 5 | pass | not run |
| main + #5605 + fix | 25 / 0 / 0 | 21 / 0 | pass | 0 of 3 |

The first proposal (tag on its own line only) failed #5605's test `All finished. <promise>DONE</promise>`; the fix now also accepts a tag that ends the message.

Limits of the evidence: the replay and e2e runs use Claude Haiku 5.5 only; Sonnet 5.5 quoted the tag in 0 of 143 messages in a separate batch; Opus not tested. Tasks are small and written by the reporter. The 38 false completions are iterations, not independent runs (13 runs).

Getting the hook versions:

```bash
gh api repos/anthropics/claude-plugins-official/contents/plugins/ralph-loop/hooks/stop-hook.sh -q .content | base64 -d > main.sh
gh pr diff 5605 --repo anthropics/claude-plugins-official > pr5605.diff   # apply the stop-hook.sh hunk to a copy of main.sh
```

Before posting: read `evidence/` once more for anything personal; the hook versions used for the replay (`main.sh`, `pr5605.sh`) are fetched from GitHub, not stored here.

## State 2026-12-03: state file path (claude-plugins-official#4909)

Not ours to report, it is #4909; `comment-4909.md` is a draft comment with
the live numbers of study round 2 (17 of 25 loops ended without a word) and
`repro-cwd-state-file.sh HOOK`, a reproduction without a model. Not posted.

## State 2026-12-10: Freehand (microsoft/FreeHand)

| file | what it is | state |
|---|---|---|
| `freehand-438-comment.md` | comment on issue #438 (hook events at a turn boundary that can refuse): the supervisor use case, the model-free numbers, and the ask for a turn-level event whose non-zero exit ends the run | **posted** 2026-12-10, [comment 7598320716](https://github.com/microsoft/FreeHand/issues/438#issuecomment-7598320716) |
| `freehand-headless-workdir.md` | hooks get `cwd: "/app"` in headless mode | not posted: already fixed upstream, #199 merged 2026-12-10 |
| `freehand-post-turn-headless.md` | `post_turn` never fires in headless mode | not posted: duplicate of #222, open, with a volunteer |

Both bugs were found here by building the integration and were then found in
the tracker before anything was filed. The independent confirmation on Linux
is one sentence in the #438 comment, which is the right amount of noise for a
repository with more than a hundred open issues. Related issue to watch:
#404, an observational `pre_turn`, which asks for the same boundary without
the authority to end a run.

Lesson for the next upstream report: search the tracker before writing the
issue text, not after.
