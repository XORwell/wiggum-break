# Wiggum Break: the guard rules of guards/wiggum.yaml over one event log.
#
# Input: the events of one loop, slurped (`jq -s`), in log order.
# Arguments: --argjson idle N --argjson same N
# Output: {break, guard, message, signals, warnings}
#
# The signals are computed as ArcheFlow computes them
# (archeflow-core/src/guard/signals.rs), so that `archeflow guards check`
# with guards/wiggum.yaml gives the same verdict on the same log; the test
# suite checks this.

def of_type($t): map(select(.type == $t));
def of_type($a; $b): map(select(.type == $a or .type == $b));

# Checks in a row at the end of the log that failed with the same non-empty
# output hash as the last one.
def same_check_output_streak:
  of_type("check.result")
  | if length == 0 then 0
    else (last) as $l
    | if ($l.data.passed // false) or ($l.data.output_hash == null) then 0
      else reverse
        | reduce .[] as $c ({n: 0, on: true};
            if .on and (($c.data.passed // false) | not)
               and $c.data.output_hash == $l.data.output_hash
            then .n += 1 else .on = false end)
        | .n
      end
    end;

# Consecutive workspace states at the end of the log that equal the one before.
def unchanged_workspace_streak:
  [of_type("workspace.state")[] | .data.hash]
  | . as $h
  | [range(length - 1; 0; -1)]
  | reduce .[] as $i ({n: 0, on: true};
      if .on and $h[$i - 1] != null and $h[$i - 1] == $h[$i]
      then .n += 1 else .on = false end)
  | .n;

def check_fail_streak:
  of_type("check.result") | reverse
  | reduce .[] as $c ({n: 0, on: true};
      if .on and (($c.data.passed // false) | not) then .n += 1 else .on = false end)
  | .n;

# --- Optional patterns (off unless named in --argjson rules {...}) ---------
# They are not part of guards/wiggum.yaml; with no rules given the verdict is
# the one ArcheFlow computes.

# Message text with what changes between otherwise equal answers removed:
# numbers, commit hashes, whitespace, case.
def norm_message:
  ascii_downcase | gsub("[0-9a-f]{7,40}"; "#") | gsub("[0-9]+"; "0") | gsub("\\s+"; " ") | ltrimstr(" ") | rtrimstr(" ");

# Iterations in a row at the end whose final message is, normalized, the
# same as the last one.
def same_message_streak:
  [of_type("agent.complete")[] | (.data.message_tail // "") | norm_message]
  | if length == 0 or last == "" then 0
    else (last) as $l
    | reduce (reverse[]) as $x ({n: 0, on: true};
        if .on and $x == $l then .n += 1 else .on = false end)
    | .n end;

# The agent waits for a person: a question or a request for a decision at
# the end of its message. Inside a Ralph loop nobody answers.
def asks_human:
  (.data.message_tail // "") as $t
  | ($t | gsub("\\s+$"; "")) as $t
  | ($t | test("\\?$"))
    or ($t | test("(need|needs|needed|waiting for|requires?|blocked on)[^.\\n]{0,60}\\b(decision|input|confirmation|answer|approval|guidance|clarification|choice)\\b"; "i"))
    or ($t | test("\\b(please|could you|can you)\\s+(confirm|decide|choose|pick|let me know|tell me|clarify|approve)"; "i"))
    or ($t | test("\\b(let me know|tell me) (if|whether|which|how|what)\\b"; "i"))
    or ($t | test("\\bdo you want me to\\b"; "i"))
    or ($t | test("\\b(needed|required) from you\\b|\\byour (decision|call|choice|input|confirmation)\\b"; "i"))
    or ($t | test("\\b(until|once|after|before) you (pick|choose|decide|confirm|answer|reply|edit|change)\\b"; "i"))
    or ($t | test("\\bonce (this|that|one of these|it) is (decided|confirmed|answered)\\b"; "i"));

# Empty messages (a turn that ended on a tool call) neither count nor break
# the streak.
def asks_human_streak:
  [of_type("agent.complete")[] | select((.data.message_tail // "") | test("\\S"))] | reverse
  | reduce .[] as $a ({n: 0, on: true};
      if .on and ($a | asks_human) then .n += 1 else .on = false end)
  | .n;

# Number of passing tests in a check output: unittest, pytest, jest/vitest.
# null when the output shows no counts.
def passed_count:
  (.data.output_tail // "") as $o
  | if ($o | test("Ran [0-9]+ tests?")) then
      ($o | [match("Ran ([0-9]+) tests?"; "g")] | last | .captures[0].string | tonumber) as $ran
      | ($o | [match("(failures|errors)=([0-9]+)"; "g") | .captures[1].string | tonumber] | add // 0) as $bad
      | ($o | [match("skipped=([0-9]+)"; "g") | .captures[0].string | tonumber] | add // 0) as $skip
      | ([$ran - $bad - $skip, 0] | max)
    # The condition is the match below, with a blank after the colon: an
    # earlier `Tests:\s.*` also accepted a line break there, the match then
    # found nothing and `tonumber` failed on null (the whole verdict was lost).
    elif ($o | test("Tests:[ \\t][^\\n]*?[0-9]+ passed")) then
      ($o | [match("Tests:[^\\n]*?([0-9]+) passed"; "g")] | last | .captures[0].string | tonumber)
    elif ($o | test("[0-9]+ passed")) then
      ($o | [match("([0-9]+) passed"; "g")] | last | .captures[0].string | tonumber)
    elif ($o | test("[0-9]+ (failed|errors?)")) then 0
    else null end;

# Failing checks in a row at the end that did not raise the number of passing
# tests above the best seen before them. null when the last check shows no
# counts (the rule then stays silent).
def no_count_gain_streak:
  [of_type("check.initial", "check.result")[] | {passed: (.data.passed // false), c: passed_count}] as $cs
  | if ($cs | length) == 0 or ($cs | last | .c) == null then null
    else
      [range(0; $cs | length) as $i
       | {fail: ($cs[$i].passed | not), c: $cs[$i].c,
          best_before: ([$cs[:$i][] | .c | select(. != null)] | max)}] as $r
      | ($r | reverse) as $rev
      | reduce $rev[] as $x ({n: 0, on: true};
          if .on and $x.fail and $x.c != null and $x.best_before != null and $x.c <= $x.best_before
          then .n += 1 else .on = false end)
      | .n
    end;

# The state after each iteration: working tree hash and check output hash,
# with the baseline (iteration 0, check.initial) first.
def states:
  (of_type("workspace.state") | map({key: (.data.iteration | tostring), value: .data.hash}) | from_entries) as $ws
  | [of_type("check.initial", "check.result")[]
     | {fail: ((.data.passed // false) | not),
        ws: $ws[.data.iteration | tostring], out: .data.output_hash}];

# Iterations in a row at the end that failed and went back to a state seen
# earlier in the loop (A, B, A, B; also A, A, A, which no_progress already
# covers). A state without a working tree hash is never a repeat.
def cycle_streak:
  states as $s
  | [range(0; $s | length) as $k
     | $s[$k] as $x
     | $x + {seen: ($x.ws != null and ([$s[:$k][] | select(.ws == $x.ws and .out == $x.out)] | length > 0))}]
  | reverse
  | reduce .[] as $x ({n: 0, on: true};
      if .on and $x.fail and $x.seen then .n += 1 else .on = false end)
  | .n;

($ARGS.named.rules // {}) as $rules
| . as $ev
| ({
    iterations: ($ev | of_type("loop.iteration") | length),
    unchanged_workspace_streak: ($ev | unchanged_workspace_streak),
    same_check_output_streak: ($ev | same_check_output_streak),
    check_fail_streak: ($ev | check_fail_streak)
  }
  + (if $rules.same_message then {same_message_streak: ($ev | same_message_streak)} else {} end)
  + (if $rules.asks_human then {asks_human_streak: ($ev | asks_human_streak)} else {} end)
  + (if $rules.no_count_gain then {no_count_gain_streak: ($ev | no_count_gain_streak)} else {} end)
  + (if $rules.cycle then {cycle_streak: ($ev | cycle_streak)} else {} end))
  as $s
| ($ev | of_type("check.result") | (last // null) | if . == null then true else (.data.passed // false) end) as $last_passed
| ($ev | of_type("agent.complete") | last // null) as $agent
| ($ev | of_type("check.result") | last // null) as $check
| [
    if $s.unchanged_workspace_streak >= $idle and $s.same_check_output_streak >= $idle then
      {guard: "wiggum:no_progress",
       message: "No progress: working tree and check output unchanged for \($s.unchanged_workspace_streak) turns"}
    else empty end,
    if $s.same_check_output_streak >= $same then
      {guard: "wiggum:same_failure",
       message: "The check failed \($s.same_check_output_streak) times in a row with the same output"}
    else empty end,
    if $rules.same_message and ($last_passed | not)
       and $s.same_message_streak >= $rules.same_message.turns then
      {guard: "wiggum:same_message",
       message: "The agent gave the same answer \($s.same_message_streak) times in a row and the check still fails"}
    else empty end,
    if $rules.asks_human and ($last_passed | not)
       and $s.asks_human_streak >= $rules.asks_human.turns then
      {guard: "wiggum:asks_human",
       message: "The agent has asked for a person's decision \($s.asks_human_streak) times in a row; nobody answers inside the loop"}
    else empty end,
    if $rules.no_count_gain and $s.no_count_gain_streak != null
       and $s.no_count_gain_streak >= $rules.no_count_gain.turns then
      {guard: "wiggum:no_count_gain",
       message: "The number of passing tests has not risen for \($s.no_count_gain_streak) checks"}
    else empty end,
    if $rules.cycle and ($last_passed | not)
       and $s.cycle_streak >= $rules.cycle.turns then
      {guard: "wiggum:cycle",
       message: "The working tree and check output went back to an earlier state \($s.cycle_streak) times in a row"}
    else empty end
  ] as $fired
| [
    if $agent != null and ($agent.data.promised // false) and $check != null
       and $check.data.iteration == $agent.data.iteration
       and (($check.data.passed // false) | not) then
      {guard: "wiggum:unverified_promise",
       message: (if ($agent.data.promised_strict // false)
                 then "The completion promise was given, but the check fails"
                 else "The promise tag was only quoted, not given, and the check fails; ralph-loop 1.0.1 still ends the loop on it" end)}
    else empty end
  ] as $warnings
| {
    break: ($fired | length > 0),
    guard: ($fired[0].guard // null),
    message: ($fired[0].message // null),
    fired: $fired,
    warnings: $warnings,
    signals: $s
  }
