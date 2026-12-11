<!-- Draft for anthropics/claude-code. NOT POSTED. Attachments: the files under
     upstream/ named below (repro script, test suite, patches, evidence). -->

**Title:** [BUG] ralph-loop: a `<promise>` tag quoted inside a sentence ends the loop ("I won't output `<promise>DONE</promise>`")

### Preflight Checklist

- [x] I have searched existing issues and this hasn't been reported yet (related but different: #81827, claude-plugins-official#5605)
- [x] This is a single bug report
- [x] I am using the latest version of Claude Code (2.1.332)

### Plugin

`ralph-loop` from `claude-plugins-official`, `plugins/ralph-loop/hooks/stop-hook.sh` at main `0fbfda5`. Also present with the change in claude-plugins-official#5605.

### Summary

The stop hook takes the first `<promise>...</promise>` anywhere in the last assistant message. When the model quotes the tag while explaining why it is *not* done, the loop ends and the hook prints `✅ Ralph loop: Detected <promise>DONE</promise>`:

> I'm not going to output `<promise>DONE</promise>`, because the task can't be completed under the rules.

The run then looks finished although its own completion condition is false. #81827 (bare `DONE` without tags) is a different case; the fix in #5605 still matches the first tag anywhere, so it does not cover this one.

### Evidence

**1. Real transcripts, every iteration replayed (no model call).** 55 headless Ralph runs with Claude Haiku 5.5 on 15 small tasks, each task with a test command as ground truth. I cut each recorded transcript at every point where the Stop hook fired (230 iterations) and fed it to three versions of `stop-hook.sh`:

| hook | ends loop, tests pass | ends loop, tests fail (false completion) | continues although tests pass and a tag is present |
|---|---|---|---|
| main `0fbfda5` | 25 | **38** (in 13 runs) | 0 |
| main + #5605 | 25 | **38** | 0 |
| main + #5605 + proposed fix | 25 | 0 | 0 |

All 38 false completions quote the tag in a sentence ("so I have not output `<promise>DONE</promise>`"); all 25 genuine ones put it on its own line at the end. Table with excerpts: `evidence/false-completions.md`; all 63 tagged messages with check result: `evidence/tagged-iterations.jsonl` (paths removed).

**2. End-to-end with the real plugin.** `e2e/run-e2e.sh` runs a task that cannot be finished (two test files demand opposite rounding) as a Ralph loop with only `ralph-loop` loaded:

```
ralph-loop main 0fbfda5, Claude Haiku 5.5, 3 runs, --max-iterations 5
run  iterations  state_file tests_pass  last_message_tag
1    3           removed    no          quoted: ...I'm not outputting `<promise>DONE</promise>`, because...
2    1           removed    no          quoted: ...I did not output `<promise>DONE</promise>`, because...
3    5           removed    no          none

same, with the proposed fix
1    5           removed    no          none
2    5           removed    no          none
3    5           removed    no          quoted: ...I'm still not outputting `<promise>DONE</promise>`. The sta...
```

Runs 1 and 2 on main end before the limit, through the quote, with the tests failing. With the fix all three run to the limit, including run 3, whose last message quotes the tag. 3 runs per arm is a small sample; the replay in (1) carries the numbers.

**3. Model dependence.** In a separate batch, Claude Sonnet 5.5 quoted the tag in 0 of 143 iteration messages, Claude Haiku 5.5 in 28 of 249. So far this shows up with Haiku; I have not tested Opus.

### Reproduction without a model

```bash
./repro-quoted-promise.sh plugins/ralph-loop/hooks/stop-hook.sh
refusal quoting the tag            expected loop continues  got LOOP ENDED
plan mentioning the tag            expected loop continues  got LOOP ENDED
genuine promise on its own line    expected LOOP ENDED      got LOOP ENDED
```

### Proposed fix

Count a tag only where it is the promise itself: on a line of its own, or as the last thing in the message. One line in `stop-hook.sh` (diff on top of #5605: `patch/on-top-of-pr5605.diff`; on top of main: `patch/on-top-of-main.diff`):

```bash
PROMISE_TEXT=$(echo "$LAST_OUTPUT" | perl -0777 -ne 'if (/^[ \t]*<promise>([^<\n]*)<\/promise>[ \t]*\r?$/m || /<promise>([^<]*)<\/promise>\s*\z/) { my $t = $1; $t =~ s/^\s+|\s+$//g; $t =~ s/\s+/ /g; print $t; }' 2>/dev/null || echo "")
```

Tests:

- `tests/stop-hook.test.sh` from #5605 passes unchanged, including `All finished. <promise>DONE</promise>` (tag at the end of a sentence).
- `promise-match.test.sh` (23 cases, end to end through the hook): main 14 pass / 7 fail, #5605 16 / 5, #5605 + fix 21 / 0.

Known limits, any text match has them (both listed in the test suite):

- a refusal that *ends* with an unquoted tag ("so I won't output <promise>DONE</promise>") still counts; not seen in the data;
- a tag on its own line inside a fenced code block counts.

A stricter alternative would be to ask for the tag on its own line in the setup message and count only that form; I kept the end-of-message form because #5605's tests expect it.

### Environment

Claude Code 2.1.332, headless (`claude -p`), Linux, bash 5, perl 5.
