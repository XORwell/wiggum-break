<!-- Posted 2026-11-30 on anthropics/claude-plugins-official#5605:
     https://github.com/anthropics/claude-plugins-official/pull/5605#issuecomment-7274293432 -->

Thanks for tightening the promise match. One related case is still open with this change: the first `<promise>` tag *anywhere* in the message counts, so a tag the model quotes while saying it is **not** done ends the loop:

> I'm not going to output `<promise>DONE</promise>` because the tests still fail.

This is different from #81827 / #449 (no tag at all, bare `DONE`). The `-ne` fix here handles that case, but a quoted tag is still a real tag, so it matches.

**Evidence.** I replayed 230 iterations of real headless Ralph runs (Claude Haiku 5.5, 15 small tasks, each with a test command as ground truth) through three versions of `stop-hook.sh`:

| hook | ends loop, tests pass | ends loop, tests fail (false completion) |
|---|---|---|
| main `0fbfda5` | 25 | 38 (in 13 of 55 runs) |
| this PR (`a310cc1`) | 25 | 38 |
| this PR + fix below | 25 | 0 |

All 38 false completions quote the tag inside a sentence ("so I have not output `<promise>DONE</promise>`"); all 25 genuine ones put it on its own line at the end. In a separate batch Claude Sonnet 5.5 quoted the tag in 0 of 143 iteration messages, Haiku in 28 of 249, so this mostly shows up with smaller models.

**Reproduction without a model** (run from `plugins/ralph-loop`):

```bash
#!/usr/bin/env bash
# usage: repro.sh path/to/stop-hook.sh
set -u; HOOK=$(realpath "$1"); WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
run() {
  local d; d=$(mktemp -d -p "$WORK"); mkdir "$d/.claude"
  printf -- '---\nactive: true\niteration: 1\nsession_id: s1\nmax_iterations: 8\ncompletion_promise: "DONE"\nstarted_at: "x"\n---\n\nFix the tests.\n' > "$d/.claude/ralph-loop.local.md"
  jq -cn --arg t "$2" '{type:"assistant",message:{role:"assistant",content:[{type:"text",text:$t}]}}' > "$d/t.jsonl"
  (cd "$d" && jq -cn --arg p "$d/t.jsonl" '{session_id:"s1",transcript_path:$p}' | bash "$HOOK" >/dev/null 2>&1)
  [[ -f "$d/.claude/ralph-loop.local.md" ]] && r="loop continues" || r="LOOP ENDED"
  printf '%-34s expected %-15s got %s\n' "$1" "$3" "$r"
}
run "refusal quoting the tag" "I'm not going to output \`<promise>DONE</promise>\` because the tests still fail." "loop continues"
run "plan mentioning the tag" "3 of 7 tests pass. I will output <promise>DONE</promise> once all tests pass." "loop continues"
run "genuine promise on its own line" $'All tests pass.\n\n<promise>DONE</promise>' "LOOP ENDED"
```

On this PR:

```
refusal quoting the tag            expected loop continues  got LOOP ENDED
plan mentioning the tag            expected loop continues  got LOOP ENDED
genuine promise on its own line    expected LOOP ENDED      got LOOP ENDED
```

**Proposed fix**, one line on top of this PR: count a tag only where it is the promise itself, on a line of its own or as the last thing in the message.

```diff
-  PROMISE_TEXT=$(echo "$LAST_OUTPUT" | perl -0777 -ne 'if (/<promise>(.*?)<\/promise>/s) { my $t = $1; $t =~ s/^\s+|\s+$//g; $t =~ s/\s+/ /g; print $t; }' 2>/dev/null || echo "")
+  PROMISE_TEXT=$(echo "$LAST_OUTPUT" | perl -0777 -ne 'if (/^[ \t]*<promise>([^<\n]*)<\/promise>[ \t]*\r?$/m || /<promise>([^<]*)<\/promise>\s*\z/) { my $t = $1; $t =~ s/^\s+|\s+$//g; $t =~ s/\s+/ /g; print $t; }' 2>/dev/null || echo "")
```

With it, all three cases above behave as expected, and `tests/stop-hook.test.sh` from this PR still passes, including `All finished. <promise>DONE</promise>`.

Known limits, which any text match has: a refusal that *ends* with an unquoted tag ("so I won't output <promise>DONE</promise>") still counts (not seen in the data), and a tag on its own line inside a fenced code block counts. A stricter option would be to ask for the tag on its own line in the setup message and accept only that form; I kept the end-of-message form because this PR's tests expect it.

Happy to add these cases to `tests/stop-hook.test.sh` if that helps.
