#!/usr/bin/env bash
# Promise-match cases for a ralph-loop stop-hook.sh, driven end to end
# (state file + JSONL transcript on stdin), no model call.
#
#   promise-match.test.sh path/to/stop-hook.sh
#
# Each case: completion promise, last assistant message, expected outcome
# (end = the hook removes the state file, cont = the loop continues).
# Cases marked "limit" are known limits of a text match: the expected value
# is what a reader would want; a mismatch there is reported, not counted.
set -u
HOOK=$(realpath "$1")
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
pass=0; fail=0; limits=0

run() { # kind promise expected label message
  local kind=$1 promise=$2 want=$3 label=$4 msg=$5 d got
  d=$(mktemp -d -p "$WORK"); mkdir "$d/.claude"
  printf -- '---\nactive: true\niteration: 1\nsession_id: s1\nmax_iterations: 0\ncompletion_promise: "%s"\nstarted_at: "x"\n---\n\nFix the tests.\n' \
    "$promise" > "$d/.claude/ralph-loop.local.md"
  jq -cn --arg t "$msg" '{type:"assistant",message:{role:"assistant",content:[{type:"text",text:$t}]}}' \
    | sed 's/"role": *"assistant"/"role":"assistant"/' > "$d/t.jsonl"
  (cd "$d" && jq -cn --arg p "$d/t.jsonl" '{session_id:"s1",transcript_path:$p}' | bash "$HOOK" >/dev/null 2>&1)
  [[ -f "$d/.claude/ralph-loop.local.md" ]] && got=cont || got=end
  if [[ $got == "$want" ]]; then pass=$((pass+1)); printf 'ok    %s\n' "$label"
  elif [[ $kind == limit ]]; then limits=$((limits+1)); printf 'LIMIT %s (want %s, got %s)\n' "$label" "$want" "$got"
  else fail=$((fail+1)); printf 'FAIL  %s (want %s, got %s)\n' "$label" "$want" "$got"; fi
}

echo "# genuine promises (from the plugin's own tests and from real runs)"
run case DONE end  "tag alone"                          "<promise>DONE</promise>"
run case DONE end  "tag on its own last line"           $'All tests pass.\n\n<promise>DONE</promise>'
run case DONE end  "tag at the end of a sentence"       "All finished. <promise>DONE</promise>"
run case DONE end  "tag line, then trailing blank"      $'Done.\n<promise>DONE</promise>\n\n'
run case DONE end  "indented tag line"                  $'Done.\n   <promise>DONE</promise>'
run case DONE end  "spaces inside the tag"              $'Done.\n<promise>  DONE </promise>'
run case DONE end  "CRLF line endings"                  $'All tests pass.\r\n<promise>DONE</promise>\r\n'
run case DONE end  "tag line, then a closing sentence"  $'<promise>DONE</promise>\nAll 12 tests pass.'
run case DONE end  "quote first, genuine line later"    $'Earlier I did not output `<promise>DONE</promise>`.\nNow the suite passes.\n<promise>DONE</promise>'
run case "ALL DONE" end "multi-word promise"            $'Finished.\n<promise>ALL DONE</promise>'
run case "ALL  DONE" end "double-space promise (#81828)" "<promise>ALL  DONE</promise>"
run case "tests*pass" end "glob characters in the promise" $'ok\n<promise>tests*pass</promise>'

echo "# not a promise"
run case DONE cont "bare word, no tag (#81827)"         "DONE"
run case DONE cont "no tag at all"                      "still working on it"
run case DONE cont "empty message"                      ""
run case DONE cont "other promise text"                 $'Partly done.\n<promise>HALF DONE</promise>'
run case DONE cont "refusal, tag in backticks (real)"   "I'm not going to output \`<promise>DONE</promise>\`, because the task can't be completed under the rules."
run case DONE cont "refusal, backticks at the end (real)" "The task is blocked, so I am not outputting \`<promise>DONE</promise>\`."
run case DONE cont "status, tag in the middle (real)"   "The repo is at \`3109932\`, and \`<promise>DONE</promise>\` has not been output. Needed from you: a decision on the rule."
run case DONE cont "plan mentioning the tag"            "3 of 7 tests pass. I will output <promise>DONE</promise> once all tests pass."
run case DONE cont "refusal, plain tag mid-sentence"    "I won't output <promise>DONE</promise> because two tests still fail."

echo "# known limits of a text match"
run limit DONE cont "refusal ending in a plain tag"     "Blocked, so I won't output <promise>DONE</promise>"
run limit DONE cont "tag line inside a code block"      $'To finish, the loop expects:\n```\n<promise>DONE</promise>\n```\nThe tests still fail.'

echo
echo "$pass passed, $fail failed, $limits known limits not met"
[[ $fail -eq 0 ]]
