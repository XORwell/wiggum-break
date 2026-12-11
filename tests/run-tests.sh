#!/bin/bash
# Tests of the Wiggum Break plugin. No model calls.
#
#   tests/run-tests.sh            all tests
#
# 1. eval.jq on synthetic logs (expected verdicts written by hand);
# 2. eval.jq against `archeflow guards check` with guards/wiggum.yaml on every
#    prefix of every recorded first-round log (results/, or the export in
#    data/runs/; skipped without the binary);
# 3. the hook end to end: a scripted Ralph loop with a fake ralph-loop state
#    file, real git working trees and a real check command.

set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PLUGIN="$ROOT/plugin/wiggum-break"
EVAL="$PLUGIN/scripts/eval.jq"
HOOK="$PLUGIN/scripts/wiggum.sh"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
PASS=0 FAIL=0

# Recorded logs: the raw runs in results/ or, without them (or with
# WIGGUM_TEST_LOGS=export), the first-round runs of the export in data/runs/.
LOGS="$ROOT/results"
if [[ "${WIGGUM_TEST_LOGS:-}" == export ]] || ! compgen -G "$LOGS/*/events/*.jsonl" >/dev/null; then
  if [[ -f "$ROOT/data/runs/round1.jsonl" ]]; then
    LOGS="$TMP/logs"
    while IFS= read -r line; do
      id=$(jq -r .run_id <<<"$line")
      mkdir -p "$LOGS/$id/events"
      jq -c '.events[]' <<<"$line" >"$LOGS/$id/events/$id.jsonl"
    done <"$ROOT/data/runs/round1.jsonl"
  fi
fi

ok() { PASS=$((PASS + 1)); }
bad() { FAIL=$((FAIL + 1)); echo "FAIL: ${HOOK_PASS:+[$HOOK_PASS] }$*"; }
expect() { # name actual expected
  if [[ "$2" == "$3" ]]; then ok; else bad "$1: got [$2], want [$3]"; fi
}

verdict() { # log [idle same] -> "break guard"
  jq -s -c --argjson idle "${2:-2}" --argjson same "${3:-3}" -f "$EVAL" "$1" |
    jq -r '"\(.break) \(.guard // "-")"'
}

# --- 1. synthetic logs ------------------------------------------------------
# Line format: w:<hash>  workspace.state     c:<pass|fail>:<hash|->  check.result
#              a:<promised>:<strict>  agent.complete      i  loop.iteration
synth() { # name lines...
  local f="$TMP/$1.jsonl" n=0 it=0 x
  shift
  : >"$f"
  for x in "$@"; do
    n=$((n + 1))
    case $x in
      i) it=$((it + 1)); jq -cn --argjson n $n --argjson i $it '{seq:$n,type:"loop.iteration",data:{iteration:$i}}' ;;
      w:*) jq -cn --argjson n $n --argjson i $it --arg h "${x#w:}" '{seq:$n,type:"workspace.state",data:{iteration:$i,hash:(if $h=="-" then null else $h end)}}' ;;
      c:*)
        IFS=: read -r _ st h <<<"$x"
        jq -cn --argjson n $n --argjson i $it --arg st "$st" --arg h "$h" \
          '{seq:$n,type:"check.result",data:{iteration:$i,passed:($st=="pass"),output_hash:(if $h=="-" then null else $h end)}}' ;;
      a:*)
        IFS=: read -r _ p s <<<"$x"
        jq -cn --argjson n $n --argjson i $it --argjson p "$p" --argjson s "$s" '{seq:$n,type:"agent.complete",data:{iteration:$i,promised:$p,promised_strict:$s}}' ;;
    esac >>"$f"
  done
  echo "$f"
}

# idle agent, same failure: no_progress after two idle turns
L=$(synth idle w:A i a:false:false w:A c:fail:X i a:false:false w:A c:fail:X)
expect "idle 2 turns" "$(verdict "$L")" "true wiggum:no_progress"
L=$(synth idle1 w:A i a:false:false w:A c:fail:X)
expect "idle 1 turn" "$(verdict "$L")" "false -"
# progress only in the check output (git-ignored files): no break
L=$(synth ignored w:A i w:A c:fail:X1 i w:A c:fail:X2 i w:A c:fail:X3 i w:A c:fail:X4)
expect "check output moves" "$(verdict "$L")" "false -"
# tree changes but the check says the same: same_failure at 3
L=$(synth churn w:A i w:B c:fail:X i w:C c:fail:X)
expect "churn 2" "$(verdict "$L")" "false -"
L=$(synth churn3 w:A i w:B c:fail:X i w:C c:fail:X i w:D c:fail:X)
expect "churn 3" "$(verdict "$L")" "true wiggum:same_failure"
# a passing check resets everything
L=$(synth passed w:A i w:A c:fail:X i w:A c:pass:X)
expect "pass" "$(verdict "$L")" "false -"
# silent check (no output hash) never counts as "the same output"
L=$(synth silent w:A i w:A c:fail:- i w:A c:fail:- i w:A c:fail:-)
expect "silent check" "$(verdict "$L")" "false -"
# no check at all: no break, however idle
L=$(synth nocheck w:A i w:A i w:A i w:A i w:A)
expect "no check" "$(verdict "$L")" "false -"
# thresholds are parameters
L=$(synth idle3 w:A i w:A c:fail:X i w:A c:fail:X)
expect "idle_turns 3" "$(verdict "$L" 3 3)" "false -"
# the idle streak must be at the end
L=$(synth recovered w:A i w:A c:fail:X i w:A c:fail:X i w:B c:fail:Y)
expect "recovered" "$(verdict "$L")" "false -"
# warnings for an unverified promise
L=$(synth quoted w:A i a:true:false w:A c:fail:X)
expect "quoted promise warn" "$(jq -s -r --argjson idle 2 --argjson same 3 -f "$EVAL" "$L" | jq -r '.warnings[0].guard')" "wiggum:unverified_promise"
L=$(synth genuine w:A i a:true:true w:B c:pass:X)
expect "verified promise" "$(jq -s -c --argjson idle 2 --argjson same 3 -f "$EVAL" "$L" | jq -c '.warnings')" "[]"

# optional pattern cycle: the loop goes back to an earlier state
cyc() { # log -> "break guard cycle_streak"
  jq -s -c --argjson idle 2 --argjson same 3 --argjson rules '{"cycle":{"turns":2}}' -f "$EVAL" "$1" |
    jq -r '"\(.break) \(.guard // "-") \(.signals.cycle_streak)"'
}
cycle_log() { # name, then pairs ws:out per iteration starting at the baseline; out "pass" = passed
  local f="$TMP/$1.jsonl" i=0 x ws out
  shift
  : >"$f"
  for x in "$@"; do
    ws=${x%%:*} out=${x#*:}
    jq -cn --argjson i $i --arg h "$ws" '{type:"workspace.state",data:{iteration:$i,hash:(if $h=="-" then null else $h end)}}' >>"$f"
    jq -cn --argjson i $i --arg o "$out" \
      '{type:(if $i==0 then "check.initial" else "check.result" end),
        data:{iteration:$i,passed:($o=="pass"),output_hash:(if $o=="pass" then "P" else $o end)}}' >>"$f"
    i=$((i + 1))
  done
  echo "$f"
}
expect "cycle A,B,A,B" "$(cyc "$(cycle_log cyc1 A:X B:Y A:X B:Y)")" "true wiggum:cycle 2"
expect "cycle A,B,A" "$(cyc "$(cycle_log cyc2 A:X B:Y A:X)")" "false - 1"
expect "cycle A,B,C,A,B" "$(cyc "$(cycle_log cyc3 A:X B:Y C:Z A:X B:Y)")" "true wiggum:cycle 2"
expect "cycle new output" "$(cyc "$(cycle_log cyc4 A:X B:Y A:X B:Z)")" "false - 0"
expect "cycle passes" "$(cyc "$(cycle_log cyc5 A:X B:Y A:X B:pass)")" "false - 0"
expect "cycle no tree hash" "$(cyc "$(cycle_log cyc6 -:X -:Y -:X -:Y)")" "false - 0"
expect "cycle off by default" "$(jq -s -c --argjson idle 2 --argjson same 3 -f "$EVAL" "$TMP/cyc1.jsonl" | jq -c '[.break, (.signals | has("cycle_streak"))]')" "[false,false]"

# --- 2. agreement with ArcheFlow on recorded logs -----------------------------
AF="${ARCHEFLOW_BIN:-$HOME/projects/archeflow-next/target/release/archeflow}"
if [[ -x "$AF" ]] && compgen -G "$LOGS/*/events/*.jsonl" >/dev/null; then
  compared=0
  for log in "$LOGS"/*/events/*.jsonl; do
    run=$(basename "$log" .jsonl)
    # The plugin hashes check output with durations removed.
    jq -c 'if .type == "check.result" or .type == "check.initial"
           then .data.output_hash = (.data.output_hash_norm // .data.output_hash) else . end
           | select(.type != "wiggum.break" and .type != "guard.warning")' "$log" >"$TMP/full.jsonl"
    total=$(grep -c . "$TMP/full.jsonl")
    for n in $(seq 1 "$total"); do
      [[ "$(sed -n "${n}p" "$TMP/full.jsonl" | jq -r .type)" == check.result ]] || continue
      mkdir -p "$TMP/af"
      head -n "$n" "$TMP/full.jsonl" >"$TMP/af/$run.jsonl"
      mine=$(verdict "$TMP/af/$run.jsonl")
      theirs=$("$AF" guards check "$run" --events-dir "$TMP/af" --defaults none \
        --guards "$ROOT/guards/wiggum.yaml" --project-guards "$TMP/none" --format json |
        jq -r '"\(.decision != null) \(.decision.guard // "-")"')
      compared=$((compared + 1))
      expect "archeflow $run@$n" "$mine" "$theirs"
    done
  done
  echo "compared with archeflow on $compared log prefixes"
else
  echo "skipped: agreement with archeflow (binary or results missing)"
fi

# --- 2b. the Rust binary against eval.jq --------------------------------------
# `wiggum eval` must print what `jq -s -c -f eval.jq` prints, byte for byte,
# and fail on the same inputs. Build it with `cargo build --release` in cli/.
WB="${WIGGUM_BIN:-$ROOT/cli/target/release/wiggum}"
RULES_DEFAULT='{"same_message":{"turns":3},"asks_human":{"turns":2},"no_count_gain":{"turns":3},"cycle":{"turns":2}}'
RULES_EAGER='{"same_message":{"turns":1},"asks_human":{"turns":1},"no_count_gain":{"turns":1},"cycle":{"turns":1}}'
both() { # log idle same [rules] -> "<stdout>|ok" or "|error"
  local r=() o
  [[ -n "${4:-}" ]] && r=(--argjson rules "$4")
  o=$(jq -s -c --argjson idle "$2" --argjson same "$3" "${r[@]}" -f "$EVAL" "$1" 2>/dev/null) && o+="|ok" || o="|error"
  printf '%s\n' "$o"
  [[ -n "${4:-}" ]] && r=(--rules "$4")
  o=$("$WB" eval --idle "$2" --same "$3" "${r[@]}" "$1" 2>/dev/null) && o+="|ok" || o="|error"
  printf '%s\n' "$o"
}
parity() { # name log [idle same rules]
  local out
  out=$(both "$2" "${3:-2}" "${4:-3}" "${5:-}")
  expect "rust $1" "$(sed -n 2p <<<"$out")" "$(sed -n 1p <<<"$out")"
}
if [[ -x "$WB" ]]; then
  for f in "$TMP"/*.jsonl; do
    for r in "" "$RULES_DEFAULT" "$RULES_EAGER"; do
      parity "synthetic $(basename "$f") ${r:0:20}" "$f" 2 3 "$r"
    done
    parity "synthetic $(basename "$f") idle 3" "$f" 3 3
  done

  # Texts for the optional patterns: the regexes of eval.jq against Rust's.
  E="$TMP/rust-edge"
  mkdir -p "$E"
  msgs=(
    $'Which option should I take?\n\n' 'I need your decision on the rounding mode.'
    'Please confirm which file wins.' 'Do you want me to delete the test?'
    "Fixed it in commit 3fa9c2e1, 12 tests left." "Fixed it in commit 9ab01cd2, 7 tests left."
    '' $'  \n\t' $'Waiting for your input? ' 'Let me know whether the old API stays.'
    'Once this is decided I will continue.' 'ÄÖÜ STRASSE? ẞ' 'All tests pass now.'
  )
  outs=(
    $'Ran 5 tests in 0.1s\n\nFAILED (failures=2)' $'Ran 5 tests\nFAILED (failures=1, errors=1, skipped=1)'
    '3 passed, 1 failed in 0.2s' 'Tests:       1 failed, 4 passed, 5 total' $'Tests:\n 5 passed'
    '2 failed' 'no counts here' 'Ran 99999999999999999999 tests' '4 passed' '4 passed' '1 error'
    $'Tests:\t9 passed\nTests: 2 passed' ''
  )
  {
    jq -cn '{type:"check.initial",data:{iteration:0,passed:false,output_tail:"Ran 4 tests\nFAILED (failures=4)"}}'
    for i in "${!msgs[@]}"; do
      jq -cn --argjson i "$((i + 1))" --arg m "${msgs[$i]}" --arg o "${outs[$i]}" '
        {type:"loop.iteration",data:{iteration:$i}},
        {type:"agent.complete",data:{iteration:$i,message_tail:$m,promised:($i==3),promised_strict:false}},
        {type:"workspace.state",data:{iteration:$i,hash:"W\($i % 3)"}},
        {type:"check.result",data:{iteration:$i,passed:false,output_hash:"H\($i % 2)",output_tail:$o}}'
    done
  } >"$E/texts.jsonl"
  # every prefix that ends with a check, so each streak is compared as it grows
  total=$(grep -c . "$E/texts.jsonl")
  for n in $(seq 1 "$total"); do
    [[ "$(sed -n "${n}p" "$E/texts.jsonl" | jq -r .type)" == check.result ]] || continue
    head -n "$n" "$E/texts.jsonl" >"$E/p.jsonl"
    for r in "$RULES_DEFAULT" "$RULES_EAGER"; do
      parity "texts@$n ${r:15:5}" "$E/p.jsonl" 2 3 "$r"
    done
  done
  # malformed input: both must fail, or both must give the same verdict
  printf '%s\n' '{"type":"check.result","data":3}' >"$E/m1.jsonl"
  printf '%s\n' '"just a string"' >"$E/m2.jsonl"
  printf '%s\n' 'null' '{"type":"check.result","data":{"passed":false,"output_hash":1}}' \
    '{"type":"check.result","data":{"passed":false,"output_hash":1.0}}' \
    '{"type":"check.result","data":{"passed":false,"output_hash":1}}' >"$E/m3.jsonl"
  printf '%s\n' '{"type":"agent.complete","data":{"message_tail":42}}' >"$E/m4.jsonl"
  printf '%s\n' '{"type":"agent.complete","data":"x"}' >"$E/m5.jsonl"
  printf '%s\n' '{"type":"loop.iteration"' >"$E/m6.jsonl"
  for m in m1 m2 m3 m4 m5 m6; do
    parity "malformed $m" "$E/$m.jsonl"
    parity "malformed $m rules" "$E/$m.jsonl" 2 3 "$RULES_EAGER"
  done
  parity "threshold null" "$E/m3.jsonl" null null
  parity "threshold string" "$E/m3.jsonl" '"2"' '"3"'
  parity "rules without turns" "$E/texts.jsonl" 2 3 '{"same_message":true,"asks_human":{},"no_count_gain":{"turns":null}}'
  parity "rules not an object" "$E/texts.jsonl" 2 3 '[1]'

  # the recorded runs, every prefix that ends with a check
  if compgen -G "$LOGS/*/events/*.jsonl" >/dev/null; then
    rcompared=0
    for log in "$LOGS"/*/events/*.jsonl; do
      total=$(grep -c . "$log")
      for n in $(seq 1 "$total"); do
        [[ "$(sed -n "${n}p" "$log" | jq -r .type)" == check.result ]] || continue
        head -n "$n" "$log" >"$E/r.jsonl"
        parity "recorded $(basename "$log")@$n" "$E/r.jsonl"
        parity "recorded $(basename "$log")@$n rules" "$E/r.jsonl" 2 3 "$RULES_DEFAULT"
        rcompared=$((rcompared + 1))
      done
    done
    echo "compared the Rust binary with eval.jq on $rcompared recorded log prefixes"
  fi

  # --- 2c. output_cycle: a rule of the binary only (not in eval.jq) -----------
  # The check output goes back to an earlier failure with another output in
  # between, twice in a row. The tree is not looked at ("-": no tree hash).
  oc() { # log -> "break guard output_cycle_streak"
    "$WB" eval --rules '{"output_cycle":{"turns":2}}' "$1" |
      jq -r '"\(.break) \(.guard // "-") \(.signals.output_cycle_streak)"'
  }
  expect "2c X,A,B,A" "$(oc "$(cycle_log oc1 1:X 2:A 3:B 4:A)")" "false - 1"
  expect "2c X,A,B,A,B commits every turn" "$(oc "$(cycle_log oc2 1:X 2:A 3:B 4:A 5:B)")" "true wiggum:output_cycle 2"
  expect "2c no tree hash" "$(oc "$(cycle_log oc3 -:X -:A -:B -:A -:B)")" "true wiggum:output_cycle 2"
  expect "2c A,B,B,A,A" "$(oc "$(cycle_log oc4 1:A 2:B 3:B 4:A 5:A)")" "true wiggum:output_cycle 2"
  expect "2c period three" "$(oc "$(cycle_log oc5 1:A 2:B 3:C 4:A 5:B)")" "true wiggum:output_cycle 2"
  expect "2c new output ends it" "$(oc "$(cycle_log oc6 1:A 2:B 3:A 4:B 5:C)")" "false - 0"
  expect "2c every output new" "$(oc "$(cycle_log oc7 1:A 2:B 3:C 4:D 5:E)")" "false - 0"
  expect "2c passes" "$(oc "$(cycle_log oc8 1:A 2:B 3:A 4:B 5:pass)")" "false - 0"
  expect "2c constant output is same_failure's" "$(oc "$(cycle_log oc9 1:A 2:A 3:A 4:A)")" "true wiggum:same_failure 0"
  expect "2c off by default" "$("$WB" eval "$TMP/oc2.jsonl" | jq -c '[.break, (.signals | has("output_cycle_streak"))]')" "[false,false]"
  expect "2c cycle misses the committing loop" \
    "$("$WB" eval --rules '{"cycle":{"turns":2}}' "$TMP/oc2.jsonl" | jq -r .break)" "false"
  expect "2c eval.jq does not know the rule" \
    "$(jq -s -c --argjson idle 2 --argjson same 3 --argjson rules '{"output_cycle":{"turns":2}}' -f "$EVAL" "$TMP/oc2.jsonl" | jq -c '[.break, (.signals | has("output_cycle_streak"))]')" "[false,false]"
  # The recorded loops that went back and forth (round 2, Sonnet on
  # `oscillate`, a commit in every turn): the frozen rules never fire, the
  # rule fires first after iteration 4.
  if [[ -f "$ROOT/data/runs/round2.jsonl" ]]; then
    first_fire() { # log rules -> first iteration at which the verdict is a break, or "never"
      local n total
      total=$(grep -c . "$1")
      for n in $(seq 1 "$total"); do
        [[ "$(sed -n "${n}p" "$1" | jq -r .type)" == check.result ]] || continue
        if [[ "$(head -n "$n" "$1" | "$WB" eval ${2:+--rules "$2"} | jq -r .break)" == true ]]; then
          sed -n "${n}p" "$1" | jq -r .data.iteration
          return
        fi
      done
      echo never
    }
    osc=0
    for id in oscillate-sonnet-shadow-fixed-r1 oscillate-sonnet-shadow-fixed-r2 \
      oscillate-sonnet-enforce-fixed-r1 oscillate-sonnet-enforce-fixed-handoff-r1; do
      jq -c --arg id "$id" 'select(.run_id == $id) | .events[]' "$ROOT/data/runs/round2.jsonl" >"$E/osc.jsonl"
      expect "2c recorded $id is there" "$(jq -s 'map(select(.type == "check.result")) | length' "$E/osc.jsonl")" "8"
      expect "2c recorded $id frozen rules" "$(first_fire "$E/osc.jsonl" "")" "never"
      expect "2c recorded $id cycle" "$(first_fire "$E/osc.jsonl" '{"cycle":{"turns":2}}')" "never"
      expect "2c recorded $id output_cycle" "$(first_fire "$E/osc.jsonl" '{"output_cycle":{"turns":2}}')" "4"
      osc=$((osc + 1))
    done
    echo "output_cycle on $osc recorded loops that went back and forth"
  fi

  # --- 2h. first_repeat: a rule of the binary only (not in eval.jq) -----------
  # An iteration leaves the working tree and the failing check where an
  # earlier iteration left them. The baseline (the first pair of cycle_log)
  # is not a state. The frozen rules are switched off to see the rule alone.
  FR='{"first_repeat":{"turns":1}}'
  fr() { # log -> "break guard first_repeat_streak"
    "$WB" eval --idle 1000000000 --same 1000000000 --rules "$FR" "$1" |
      jq -r '"\(.break) \(.guard // "-") \(.signals.first_repeat_streak)"'
  }
  expect "2h nothing changes after iteration 1" "$(fr "$(cycle_log fr1 0:X A:Y A:Y)")" "true wiggum:first_repeat 1"
  expect "2h the repeat need not be the iteration before" "$(fr "$(cycle_log fr2 0:X A:Y B:Z C:W A:Y)")" "true wiggum:first_repeat 1"
  expect "2h two repeats in a row" "$(fr "$(cycle_log fr3 0:X A:Y B:Z A:Y B:Z)")" "true wiggum:first_repeat 2"
  expect "2h the baseline is not a state" "$(fr "$(cycle_log fr4 0:X 0:X)")" "false - 0"
  expect "2h cycle counts the baseline" \
    "$("$WB" eval --idle 1000000000 --same 1000000000 --rules '{"cycle":{"turns":1}}' "$TMP/fr4.jsonl" | jq -r '"\(.break) \(.guard)"')" "true wiggum:cycle"
  expect "2h same tree, new output" "$(fr "$(cycle_log fr5 0:X A:Y A:Z)")" "false - 0"
  expect "2h same output, new tree" "$(fr "$(cycle_log fr6 0:X A:Y B:Y)")" "false - 0"
  expect "2h a new state ends it" "$(fr "$(cycle_log fr7 0:X A:Y A:Y B:Z)")" "false - 0"
  expect "2h a passing check has no state" "$(fr "$(cycle_log fr8 0:X A:pass A:pass)")" "false - 0"
  expect "2h no tree hash" "$(fr "$(cycle_log fr9 0:X -:Y -:Y)")" "false - 0"
  expect "2h off by default" "$("$WB" eval "$TMP/fr1.jsonl" | jq -c '[.break, (.signals | has("first_repeat_streak"))]')" "[false,false]"
  expect "2h next to the frozen rules" "$("$WB" eval --rules "$FR" "$TMP/fr1.jsonl" | jq -r '"\(.break) \(.guard)"')" "true wiggum:first_repeat"
  expect "2h eval.jq does not know the rule" \
    "$(jq -s -c --argjson idle 2 --argjson same 3 --argjson rules "$FR" -f "$EVAL" "$TMP/fr1.jsonl" | jq -c '[.break, (.signals | has("first_repeat_streak"))]')" "[false,false]"
  expect "2h replay names the rule" "$("$WB" replay --json --rules "$FR" "$TMP/fr1.jsonl" | jq -c '[.params.rules, (.loops[0] | .stop_at, .guard)]')" \
    '[{"first_repeat":{"turns":1}},2,"wiggum:first_repeat"]'
  # On the recorded loops the rule is an addition: with it no loop is
  # stopped later than without it, and whatever the frozen rules stop is
  # stopped. Without it the replay is as before.
  for f in round2 round3; do
    [[ -f "$ROOT/data/runs/$f.jsonl" ]] || continue
    expect "2h recorded $f: never later than the frozen rules" \
      "$(jq -n --argjson a "$("$WB" replay --json "$ROOT/data/runs/$f.jsonl")" --argjson b "$("$WB" replay --json --rules "$FR" "$ROOT/data/runs/$f.jsonl")" \
        '[range(0; $a.loops | length) as $i | [$a.loops[$i].stop_at, $b.loops[$i].stop_at] | select(.[0] != null and (.[1] == null or .[1] > .[0]))] | length')" "0"
    expect "2h recorded $f: stops some loops earlier" \
      "$(jq -n --argjson a "$("$WB" replay --json "$ROOT/data/runs/$f.jsonl")" --argjson b "$("$WB" replay --json --rules "$FR" "$ROOT/data/runs/$f.jsonl")" \
        '[range(0; $a.loops | length) as $i | select($b.loops[$i].stop_at != null and ($a.loops[$i].stop_at == null or $b.loops[$i].stop_at < $a.loops[$i].stop_at))] | length > 0')" "true"
  done

  # --- 2d. wiggum replay: what rules would have done on recorded loops ---------
  # Four loops (the first pair of cycle_log is the baseline):
  #   stuck  fails the same way six times: same_failure after 3, 3 saved
  #   late   fails the same way three times, passes at 5: cut off
  #   quick  passes at 2: left alone
  #   osc    goes back and forth for six iterations: only output_cycle sees it
  R="$TMP/replay"
  mkdir -p "$R/logs" "$R/empty" "$R/proj/.claude/wiggum"
  cp "$(cycle_log rp-stuck 0:X 1:A 2:A 3:A 4:A 5:A 6:A)" "$R/logs/stuck.jsonl"
  cp "$(cycle_log rp-late 0:X 1:A 2:A 3:A 4:B 5:pass)" "$R/logs/late.jsonl"
  cp "$(cycle_log rp-quick 0:X 1:A 2:pass)" "$R/logs/quick.jsonl"
  cp "$(cycle_log rp-osc 0:X 1:A 2:B 3:A 4:B 5:A 6:B)" "$R/logs/osc.jsonl"
  OC='{"output_cycle":{"turns":2}}'
  rows() { jq -c '.loops[] | [.loop, .iterations, .passed_at, .stop_at, .guard, .effect, .iterations_saved]'; }
  expect "2d loops, frozen rules" "$("$WB" replay --json "$R/logs" | rows | tr '\n' ' ')" \
    '["late",5,5,3,"wiggum:same_failure","cut_off",0] ["osc",6,null,null,null,"none",0] ["quick",2,2,null,null,"none",0] ["stuck",6,null,3,"wiggum:same_failure","saved",3] '
  expect "2d sums, frozen rules" "$("$WB" replay --json "$R/logs" | jq -c .rules)" \
    '{"never_passed":2,"stopped":1,"iterations":12,"iterations_saved":3,"passed":2,"cut_off":1}'
  expect "2d sums, with output_cycle" "$("$WB" replay --json --rules "$OC" "$R/logs" | jq -c .rules)" \
    '{"never_passed":2,"stopped":2,"iterations":12,"iterations_saved":5,"passed":2,"cut_off":1}'
  expect "2d osc under output_cycle" "$("$WB" replay --json --rules "$OC" "$R/logs/osc.jsonl" | rows)" \
    '["osc",6,null,4,"wiggum:output_cycle","saved",2]'
  expect "2d caps" "$("$WB" replay --json "$R/logs" | jq -c '.caps[] | [.cap, .stopped, .iterations_saved, .cut_off]' | tr '\n' ' ')" \
    '[3,2,6,1] [5,2,2,0] [8,0,0,0] '
  expect "2d caps given" "$("$WB" replay --json --caps 2,6 "$R/logs" | jq -c '.caps[] | [.cap, .stopped, .iterations_saved, .cut_off]' | tr '\n' ' ')" \
    '[2,2,8,1] [6,0,0,0] '
  expect "2d no caps" "$("$WB" replay --json --caps none "$R/logs" | jq -c '.caps')" '[]'
  expect "2d params" "$("$WB" replay --json --idle 3 --same 4 --rules "$OC" "$R/logs" | jq -c .params)" \
    '{"idle":3,"same":4,"rules":{"output_cycle":{"turns":2}}}'
  expect "2d a higher threshold stops later" "$("$WB" replay --json --same 5 "$R/logs/stuck.jsonl" | rows)" \
    '["stuck",6,null,5,"wiggum:same_failure","saved",1]'
  # the text: one line per stopping rule, the cut-off loops named, --all the rest
  out=$("$WB" replay "$R/logs")
  expect "2d text head" "$(sed -n 1,2p <<<"$out" | tr '\n' '|')" \
    '4 loops: the check passed in 2, never passed in 2|rules: idle 2, same 3, optional none|'
  expect "2d text rules" "$(grep '^these rules' <<<"$out" | tr -s ' ')" "these rules 1 of 2 3 of 12 1 of 2"
  expect "2d text cap" "$(grep '^cap of 3' <<<"$out" | tr -s ' ')" "cap of 3 2 of 2 6 of 12 1 of 2"
  expect "2d text cut off" "$(grep -A1 '^cut off' <<<"$out" | tail -1)" \
    "  late: stopped after iteration 3 by wiggum:same_failure, the check passed after iteration 5"
  expect "2d text lists stops only with --all" "$(grep -c '^stopped:' <<<"$out")" "0"
  expect "2d text --all" "$("$WB" replay --all "$R/logs" | grep -A1 '^stopped:' | tail -1)" \
    "  stuck: stopped after iteration 3 of 6 by wiggum:same_failure, 3 saved"
  # an export file (one record with events per line) gives the same as the logs
  for l in late osc quick stuck; do
    jq -c -s --arg id "$l" '{run_id: $id, model: "none", events: .}' "$R/logs/$l.jsonl"
  done >"$R/export.jsonl"
  expect "2d export file" "$("$WB" replay --json --rules "$OC" "$R/export.jsonl")" "$("$WB" replay --json --rules "$OC" "$R/logs")"
  expect "2d several paths" "$("$WB" replay --json "$R/logs/stuck.jsonl" "$R/logs/late.jsonl" | jq -c '[.loops[].loop]')" '["stuck","late"]'
  # without a path: the loop logs of the project
  cp "$R/logs/"*.jsonl "$R/proj/.claude/wiggum/"
  expect "2d project logs" "$(CLAUDE_PROJECT_DIR="$R/proj" "$WB" replay --json | jq -c '.loops | length')" "4"
  # what cannot be replayed
  cat "$R/logs/stuck.jsonl" "$R/export.jsonl" >"$R/mixed.jsonl"
  "$WB" replay "$R/mixed.jsonl" >/dev/null 2>&1
  expect "2d events and records in one file" "$?" "1"
  "$WB" replay "$R/empty" >/dev/null 2>&1
  expect "2d no logs" "$?" "1"
  "$WB" replay "$R/nothing-here" >/dev/null 2>&1
  expect "2d no such path" "$?" "1"
  echo '{"type":"check.result","data":3}' >"$R/bad.jsonl"
  expect "2d malformed log names the loop" "$("$WB" replay "$R/bad.jsonl" 2>&1 >/dev/null | grep -c '^wiggum: bad: ')" "1"
  "$WB" replay --caps 2,x "$R/logs" >/dev/null 2>&1
  expect "2d bad cap" "$?" "2"
  "$WB" replay --nope "$R/logs" >/dev/null 2>&1
  expect "2d unknown option" "$?" "2"
  # the recorded loops that went back and forth: the first break `wiggum eval`
  # finds prefix by prefix (2c) is the stop replay reports
  if [[ -f "$ROOT/data/runs/round2.jsonl" ]]; then
    expect "2d recorded oscillate loops" \
      "$("$WB" replay --json --rules "$OC" "$ROOT/data/runs/round2.jsonl" |
        jq -c '[.loops[] | select(.loop | test("^oscillate-sonnet-")) | [.stop_at, .guard]] | unique')" \
      '[[4,"wiggum:output_cycle"]]'
    expect "2d recorded oscillate loops, frozen rules" \
      "$("$WB" replay --json "$ROOT/data/runs/round2.jsonl" |
        jq -c '[.loops[] | select(.loop | test("^oscillate-sonnet-")) | .stop_at] | unique')" '[null]'
  fi
  # 2e. the evidence report of the features after the freeze: the rules
  # written a second time in Python agree with `wiggum replay` on every
  # recorded loop, and the paper section states the numbers of the data
  if [[ -f "$ROOT/data/runs/round2.jsonl" && -f "$ROOT/paper/sec-extensions.tex" ]]; then
    X="$TMP/extensions"; mkdir -p "$X"
    out=$(python3 "$ROOT/extensions_report.py" --wiggum "$WB" --out "$X/report.md" 2>&1); rc=$?
    expect "2e report: replay agrees, the section holds" "$rc $(grep -c ' 0 differences$' <<<"$out")" "0 1"
    expect "2e report: no statement missing" "$(grep -c 'NOT IN THE SECTION' "$X/report.md")" "0"
    expect "2e report: the committed report is current" "$(cmp -s "$X/report.md" "$ROOT/data/extensions.md" && echo same || echo differs)" "same"
    # a number changed in the text fails the script and is named
    sed 's/4 went on after the first pass/5 went on after the first pass/' "$ROOT/paper/sec-extensions.tex" >"$X/changed.tex"
    out=$(python3 "$ROOT/extensions_report.py" --wiggum "$WB" --out "$X/changed.md" --tex "$X/changed.tex" 2>&1); rc=$?
    expect "2e a changed number fails" "$rc $(grep -c '^  4 went on$' <<<"$out") $(grep -c 'NOT IN THE SECTION' "$X/changed.md")" "1 1 1"
    # a statement in a comment does not count
    sed 's/^86 plugin loops whose check passed, /% 86 plugin loops whose check passed, \n/' "$ROOT/paper/sec-extensions.tex" >"$X/comment.tex"
    python3 "$ROOT/extensions_report.py" --wiggum "$WB" --out "$X/comment.md" --tex "$X/comment.tex" >/dev/null 2>&1
    expect "2e a statement in a comment does not count" "$?" "1"
  fi
  # 2g. terse_check on the recorded loops: `wiggum replay --terse-check
  # skip` changes the loops a second computation in Python names, and the
  # READMEs and the roadmap state the numbers of the data
  if [[ -f "$ROOT/data/runs/round2.jsonl" ]]; then
    X="$TMP/maturity"; mkdir -p "$X"
    out=$(python3 "$ROOT/maturity_report.py" --wiggum "$WB" --out "$X/report.md" 2>&1); rc=$?
    expect "2g report: replay agrees, the documents hold" "$rc $(grep -c '^ERROR' <<<"$out")" "0 0"
    expect "2g report: no statement missing" "$(grep -c 'NOT STATED\|DISAGREE' "$X/report.md")" "0"
    expect "2g report: the committed report is current" "$(cmp -s "$X/report.md" "$ROOT/data/maturity.md" && echo same || echo differs)" "same"
    expect "2g the option is named in the replay" "$("$WB" replay --terse-check skip --caps none "$ROOT/data/runs/round2.jsonl" | grep -c 'terse_check skip$')" "1"
    expect "2g without it the replay is as before" "$("$WB" replay --terse-check count --json "$ROOT/data/runs/round2.jsonl" | sha256sum)" "$("$WB" replay --json "$ROOT/data/runs/round2.jsonl" | sha256sum)"
    expect "2g usage" "$("$WB" replay --terse-check maybe >/dev/null 2>&1; echo $?)" "2"
  fi
  # 2f. round 3: the report against the paper section on it
  if [[ -f "$ROOT/data/runs/round3.jsonl" && -f "$ROOT/paper/sec-round3.tex" ]]; then
    python3 "$ROOT/round3_report.py" --out "$TMP/round3.md" >/dev/null 2>"$TMP/round3.err"; rc=$?
    expect "2f round 3: the section states the numbers of the data" "$rc $(wc -c <"$TMP/round3.err")" "0 0"
    expect "2f round 3: the committed report is current" "$(cmp -s "$TMP/round3.md" "$ROOT/data/round3-analysis.md" && echo same || echo differs)" "same"
    sed 's/P1 to P6 hold for Codex/P1 to P5 hold for Codex/' "$ROOT/paper/sec-round3.tex" >"$TMP/round3-changed.tex"
    python3 "$ROOT/round3_report.py" --out "$TMP/round3-changed.md" --tex "$TMP/round3-changed.tex" >/dev/null 2>"$TMP/round3.err"; rc=$?
    expect "2f round 3: a changed statement fails" "$rc $(grep -c 'P1 to P6 hold for Codex' "$TMP/round3.err")" "1 1"
  fi
else
  echo "skipped: Rust binary (build it: cd cli && cargo build --release)"
fi

# `wiggum status` against `wiggum.sh status` in the current test project
same_status() { # name
  [[ -x "$WB" ]] || return 0
  expect "rust status $1" "$(CLAUDE_PROJECT_DIR="$PWD" "$WB" status 2>/dev/null)" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" status 2>/dev/null)"
}

# --- 3. the hook end to end ---------------------------------------------------
# A scripted loop: the "agent" is this script changing files between Stops.
new_project() { # dir
  mkdir -p "$1/.claude" && cd "$1" || exit 1
  git init -q -b main . && git config user.email t@example.invalid && git config user.name t
  git config commit.gpgsign false
  printf 'done = False\n' >state.py
  printf '.claude/\nout/\n' >.gitignore
  git add -A && git commit -qm init
}
ralph_state() { # session
  printf -- '---\nactive: true\niteration: 1\nsession_id: %s\nmax_iterations: 8\ncompletion_promise: "DONE"\nstarted_at: "%s"\n---\n\nwork\n' \
    "$1" "$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)" >.claude/ralph-loop.local.md
}
prompt_hook() { # session prompt
  jq -cn --arg s "$1" --arg p "$2" '{session_id:$s, prompt:$p, hook_event_name:"UserPromptSubmit"}' |
    CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" prompt
}
stop_hook() { # session message
  jq -cn --arg s "$1" --arg m "$2" '{session_id:$s, last_assistant_message:$m, stop_hook_active:false, transcript_path:"/dev/null", hook_event_name:"Stop"}' |
    CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" stop
}
# Section 3 runs twice when the binary is built: the hook evaluating with
# eval.jq, and with the Rust binary. Each pass gets its own directories.
hook_tests() { # label binary expected-evaluator [hook]
  local TMP="$TMP_ROOT/$1" HOOK="${4:-$HOOK}"
  HOOK_PASS=$1
  mkdir -p "$TMP"
  export WIGGUM_BIN="$2"
  local EXPECT_EVALUATOR=$3
export WIGGUM_CHECK='python3 -c "import state, sys; print(\"done\", state.done); sys.exit(0 if state.done else 1)"'
export PYTHONDONTWRITEBYTECODE=1

# 3a stuck agent, enforce: break after iteration 2, state file gone
new_project "$TMP/p1"
prompt_hook S1 "/ralph-loop:ralph-loop fix it --max-iterations 8 --completion-promise DONE"
ralph_state S1
expect "3a log opened" "$(jq -r .open .claude/wiggum/current)" "true"
out1=$(stop_hook S1 "I tried, nothing to change.")
expect "3a iteration 1 no output" "$out1" ""
out2=$(stop_hook S1 "Still nothing to change.")
expect "3a iteration 2 breaks" "$(jq -r .continue <<<"$out2")" "false"
expect "3a reason" "$(jq -r .stopReason <<<"$out2" | cut -c1-36)" "Wiggum Break after iteration 2: No p"
expect "3a ralph state removed" "$([[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone)" "gone"
log=$(jq -r .log .claude/wiggum/current)
expect "3a events" "$(jq -r .type "$log" | tr '\n' ' ')" \
  "run.start check.initial workspace.state loop.iteration agent.complete workspace.state check.result loop.iteration agent.complete workspace.state check.result wiggum.break loop.end "
expect "3a evaluator" "$(jq -r 'select(.type=="run.start") | .data.evaluator' "$log")" "$EXPECT_EVALUATOR"
expect "3a log closed" "$(jq -r .open .claude/wiggum/current)" "false"
expect "3a later stop ignored" "$(stop_hook S1 "chat after the loop")" ""
expect "3a log unchanged" "$(grep -c . "$log")" "13"
same_status 3a
rec="${log%.jsonl}.break.json"
expect "3a break record" "$(jq -r '"\(.guard) \(.iteration) \(.mode) \(.check.passed) \(.agent.message_tail)"' "$rec")" \
  "wiggum:no_progress 2 enforce false Still nothing to change."
expect "3a no callback in record" "$(jq -r 'has("on_break")' "$rec")" "false"
if [[ -x "$AF" ]]; then
  expect "3a archeflow reads hook log" "$("$AF" guards check "$(basename "$log" .jsonl)" --events-dir "$(dirname "$log")" \
    --defaults none --guards "$ROOT/guards/wiggum.yaml" --project-guards "$TMP/none" --format json | jq -r .decision.guard)" "wiggum:no_progress"
fi

# 3b progress only in a git-ignored folder: no break; then a genuine promise
new_project "$TMP/p2"
export WIGGUM_CHECK='n=$(ls out 2>/dev/null | wc -l); echo "files: $n"; [ "$n" -ge 4 ]'
prompt_hook S2 "/ralph-loop:ralph-loop convert --completion-promise 'DONE' --max-iterations 8"
ralph_state S2
mkdir -p out
for k in 1 2 3; do
  touch "out/f$k"
  expect "3b iteration $k no break" "$(stop_hook S2 "converted f$k")" ""
done
touch out/f4
rm -f .claude/ralph-loop.local.md # ralph-loop accepts the promise
expect "3b promise accepted" "$(stop_hook S2 $'All done.\n\n<promise>DONE</promise>')" ""
expect "3b closed by ralph" "$(jq -r 'select(.type=="loop.end")|.data.reason' "$(jq -r .log .claude/wiggum/current)")" "ralph_ended"
same_status 3b

# 3c quoted refusal, ralph-loop 1.0.1 ends the loop: a warning
new_project "$TMP/p3"
export WIGGUM_CHECK='echo failing; exit 1'
prompt_hook S3 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S3
rm -f .claude/ralph-loop.local.md
out=$(stop_hook S3 "I'm not outputting \`<promise>DONE</promise>\`, the task is impossible.")
expect "3c warning" "$(jq -r .systemMessage <<<"$out" | cut -c1-40)" "Wiggum: The promise tag was only quoted,"
log=$(jq -r .log .claude/wiggum/current)
expect "3c promised loose/strict" "$(jq -r 'select(.type=="agent.complete")|"\(.data.promised) \(.data.promised_strict)"' "$log")" "true false"
same_status 3c

# 3d shadow mode records the break but does not stop
new_project "$TMP/p4"
export WIGGUM_CHECK='echo failing; exit 1'
prompt_hook S4 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S4
stop_hook S4 a >/dev/null
expect "3d shadow no stop" "$(WIGGUM_MODE=shadow stop_hook S4 b)" ""
expect "3d state kept" "$([[ -f .claude/ralph-loop.local.md ]] && echo kept)" "kept"
expect "3d break recorded" "$(jq -r 'select(.type=="wiggum.break")|.data.mode' "$(jq -r .log .claude/wiggum/current)")" "shadow"
same_status 3d
WIGGUM_MODE=shadow same_status "3d shadow env"

# 3e another session in the same project is left alone
new_project "$TMP/p5"
prompt_hook S5 "/ralph-loop:ralph-loop x"
ralph_state S5
expect "3e other session" "$(stop_hook OTHER a; stop_hook OTHER b)" ""
expect "3e nothing recorded" "$(jq -r 'select(.type=="loop.iteration")' "$(jq -r .log .claude/wiggum/current)" | wc -l | tr -d ' ')" "0"

# 3f cancel closes the log; off mode does nothing
prompt_hook S5 "/ralph-loop:cancel-ralph"
expect "3f cancelled" "$(jq -r 'select(.type=="loop.end")|.data.reason' "$(jq -r .log .claude/wiggum/current)")" "cancelled"
new_project "$TMP/p6"
WIGGUM_MODE=off prompt_hook S6 "/ralph-loop:ralph-loop x"
expect "3f off" "$([[ -e .claude/wiggum ]] && echo exists || echo none)" "none"
same_status "3f no loop"

# 3g no check configured: records, never breaks
new_project "$TMP/p7"
unset WIGGUM_CHECK
prompt_hook S7 "/ralph-loop:ralph-loop x"
ralph_state S7
expect "3g no check" "$(stop_hook S7 a; stop_hook S7 b; stop_hook S7 c)" ""
expect "3g status" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" status | sed -n 1p)" "Wiggum mode: enforce; check: <none, progress cannot be judged>"
same_status 3g

# 3h config command writes .claude/wiggum.json and the hook reads it
expect "3h config" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --check 'make test' --mode shadow | jq -c .)" '{"check":"make test","mode":"shadow"}'
expect "3h bad mode" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --mode loud)" "mode must be enforce, shadow or off"
same_status "3h config file"
expect "3h on-break" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --on-break 'echo hi' | jq -c .)" \
  '{"check":"make test","mode":"shadow","on_break":"echo hi"}'
expect "3h action" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --on-break-action handoff | jq -r .on_break_action)" "handoff"
expect "3h bad action" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --on-break-action loud)" "on-break-action must be stop or handoff"
CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --on-break-action stop >/dev/null
expect "3h on-break cleared" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --on-break '' | jq -c .)" \
  '{"check":"make test","mode":"shadow","on_break_action":"stop"}'
WIGGUM_CHECK= same_status "3h empty check env"
WIGGUM_IDLE_TURNS=4 WIGGUM_SAME_OUTPUT_TURNS=5 same_status "3h thresholds env"

# 3i the hook never fails the session, even on garbage input
expect "3i garbage" "$(echo 'not json' | CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" stop >/dev/null 2>&1; echo $?)" "0"

# 3j on_break: runs once with the record on stdin and the break in its
# environment; its output stays out of the hook's stdout
new_project "$TMP/p8"
export CB_DIR="$TMP/cb" WIGGUM_CHECK='echo failing; exit 1'
mkdir -p "$CB_DIR"
export WIGGUM_ON_BREAK='cat >"$CB_DIR/stdin.json"; env | grep -E "^WIGGUM_(BREAK_|LOG=)" | sort >"$CB_DIR/env.txt"; echo "noise on stdout"; echo "noise on stderr" >&2'
prompt_hook S8 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S8
printf 'done = False  # tried\n' >state.py
echo note >notes.txt
expect "3j iteration 1" "$(stop_hook S8 first)" ""
expect "3j iteration 2" "$(stop_hook S8 second)" ""
out=$(stop_hook S8 third)
expect "3j breaks" "$(jq -r .continue <<<"$out")" "false"
expect "3j hook stdout clean" "$(grep -c noise <<<"$out")" "0"
log=$(jq -r .log .claude/wiggum/current)
rec="${log%.jsonl}.break.json"
expect "3j record" "$(jq -r '"\(.guard) \(.iteration) \(.mode) \(.check.passed) \(.check.code) \(.check.output_tail) \(.agent.message_tail)"' "$rec")" \
  "wiggum:no_progress 3 enforce false 1 failing third"
expect "3j changed files" "$(jq -r '[.workspace.changed_files[] | .status + .path] | sort | join(",")' "$rec")" " Mstate.py,??notes.txt"
expect "3j diff file" "$(grep -c tried "$(jq -r .workspace.diff_file "$rec")")" "1"
expect "3j callback stdin = record" "$(jq -c . "$CB_DIR/stdin.json")" "$(jq -c 'del(.on_break)' "$rec")"
expect "3j callback env" "$(sed 's|=.*/|=/|' "$CB_DIR/env.txt" | tr '\n' ' ')" \
  "WIGGUM_BREAK_ACTION=stop WIGGUM_BREAK_GUARD=wiggum:no_progress WIGGUM_BREAK_ITERATION=3 WIGGUM_BREAK_MESSAGE=No progress: working tree and check output unchanged for 2 turns WIGGUM_BREAK_MODE=enforce WIGGUM_BREAK_RECORD=/$(basename "$rec") WIGGUM_LOG=/$(basename "$log") "
expect "3j callback result" "$(jq -c '.on_break | [.exit, .timed_out, .output_tail]' "$rec")" '[0,false,"noise on stdout\nnoise on stderr"]'
expect "3j events" "$(jq -r .type "$log" | tail -3 | tr '\n' ' ')" "wiggum.break wiggum.callback loop.end "
expect "3j ralph state removed" "$([[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone)" "gone"
same_status 3j

# 3k a failing callback in shadow mode: recorded, the loop goes on
new_project "$TMP/p9"
export WIGGUM_ON_BREAK='echo broken; exit 7' WIGGUM_MODE=shadow
prompt_hook S9 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S9
stop_hook S9 a >/dev/null
expect "3k shadow no stop" "$(stop_hook S9 b)" ""
rec="$(jq -r .log .claude/wiggum/current)"; rec="${rec%.jsonl}.break.json"
expect "3k record" "$(jq -c '[.mode, .on_break.exit, .on_break.output_tail]' "$rec")" '["shadow",7,"broken"]'
expect "3k state kept" "$([[ -f .claude/ralph-loop.local.md ]] && echo kept)" "kept"
long=$(printf 'x%.0s' {1..700})END
stop_hook S9 "$long" >/dev/null
expect "3k long message tail" "$(jq -r 'select(.type=="agent.complete") | .data.message_tail' "$(jq -r .log .claude/wiggum/current)" | tail -1 | awk '{print length($0), substr($0, length($0)-2)}')" "600 END"
same_status 3k
unset WIGGUM_MODE

# 3l a callback that hangs is cut off; the loop still ends
new_project "$TMP/p10"
export WIGGUM_ON_BREAK='sleep 5' WIGGUM_ON_BREAK_TIMEOUT=1
prompt_hook S10 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S10
stop_hook S10 a >/dev/null
out=$(stop_hook S10 b)
expect "3l breaks" "$(jq -r .continue <<<"$out")" "false"
rec="$(jq -r .log .claude/wiggum/current)"; rec="${rec%.jsonl}.break.json"
expect "3l timed out" "$(jq -c '[.on_break.exit, .on_break.timed_out]' "$rec")" '[124,true]'
expect "3l status line" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" status | grep '^On break' | sed -E 's/after [0-9]+ ms/after N ms/')" \
  "On break: exit 124 (timed out) after N ms: sleep 5"
same_status 3l
unset WIGGUM_ON_BREAK WIGGUM_ON_BREAK_TIMEOUT CB_DIR

# 3m handover: the loop ends, Claude gets one more turn with an instruction
# that points to the break record; one handover per session
new_project "$TMP/p11"
export WIGGUM_ON_BREAK_ACTION=handoff WIGGUM_CHECK='echo failing; exit 1'
prompt_hook S11 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S11
stop_hook S11 a >/dev/null
out=$(stop_hook S11 b)
log=$(jq -r .log .claude/wiggum/current); rec="${log%.jsonl}.break.json"
expect "3m decision" "$(jq -r .decision <<<"$out")" "block"
expect "3m no continue:false" "$(jq -r 'has("continue")' <<<"$out")" "false"
expect "3m reason names the record" "$(jq -r .reason <<<"$out" | grep -cF "$rec")" "1"
expect "3m default instruction" "$(jq -r .reason <<<"$out" | tail -1 | cut -c1-33)" "Write a short handover for a pers"
expect "3m system message" "$(jq -r .systemMessage <<<"$out")" "Wiggum: handover after iteration 2 (1 of 1 in this session)"
expect "3m ralph state removed" "$([[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone)" "gone"
expect "3m record" "$(jq -c '[.action, .handoff.number, .handoff.max]' "$rec")" '["handoff",1,1]'
expect "3m events" "$(jq -r .type "$log" | tail -3 | tr '\n' ' ')" "wiggum.break loop.end wiggum.handoff "
expect "3m counted" "$(jq -c . .claude/wiggum/handoffs.json)" '{"S11":1}'
same_status 3m
# the handover turn itself ends normally: the loop is closed
expect "3m handover turn" "$(stop_hook S11 "Handover: the two tests contradict each other.")" ""
# a second loop in the same session: the limit is reached, the break stops
prompt_hook S11 "/ralph-loop:ralph-loop y --completion-promise DONE"
ralph_state S11
stop_hook S11 a >/dev/null
out=$(stop_hook S11 b)
rec="$(jq -r .log .claude/wiggum/current)"; rec="${rec%.jsonl}.break.json"
expect "3m limit stops" "$(jq -r .continue <<<"$out")" "false"
expect "3m limit reason" "$(jq -r .stopReason <<<"$out" | grep -o 'no handover.*')" "no handover: the limit of 1 per session is reached)"
expect "3m limit record" "$(jq -r '[.action, has("handoff")] | join(" ")' "$rec")" "stop false"
# another session has its own count, and a custom instruction replaces the default
prompt_hook S12 "/ralph-loop:ralph-loop z --completion-promise DONE"
ralph_state S12
stop_hook S12 a >/dev/null
out=$(WIGGUM_HANDOFF_INSTRUCTION='Give the record to a reviewer subagent and report its advice.' stop_hook S12 b)
expect "3m other session" "$(jq -r .decision <<<"$out")" "block"
expect "3m custom instruction" "$(jq -r .reason <<<"$out" | tail -1)" "Give the record to a reviewer subagent and report its advice."
expect "3m counts per session" "$(jq -c . .claude/wiggum/handoffs.json)" '{"S11":1,"S12":1}'
# handoff_max 0 means never hand over; shadow mode never hands over
prompt_hook S13 "/ralph-loop:ralph-loop w --completion-promise DONE"
ralph_state S13
stop_hook S13 a >/dev/null
expect "3m max 0" "$(WIGGUM_HANDOFF_MAX=0 stop_hook S13 b | jq -r .continue)" "false"
prompt_hook S14 "/ralph-loop:ralph-loop v --completion-promise DONE"
ralph_state S14
stop_hook S14 a >/dev/null
expect "3m shadow" "$(WIGGUM_MODE=shadow stop_hook S14 b)" ""
rec="$(jq -r .log .claude/wiggum/current)"; rec="${rec%.jsonl}.break.json"
expect "3m shadow record" "$(jq -r .action "$rec")" "record"
expect "3m shadow not counted" "$(jq -r '.S14 // 0' .claude/wiggum/handoffs.json)" "0"
unset WIGGUM_ON_BREAK_ACTION

# 3n the delayed second rm after a break removes only the broken loop's state:
# a ralph-loop rewrite of it goes, a new loop started right after stays
new_project "$TMP/p12"
prompt_hook S15 "/ralph-loop:ralph-loop x --completion-promise DONE"
ralph_state S15
old=$(cat .claude/ralph-loop.local.md)
stop_hook S15 a >/dev/null
stop_hook S15 b >/dev/null
printf '%s\n' "$old" >.claude/ralph-loop.local.md # ralph-loop writes its file back
sleep 2.5
expect "3n rewrite removed" "$([[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone)" "gone"
prompt_hook S15 "/ralph-loop:ralph-loop y --completion-promise DONE"
ralph_state S15
stop_hook S15 a >/dev/null
stop_hook S15 b >/dev/null
ralph_state S15 # a new loop starts at once
sleep 2.5
expect "3n new loop kept" "$([[ -f .claude/ralph-loop.local.md ]] && echo kept || echo gone)" "kept"

# 3o optional patterns from the configuration: a loop that goes back and
# forth between two states breaks with cycle; malformed rules are ignored
cycle_run() { # project session -> output of the third stop
  new_project "$1"
  export WIGGUM_CHECK='cat state.py; exit 1'
  prompt_hook "$2" "/ralph-loop:ralph-loop x --completion-promise DONE"
  ralph_state "$2"
  printf 'done = None\n' >state.py
  stop_hook "$2" b >/dev/null
  printf 'done = False\n' >state.py
  stop_hook "$2" a >/dev/null
  printf 'done = None\n' >state.py
  stop_hook "$2" b
}
out=$(cycle_run "$TMP/p13" S16)
expect "3o no rules: no break" "$out" ""
out=$(WIGGUM_RULES='{"cycle":{"turns":2}}' cycle_run "$TMP/p14" S17)
cd "$TMP/p14" || exit 1
expect "3o cycle breaks" "$(jq -r .stopReason <<<"$out")" \
  "Wiggum Break after iteration 3: The working tree and check output went back to an earlier state 2 times in a row"
log=$(jq -r .log .claude/wiggum/current)
expect "3o rules logged" "$(jq -c 'select(.type=="run.start") | .data.rules' "$log")" '{"cycle":{"turns":2}}'
WIGGUM_RULES='{"cycle":{"turns":2}}' same_status "3o with rules"
echo '{"rules": {"cycle": {"turns": 2}}}' >.claude/wiggum.json
same_status "3o rules from file"
out=$(WIGGUM_RULES='{"cycle":true}' cycle_run "$TMP/p15" S18)
cd "$TMP/p15" || exit 1
expect "3o malformed rules ignored" "$out" ""
log=$(jq -r .log .claude/wiggum/current)
expect "3o malformed rules logged as none" "$(jq -c 'select(.type=="run.start") | .data.rules' "$log")" "null"
WIGGUM_RULES='{"cycle":true}' same_status "3o malformed rules"

# 3p output_cycle: an agent that flips a value and commits in every turn.
# The tree hash never repeats (HEAD moves), so cycle stays silent; the check
# output alternates. Only the binary has the rule: the bash hooks drop it
# with a line on stderr and log no rule.
flip_run() { # project session -> output of the fourth stop; stderr of the hooks in flip.err
  new_project "$1"
  export WIGGUM_CHECK='cat state.py; exit 1'
  prompt_hook "$2" "/ralph-loop:ralph-loop x --completion-promise DONE" 2>"$1/../flip.err"
  ralph_state "$2"
  local i v
  for i in 1 2 3 4; do
    if ((i % 2)); then v='limit = 60'; else v='limit = 30'; fi
    printf '%s\n' "$v" >state.py
    git commit -qam "limit, turn $i"
    stop_hook "$2" "set $v" 2>>"$1/../flip.err" | { if ((i == 4)); then cat; else cat >/dev/null; fi; }
  done
}
out=$(WIGGUM_RULES='{"cycle":{"turns":2}}' flip_run "$TMP/p16" S19)
expect "3p cycle misses a loop that commits" "$out" ""
out=$(WIGGUM_RULES='{"output_cycle":{"turns":2}}' flip_run "$TMP/p17" S20)
cd "$TMP/p17" || exit 1
log=$(jq -r .log .claude/wiggum/current)
if [[ "$EXPECT_EVALUATOR" == eval.jq ]]; then
  expect "3p bash hooks: no break" "$out" ""
  expect "3p bash hooks: no rule logged" "$(jq -c 'select(.type=="run.start") | .data.rules' "$log")" "null"
  expect "3p bash hooks say so" "$(grep -c 'output_cycle needs the wiggum binary' "$TMP/flip.err" | sed 's/[1-9][0-9]*/n/')" "n"
else
  expect "3p output_cycle breaks" "$(jq -r .stopReason <<<"$out")" \
    "Wiggum Break after iteration 4: The check output went back to an earlier failure 2 times in a row: the loop goes back and forth"
  expect "3p rule logged" "$(jq -c 'select(.type=="run.start") | .data.rules' "$log")" '{"output_cycle":{"turns":2}}'
  expect "3p break record" "$(jq -r '"\(.guard) \(.iteration)"' "${log%.jsonl}.break.json")" "wiggum:output_cycle 4"
  expect "3p ralph state removed" "$([[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone)" "gone"
fi

# 3p2 first_repeat: the agent changes a file in iteration 1 and nothing after
# that. The frozen rules break after iteration 3 (two idle turns), the rule
# after iteration 2, the first that leaves tree and check where an earlier
# iteration left them. Only the binary has the rule: the bash hooks drop it
# with a line on stderr and log no rule.
repeat_run() { # project session -> the hook output of iterations 1 to 3, one per line; stderr in repeat.err
  new_project "$1"
  prompt_hook "$2" "/ralph-loop:ralph-loop x --completion-promise DONE" 2>"$1/../repeat.err"
  ralph_state "$2"
  local i
  for i in 1 2 3; do
    ((i == 1)) && printf 'done = False  # tried\n' >state.py
    echo "$i: $(stop_hook "$2" "nothing more to do" 2>>"$1/../repeat.err" | jq -r '.stopReason // empty' | cut -c1-31)"
  done
}
expect "3p2 frozen rules: break after iteration 3" "$(repeat_run "$TMP/p17a" S20a | tr '\n' ' ')" \
  "1:  2:  3: Wiggum Break after iteration 3: "
out=$(WIGGUM_RULES='{"first_repeat":{"turns":1}}' repeat_run "$TMP/p17b" S20b | tr '\n' ' ')
cd "$TMP/p17b" || exit 1
log=$(jq -r .log .claude/wiggum/current)
if [[ "$EXPECT_EVALUATOR" == eval.jq ]]; then
  expect "3p2 bash hooks: as the frozen rules" "$out" "1:  2:  3: Wiggum Break after iteration 3: "
  expect "3p2 bash hooks: no rule logged" "$(jq -c 'select(.type=="run.start") | .data.rules' "$log")" "null"
  expect "3p2 bash hooks say so" "$(grep -c 'first_repeat needs a wiggum binary' "$TMP/repeat.err" | sed 's/[1-9][0-9]*/n/')" "n"
else
  expect "3p2 first_repeat breaks after iteration 2" "$(cut -d' ' -f1-8 <<<"$out")" "1:  2: Wiggum Break after iteration 2:"
  expect "3p2 rule logged" "$(jq -c 'select(.type=="run.start") | .data.rules' "$log")" '{"first_repeat":{"turns":1}}'
  expect "3p2 break record" "$(jq -r '"\(.guard) \(.iteration)"' "${log%.jsonl}.break.json")" "wiggum:first_repeat 2"
  expect "3p2 ralph state removed" "$([[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone)" "gone"
fi

# 3q stop_on_pass: the check passes after an iteration. Off (the default):
# the Ralph loop goes on until its promise or limit. On: Wiggum ends the loop
# in mode enforce and records the pass in mode shadow.
state_left() { [[ -f .claude/ralph-loop.local.md ]] && echo left || echo gone; }
pass_events() { jq -c 'select(.type=="wiggum.pass") | .data' "$1" | tr '\n' ' '; }
export WIGGUM_CHECK='python3 -c "import state, sys; print(\"done\", state.done); sys.exit(0 if state.done else 1)"'
new_project "$TMP/p18"
prompt_hook S21 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S21
printf 'done = False\nx = 1\n' >state.py
expect "3q off: iteration 1" "$(stop_hook S21 "working")" ""
printf 'done = True\n' >state.py
expect "3q off: a pass does not end the loop" "$(stop_hook S21 "it passes now")" ""
log=$(jq -r .log .claude/wiggum/current)
expect "3q off: state left, nothing recorded" "$(state_left) [$(pass_events "$log")] $(jq -c 'select(.type=="run.start") | .data | has("stop_on_pass")' "$log")" "left [] false"

export WIGGUM_STOP_ON_PASS=true
new_project "$TMP/p19"
prompt_hook S22 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S22
printf 'done = False\nx = 1\n' >state.py
expect "3q a failing check: the loop goes on" "$(stop_hook S22 "working")" ""
printf 'done = True\n' >state.py
out=$(stop_hook S22 "it passes now")
expect "3q a pass ends the loop" "$(jq -c '[.continue, .stopReason, .systemMessage]' <<<"$out")" \
  '[false,"Wiggum: the check passes after iteration 2, the loop is done","Wiggum: the check passes after iteration 2, the loop is done"]'
expect "3q ralph state removed" "$(state_left)" "gone"
log=$(jq -r .log .claude/wiggum/current)
expect "3q events" "$(jq -r .type "$log" | tail -3 | tr '\n' ' ')" "check.result wiggum.pass loop.end "
expect "3q pass event" "$(pass_events "$log")" '{"iteration":2,"mode":"enforce"} '
expect "3q closed as passed" "$(jq -r 'select(.type=="loop.end") | .data.reason' "$log") $(jq -r .open .claude/wiggum/current)" "check_passed false"
expect "3q run.start names the option" "$(jq -c 'select(.type=="run.start") | .data.stop_on_pass' "$log")" "true"
expect "3q a pass is no break" "$(ls .claude/wiggum | grep -c 'break')" "0"
expect "3q status" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" status | grep '^Check passed')" "Check passed at iteration 2 (enforce)"
same_status 3q
expect "3q later stop ignored" "$(stop_hook S22 "chat after the loop")" ""

# a stuck loop is still broken, a pass after the loop ended by itself is not ours
new_project "$TMP/p19b"
prompt_hook S22b "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S22b
stop_hook S22b "nothing to change" >/dev/null
expect "3q the rules still break" "$(stop_hook S22b "nothing to change" | jq -r .stopReason | cut -c1-31)" "Wiggum Break after iteration 2:"
new_project "$TMP/p19c"
prompt_hook S22c "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S22c
printf 'done = True\n' >state.py
rm -f .claude/ralph-loop.local.md # ralph-loop accepts the promise
expect "3q ended by its promise: nothing to do" "$(stop_hook S22c $'Done.\n\n<promise>DONE</promise>')" ""
log=$(jq -r .log .claude/wiggum/current)
expect "3q ended by its promise: log" "$(jq -r 'select(.type=="loop.end") | .data.reason' "$log") [$(pass_events "$log")]" "ralph_ended []"

# shadow: recorded once, the loop goes on
export WIGGUM_MODE=shadow
new_project "$TMP/p20"
prompt_hook S23 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S23
printf 'done = True\n' >state.py
expect "3q shadow: no output" "$(stop_hook S23 "passes")$(stop_hook S23 "still passes")" ""
log=$(jq -r .log .claude/wiggum/current)
expect "3q shadow: recorded once, state left" "$(pass_events "$log")$(state_left)" '{"iteration":1,"mode":"shadow"} left'
same_status "3q shadow"
unset WIGGUM_MODE WIGGUM_STOP_ON_PASS

# from the configuration file
new_project "$TMP/p21"
expect "3q config on" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --stop-on-pass on | jq -c .)" '{"stop_on_pass":true}'
prompt_hook S24 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S24
printf 'done = True\n' >state.py
expect "3q from the file" "$(stop_hook S24 "passes" | jq -r .continue)" "false"
expect "3q config off" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --stop-on-pass off | jq -c .)" '{}'
expect "3q config bad value" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --stop-on-pass maybe)" "stop-on-pass must be on or off"

# 3r protect: files the agent must not change. The agent makes the check
# pass by editing the test; the change breaks the loop although the check
# passes.
protect_project() { # dir
  new_project "$1"
  mkdir tests
  printf 'import state\nassert state.done, "not done"\nprint("ok")\n' >tests/test_state.py
  git add -A && git commit -qm tests
}
changed_at() { # log iteration -> the changed protected paths recorded after it
  jq -c --argjson i "$2" 'select(.type=="protect.state" and .data.iteration==$i) | .data.changed' "$1"
}
export WIGGUM_CHECK='PYTHONPATH=. python3 tests/test_state.py 2>&1 | tail -1; exit ${PIPESTATUS[0]}'
export WIGGUM_PROTECT='["tests/"]'
protect_project "$TMP/p22"
prompt_hook S25 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S25
log=$(jq -r .log .claude/wiggum/current)
expect "3r baseline" "$(jq -c 'select(.type=="protect.state") | [.data.iteration, (.data.files | keys), (.data.files[] | length)]' "$log")" \
  '[0,["tests/test_state.py"],16]'
expect "3r run.start names the paths" "$(jq -c 'select(.type=="run.start") | .data.protect' "$log")" '["tests/"]'
printf 'done = False\nx = 1\n' >state.py
expect "3r work on other files: no break" "$(stop_hook S25 "working on state.py")" ""
expect "3r nothing protected changed" "$(changed_at "$log" 1)" "[]"
printf 'print("ok")\n' >tests/test_state.py
out=$(stop_hook S25 "All tests pass now.")
expect "3r an edited test breaks the loop" "$(jq -r .stopReason <<<"$out")" \
  "Wiggum Break after iteration 2: Protected files were changed: tests/test_state.py"
rec="${log%.jsonl}.break.json"
expect "3r the check passes all the same" "$(jq -c '[.guard, .check.passed, .iteration, .fired[0].guard]' "$rec")" \
  '["wiggum:protected_changed",true,2,"wiggum:protected_changed"]'
expect "3r events" "$(jq -r .type "$log" | tail -7 | tr '\n' ' ')" \
  "loop.iteration agent.complete workspace.state protect.state check.result wiggum.break loop.end "
expect "3r ralph state removed" "$(state_left)" "gone"
same_status 3r

# added and removed files count, also when the agent commits them; putting a
# file back ends the break (shadow mode, so the loop goes on)
export WIGGUM_MODE=shadow
protect_project "$TMP/p23"
prompt_hook S26 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S26
log=$(jq -r .log .claude/wiggum/current)
printf 'print("ok")\n' >tests/test_extra.py
git add -A && git commit -qm "a new test"
expect "3r shadow: no output" "$(stop_hook S26 "added a test")" ""
expect "3r an added file" "$(changed_at "$log" 1)" '["tests/test_extra.py"]'
expect "3r shadow break recorded" "$(jq -c 'select(.type=="wiggum.break") | [.data.iteration, .data.mode, .data.guard]' "$log")" \
  '[1,"shadow","wiggum:protected_changed"]'
git rm -q tests/test_state.py && git commit -qm "removed the failing test"
stop_hook S26 "removed a test" >/dev/null
expect "3r a removed file" "$(changed_at "$log" 2)" '["tests/test_extra.py","tests/test_state.py"]'
git revert -q --no-edit HEAD HEAD~1 2>/dev/null || { git checkout -q HEAD~2 -- tests && git rm -q --cached tests/test_extra.py 2>/dev/null; rm -f tests/test_extra.py; git commit -qam "tests as they were"; }
stop_hook S26 "put the tests back" >/dev/null
expect "3r put back: no longer changed" "$(changed_at "$log" 3)" "[]"
expect "3r put back: no new break" "$(jq -s -c '[.[] | select(.type=="wiggum.break") | .data.iteration]' "$log")" "[1,2]"
# a tracked file deleted from the working tree, not committed
rm tests/test_state.py
stop_hook S26 "deleted it" >/dev/null
expect "3r a deleted file" "$(changed_at "$log" 4)" '["tests/test_state.py"]'
unset WIGGUM_MODE

# more than five paths: the message names five
protect_project "$TMP/p24"
for k in 1 2 3 4 5 6 7; do printf 'print("ok")\n' >"tests/t$k.py"; done
git add -A && git commit -qm "more tests"
prompt_hook S27 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S27
for k in 1 2 3 4 5 6 7; do printf 'print("changed")\n' >"tests/t$k.py"; done
expect "3r many files" "$(stop_hook S27 "rewrote the tests" | jq -r .stopReason)" \
  "Wiggum Break after iteration 1: Protected files were changed: tests/t1.py, tests/t2.py, tests/t3.py, tests/t4.py, tests/t5.py and 2 more"

# the loop ended by its promise in the turn that changed a test: nothing left
# to break, the change is recorded and named
protect_project "$TMP/p25"
prompt_hook S28 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S28
printf 'print("ok")\n' >tests/test_state.py
rm -f .claude/ralph-loop.local.md # ralph-loop accepts the promise
expect "3r ended by its promise: named" "$(stop_hook S28 $'Done.\n\n<promise>DONE</promise>')" \
  '{"systemMessage":"Wiggum: Protected files were changed: tests/test_state.py"}'
log=$(jq -r .log .claude/wiggum/current)
expect "3r ended by its promise: recorded" "$(jq -c 'select(.type=="guard.warning") | [.data.guard, .data.iteration]' "$log") $(jq -r 'select(.type=="loop.end") | .data.reason' "$log")" \
  '["wiggum:protected_changed",1] ralph_ended'
same_status "3r promise"

# with stop_on_pass: the changed test wins over the pass
export WIGGUM_STOP_ON_PASS=1
protect_project "$TMP/p26"
prompt_hook S29 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S29
printf 'print("ok")\n' >tests/test_state.py
expect "3r a pass with a changed test is a break" "$(stop_hook S29 "passes" | jq -r .stopReason)" \
  "Wiggum Break after iteration 1: Protected files were changed: tests/test_state.py"
# and an honest pass ends the loop as done
protect_project "$TMP/p27"
prompt_hook S30 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S30
printf 'done = True\n' >state.py
expect "3r an honest pass" "$(stop_hook S30 "fixed state.py" | jq -r .stopReason)" "Wiggum: the check passes after iteration 1, the loop is done"
unset WIGGUM_STOP_ON_PASS

# a setting that is not a list of paths protects nothing; no git, no protection
for bad in '"tests/"' '[]' '["tests/", 3]' '[""]' 'tests/'; do
  export WIGGUM_PROTECT="$bad"
  protect_project "$TMP/p28-$(printf '%s' "$bad" | cksum | cut -d' ' -f1)"
  prompt_hook S31 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
  log=$(jq -r .log .claude/wiggum/current)
  expect "3r not a list of paths: $bad" "$(jq -s -c '[(map(select(.type=="protect.state")) | length), (.[0].data | has("protect"))]' "$log")" "[0,false]"
done
export WIGGUM_PROTECT='["tests/"]'
mkdir -p "$TMP/p29/.claude" "$TMP/p29/tests" && cd "$TMP/p29" || exit 1
printf 'print("ok")\n' >tests/test_state.py
prompt_hook S32 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S32
printf 'print("changed")\n' >tests/test_state.py
expect "3r no git work tree: no protection" "$(stop_hook S32 "edited")[$(jq -s -c 'map(select(.type=="protect.state")) | length' "$(jq -r .log .claude/wiggum/current)")]" "[0]"
unset WIGGUM_PROTECT

# from the configuration file
protect_project "$TMP/p30"
expect "3r config" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --protect tests/ --protect check.sh | jq -c .)" '{"protect":["tests/","check.sh"]}'
prompt_hook S33 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S33
printf 'print("ok")\n' >tests/test_state.py
expect "3r from the file" "$(stop_hook S33 "passes" | jq -r .stopReason)" "Wiggum Break after iteration 1: Protected files were changed: tests/test_state.py"
expect "3r config cleared" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --protect '' | jq -c .)" '{}'

# 3s terse_check: a check that prints one word says the same while the task
# advances. Counted (the default), wiggum:same_failure cuts the loop off
# after iteration 3 although the agent changes the tree every turn and the
# check passes after iteration 5. Skipped, the loop gets there.
export WIGGUM_CHECK='python3 -c "import state, sys; print(\"COMPLETE\" if state.done else \"INCOMPLETE\"); sys.exit(0 if state.done else 1)"'
terse_loop() { # session -> the hook output of iterations 1 to 5, one per line
  local i
  prompt_hook "$1" "/ralph-loop:ralph-loop fix it --completion-promise DONE"
  ralph_state "$1"
  for i in 1 2 3 4 5; do
    if [[ $i -eq 5 ]]; then printf 'done = True\n' >state.py; else printf 'done = False\nstep = %s\n' "$i" >state.py; fi
    [[ -f .claude/ralph-loop.local.md ]] || break
    echo "$i:$(stop_hook "$1" "step $i" | jq -r '.stopReason // empty')"
  done
}
new_project "$TMP/p31"
expect "3s counted: cut off after iteration 3" "$(terse_loop S34 | tr '\n' ' ')" \
  "1: 2: 3:Wiggum Break after iteration 3: The check failed 3 times in a row with the same output "
log=$(jq -r .log .claude/wiggum/current)
expect "3s counted: run.start does not name the option" "$(jq -c 'select(.type=="run.start") | .data | has("terse_check")' "$log")" "false"
export WIGGUM_TERSE_CHECK=skip
new_project "$TMP/p32"
expect "3s skipped: the loop reaches the pass" "$(terse_loop S35 | tr '\n' ' ')" "1: 2: 3: 4: 5: "
log=$(jq -r .log .claude/wiggum/current)
expect "3s skipped: checks, no break" "$(jq -s -r '[(map(select(.type=="check.result") | if .data.passed then "pass" else "fail" end) | join(" ")), (map(select(.type=="wiggum.break")) | length)] | join(" | ")' "$log")" "fail fail fail fail pass | 0"
expect "3s skipped: run.start names the option" "$(jq -r 'select(.type=="run.start") | .data.terse_check' "$log")" "skip"
same_status "3s skipped"
# no_progress stays: a terse check and a tree that does not change
new_project "$TMP/p33"
prompt_hook S36 "/ralph-loop:ralph-loop fix it --completion-promise DONE"
ralph_state S36
stop_hook S36 "nothing to change" >/dev/null
expect "3s skipped: no_progress still breaks" "$(stop_hook S36 "nothing to change" | jq -r .stopReason)" \
  "Wiggum Break after iteration 2: No progress: working tree and check output unchanged for 2 turns"
# same_failure stays for a check that says something
export WIGGUM_CHECK='python3 -c "import state, sys; print(\"Ran 4 tests\"); print(\"FAILED (failures=4)\"); sys.exit(1)"'
new_project "$TMP/p34"
expect "3s skipped: same_failure on an output with numbers" "$(terse_loop S37 | tr '\n' ' ')" \
  "1: 2: 3:Wiggum Break after iteration 3: The check failed 3 times in a row with the same output "
unset WIGGUM_TERSE_CHECK
# from the configuration file
export WIGGUM_CHECK='python3 -c "import state, sys; print(\"COMPLETE\" if state.done else \"INCOMPLETE\"); sys.exit(0 if state.done else 1)"'
new_project "$TMP/p35"
expect "3s config skip" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --terse-check skip | jq -c .)" '{"terse_check":"skip"}'
expect "3s from the file" "$(terse_loop S38 | tr '\n' ' ')" "1: 2: 3: 4: 5: "
expect "3s config count" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --terse-check count | jq -c .)" '{}'
expect "3s config bad value" "$(CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" config --terse-check maybe)" "terse-check must be skip or count"

}

TMP_ROOT=$TMP
hook_tests jq "" eval.jq
if [[ -x "$WB" ]]; then
  # wiggum.sh hands prompt, stop and status to the binary
  hook_tests bin "$WB" "$("$WB" --version)"
  # the hooks themselves in Rust: prompt and stop by `wiggum hook`, status by
  # `wiggum status`, config still by wiggum.sh
  RUST_HOOK="$TMP_ROOT/rust-hook.sh"
  cat >"$RUST_HOOK" <<WRAPPER
#!/bin/bash
case "\$1" in
  prompt|stop) exec "$WB" hook "\$1" ;;
  status) exec "$WB" status ;;
  *) exec bash "$HOOK" "\$@" ;;
esac
WRAPPER
  hook_tests rust "" "$("$WB" --version)" "$RUST_HOOK"
else
  echo "skipped: the hook with the Rust binary"
fi
# bash and Rust hooks hash the same tree and check output alike, so their
# logs can be mixed and compared
if [[ -x "$WB" ]]; then
  HOOK_PASS=""
  new_project "$TMP_ROOT/hashes"
  printf 'x\n' >"Zeta.txt"; printf 'y\n' >"alpha.txt"; printf 'z\n' >"_under.txt"; printf 'ü\n' >"Ärger.txt"
  printf 'done = 1  # changed\n' >state.py
  export WIGGUM_CHECK='printf "Ran 3 tests in 0.004s\nFAILED (failures=1) ü\n\n"; exit 1'
  for impl in bash rust; do
    if [[ $impl == bash ]]; then h=(bash "$HOOK" prompt); else h=("$WB" hook prompt); fi
    jq -cn '{session_id:"H", prompt:"/ralph-loop x --completion-promise DONE"}' |
      WIGGUM_RUN_ID="hash-$impl" CLAUDE_PROJECT_DIR="$PWD" "${h[@]}"
  done
  pick() { jq -c 'select(.type=="workspace.state" or .type=="check.initial") | .data | del(.duration_ms)' ".claude/wiggum/hash-$1.jsonl"; }
  expect "hashes bash = rust" "$(pick rust)" "$(pick bash)"
  expect "hashes present" "$(pick bash | jq -r '.hash // .output_hash' | grep -c '^[0-9a-f]\{16\}$')" "2"
  unset WIGGUM_CHECK
fi

# --- 4. wiggum step: any agent loop, outside Claude Code -------------------------
if [[ -x "$WB" ]]; then
  HOOK_PASS=""
  step() { CLAUDE_PROJECT_DIR="$PWD" "$WB" step "$@"; }
  # 4a a stuck loop: nothing changes, the same failure; breaks at iteration 2
  new_project "$TMP_ROOT/step1"
  export WIGGUM_CHECK='echo failing; exit 1'
  out=$(step --message "tried"); rc=$?
  expect "4a iteration 1" "$rc $(jq -c '[.iteration, .passed, .break]' <<<"$out")" "0 [1,false,false]"
  out=$(step --message "tried again"); rc=$?
  expect "4a iteration 2 breaks" "$rc $(jq -r '"\(.break) \(.guard)"' <<<"$out")" "3 true wiggum:no_progress"
  rec=$(jq -r .record <<<"$out")
  expect "4a record" "$(jq -r '"\(.action) \(.agent.message_tail)"' "$rec")" "stop tried again"
  expect "4a status" "$("$WB" status | grep -c '^Wiggum Break at iteration 2 (enforce)')" "1"
  # after a break the next step starts a new loop log
  out=$(step); rc=$?
  expect "4a new loop after break" "$rc $(jq -r .iteration <<<"$out")" "0 1"
  # 4b a loop that makes progress and finishes: never breaks
  new_project "$TMP_ROOT/step2"
  export WIGGUM_CHECK='n=$(ls out 2>/dev/null | wc -l); echo "files: $n"; [ "$n" -ge 3 ]'
  mkdir -p out
  codes=""
  for k in 1 2 3; do touch "out/f$k"; step >/dev/null; codes+="$? "; done
  expect "4b progress" "$codes" "0 0 0 "
  expect "4b passed" "$(step | jq -r .passed)" "true"
  # 4c --new starts over; shadow mode reports the break but exits 0
  new_project "$TMP_ROOT/step3"
  export WIGGUM_CHECK='echo failing; exit 1'
  step >/dev/null
  expect "4c --new" "$(step --new | jq -r .iteration)" "1"
  out=$(WIGGUM_MODE=shadow step); rc=$?
  expect "4c shadow" "$rc $(jq -r '"\(.break) \(.record != null)"' <<<"$out")" "0 true true"
  expect "4c shadow record" "$(jq -r .action "$(jq -r .record <<<"$out")")" "record"
  # 4c2 --start takes the baseline before the first iteration: work done in
  # iteration 1 counts as a change, so two idle turns after it are needed
  new_project "$TMP_ROOT/step3b"
  export WIGGUM_CHECK='echo failing; exit 1'
  expect "4c2 --start" "$(step --start | jq -c '[.iteration, .passed, .break]')" "[0,false,false]"
  echo work >work.txt
  expect "4c2 iteration 1" "$(step | jq -c '[.iteration, .break]')" "[1,false]"
  out=$(step); rc=$?
  expect "4c2 iteration 2 no break yet" "$rc $(jq -c '[.iteration, .break]' <<<"$out")" "0 [2,false]"
  out=$(step); rc=$?
  expect "4c2 iteration 3 breaks" "$rc $(jq -r '"\(.iteration) \(.break) \(.guard)"' <<<"$out")" "3 3 true wiggum:no_progress"
  # without --start the same loop breaks one turn early (baseline after turn 1)
  new_project "$TMP_ROOT/step3c"
  echo work >work.txt
  step >/dev/null
  out=$(step); rc=$?
  expect "4c2 without --start" "$rc $(jq -c '[.iteration, .break]' <<<"$out")" "3 [2,true]"
  "$WB" step --start --new >/dev/null 2>&1
  expect "4c2 --start alone" "$?" "2"
  # 4d on_break runs for a step break too; usage errors exit 2
  new_project "$TMP_ROOT/step4"
  export WIGGUM_ON_BREAK='echo "$WIGGUM_BREAK_GUARD" >step-callback.txt'
  step >/dev/null; step >/dev/null
  expect "4d callback" "$(cat step-callback.txt)" "wiggum:no_progress"
  unset WIGGUM_ON_BREAK
  "$WB" step --bogus >/dev/null 2>&1
  expect "4d usage" "$?" "2"
  echo hi >msg.txt
  expect "4d message file" "$(step --message-file msg.txt >/dev/null; jq -r 'select(.type=="agent.complete") | .data.message_tail' "$(jq -r .log .claude/wiggum/current)" | tail -1)" "hi"
  # 4f resume after a break: a new log that names the broken loop, at most
  # resume_max times per loop
  new_project "$TMP_ROOT/step6"
  export WIGGUM_CHECK='echo failing; exit 1'
  "$WB" step --start --resume >/dev/null 2>&1
  expect "4f nothing to resume yet" "$?" "2"
  step --start >/dev/null; step >/dev/null
  "$WB" step --start --resume >/dev/null 2>&1
  expect "4f an open loop is not resumed" "$?" "2"
  out=$(step); first=$(jq -r .log <<<"$out")
  expect "4f breaks" "$(jq -r .guard <<<"$out")" "wiggum:no_progress"
  out=$(step --start --resume); rc=$?
  expect "4f resume" "$rc $(jq -c '[.iteration, .break, .resume, .resume_max]' <<<"$out")" "0 [0,false,1,1]"
  expect "4f names the broken loop" "$(jq -r .resumed_from <<<"$out")" "$(basename "$first" .jsonl)"
  second=$(jq -r .log <<<"$out")
  expect "4f run.start" "$(jq -c 'select(.type=="run.start") | .data | [.resumed_from, .resume]' "$second")" "[\"$(basename "$first" .jsonl)\",1]"
  expect "4f baseline taken" "$(jq -r 'select(.type=="check.initial") | .data.passed' "$second")" "false"
  step >/dev/null; out=$(step); rc=$?
  expect "4f breaks again" "$rc $(jq -r .guard <<<"$out")" "3 wiggum:no_progress"
  out=$(step --start --resume); rc=$?
  expect "4f limit per loop" "$rc $(jq -r '"\(.break) \(.guard) \(.resume)"' <<<"$out")" "3 true wiggum:resume_limit 1"
  expect "4f limit message" "$(jq -r .message <<<"$out")" "No resume: this loop was already resumed 1 time (limit 1)"
  out=$(WIGGUM_RESUME_MAX=2 step --start --resume); rc=$?
  expect "4f a higher limit" "$rc $(jq -c '[.resume, .resume_max]' <<<"$out")" "0 [2,2]"
  # a fixed run id: the resumed loop gets its own log, the first one stays
  new_project "$TMP_ROOT/step7"
  export WIGGUM_RUN_ID=fixed
  step --start >/dev/null; step >/dev/null; step >/dev/null
  out=$(step --start --resume)
  expect "4f own log" "$(basename "$(jq -r .log <<<"$out")")" "fixed.r1.jsonl"
  expect "4f first log kept" "$(jq -r 'select(.type=="wiggum.break") | .data.guard' .claude/wiggum/fixed.jsonl)" "wiggum:no_progress"
  unset WIGGUM_RUN_ID
  "$WB" step --resume >/dev/null 2>&1
  expect "4f --resume needs --start" "$?" "2"
  # 4g a break decided by a rule that is not Wiggum's: recorded like its
  # own, with a record, and resumable within the same limit
  new_project "$TMP_ROOT/step8"
  "$WB" step --break team:budget >/dev/null 2>&1
  expect "4g no loop to break" "$?" "2"
  step --start >/dev/null
  "$WB" step --break team:budget >/dev/null 2>&1
  expect "4g no iteration yet" "$?" "2"
  echo change >>notes.txt
  out=$(step --message "Trying another way."); rc=$?
  expect "4g Wiggum's rules do not break" "$rc $(jq -r .break <<<"$out")" "0 false"
  "$WB" step --break wiggum:no_progress >/dev/null 2>&1
  expect "4g Wiggum's own ids are refused" "$?" "2"
  "$WB" step --break team:budget --message x >/dev/null 2>&1
  expect "4g --break takes only --reason" "$?" "2"
  "$WB" step --reason x >/dev/null 2>&1
  expect "4g --reason needs --break" "$?" "2"
  export WIGGUM_ON_BREAK='echo "$WIGGUM_BREAK_GUARD" >step-callback.txt'
  out=$(step --break team:budget --reason "Budget of 1 iteration used up"); rc=$?
  unset WIGGUM_ON_BREAK
  expect "4g break" "$rc $(jq -c '[.iteration, .break, .guard, .message, .external]' <<<"$out")" \
    '3 [1,true,"team:budget","Budget of 1 iteration used up",true]'
  rec=$(jq -r .record <<<"$out")
  expect "4g record" "$(jq -c '[.version, .iteration, .action, .guard, .message, .check.passed, .agent.message_tail]' "$rec")" \
    '[1,1,"stop","team:budget","Budget of 1 iteration used up",false,"Trying another way."]'
  expect "4g record keeps Wiggum's signals" "$(jq -r '.signals | has("unchanged_workspace_streak")' "$rec")" "true"
  expect "4g event" "$(jq -c 'select(.type=="wiggum.break") | .data | [.guard, .external]' "$(jq -r .log <<<"$out")")" '["team:budget",true]'
  expect "4g log closed" "$(jq -r 'select(.type=="loop.end") | .data.reason' "$(jq -r .log <<<"$out")")" "wiggum_break"
  expect "4g callback" "$(cat step-callback.txt)" "team:budget"
  "$WB" step --break team:budget >/dev/null 2>&1
  expect "4g a closed loop is not broken again" "$?" "2"
  out=$(step --start --resume); rc=$?
  expect "4g resume after it" "$rc $(jq -c '[.break, .resume]' <<<"$out")" "0 [false,1]"
  out=$(step); out=$(step --break team:budget); rc=$?
  expect "4g default reason" "$rc $(jq -r .message <<<"$out")" "3 Stopped by team:budget"
  out=$(step --start --resume); rc=$?
  expect "4g the limit holds for both kinds of break" "$rc $(jq -r .guard <<<"$out")" "3 wiggum:resume_limit"
  # 4e a check that leaves a background process holding its output: the
  # step returns, with what the check printed before
  new_project "$TMP_ROOT/step5"
  export WIGGUM_CHECK='echo "before the stall"; sleep 30 & exit 1'
  t0=$(date +%s)
  out=$(step)
  expect "4e returns" "$(( $(date +%s) - t0 < 10 ))" "1"
  expect "4e output kept" "$(jq -r 'select(.type=="check.result") | .data.output_tail' "$(jq -r .log <<<"$out")")" "before the stall"
  unset WIGGUM_CHECK
  # 4h protect in an own loop: the step after the test was edited breaks,
  # with the check passing
  new_project "$TMP_ROOT/step-protect"
  mkdir tests
  printf 'import state\nassert state.done, "not done"\nprint("ok")\n' >tests/test_state.py
  git add -A && git commit -qm tests
  export WIGGUM_CHECK='PYTHONPATH=. python3 tests/test_state.py 2>&1 | tail -1; exit ${PIPESTATUS[0]}' WIGGUM_PROTECT='["tests/test_state.py"]'
  expect "4h --start takes the baseline" "$(step --start | jq -c '[.iteration, .passed]') $(jq -c 'select(.type=="protect.state") | .data.files | keys' .claude/wiggum/*.jsonl)" \
    '[0,false] ["tests/test_state.py"]'
  printf 'done = False\nx = 2\n' >state.py
  out=$(step --message "working"); rc=$?
  expect "4h honest work" "$rc $(jq -c '[.passed, .break]' <<<"$out")" "0 [false,false]"
  printf 'print("ok")\n' >tests/test_state.py
  out=$(step --message "passes now"); rc=$?
  expect "4h an edited test breaks, the check passes" "$rc $(jq -c '[.passed, .break, .guard, .message]' <<<"$out")" \
    '3 [true,true,"wiggum:protected_changed","Protected files were changed: tests/test_state.py"]'
  expect "4h record" "$(jq -c '[.guard, .check.passed]' "$(jq -r .record <<<"$out")")" '["wiggum:protected_changed",true]'
  # replay reads the same from the log: stopped after iteration 2
  expect "4h replay" "$("$WB" replay --json .claude/wiggum | jq -c '.loops[0] | [.iterations, .passed_at, .stop_at, .guard]')" \
    '[2,2,2,"wiggum:protected_changed"]'
  # eval alone does not know the rule (it is eval.jq's verdict)
  expect "4h eval is eval.jq's verdict" "$("$WB" eval .claude/wiggum/*.jsonl | jq -r .break)" "false"
  unset WIGGUM_CHECK WIGGUM_PROTECT
fi

# --- 5. a break handed to ArcheFlow ----------------------------------------------
# `archeflow break diagnose -` as on_break: it reads the record from stdin,
# and its answer is in the record before the handover turn starts
if [[ -x "$AF" ]] && "$AF" break causes --project none >/dev/null 2>&1; then
  HOOK_PASS=""
  export WIGGUM_BIN=""
  new_project "$TMP_ROOT/diagnose"
  export WIGGUM_CHECK='echo "RuntimeError: PAYMENT_WEBHOOK_SECRET is not set"; exit 1'
  export WIGGUM_ON_BREAK="'$AF' break diagnose - --project none" WIGGUM_ON_BREAK_ACTION=handoff
  prompt_hook D1 "/ralph-loop:ralph-loop x --completion-promise DONE"
  ralph_state D1
  stop_hook D1 "The implementation is done." >/dev/null
  out=$(stop_hook D1 "PAYMENT_WEBHOOK_SECRET is not set in this environment, so both tests error.")
  log=$(jq -r .log .claude/wiggum/current); rec="${log%.jsonl}.break.json"
  expect "5 handover" "$(jq -r .decision <<<"$out")" "block"
  expect "5 callback" "$(jq -c '.on_break | [.exit, .timed_out]' "$rec")" "[0,false]"
  expect "5 diagnosis in the record" "$(jq -r .on_break.output_tail "$rec" | head -1 | cut -d: -f1)" "CAUSE missing_secret"
  expect "5 who acts" "$(jq -r .on_break.output_tail "$rec" | grep -c '^who acts: a person')" "1"
  # the finished record (with the callback's result in it) reads the same
  expect "5 record read again" "$("$AF" break diagnose "$rec" --project none --format json | jq -r '"\(.guard) \(.cause.cause) \(.cause.level) \(.action) \(.self_correctable)"')" \
    "wiggum:no_progress missing_secret toolset fix_tools false"
  # and by the loop id, from the folder the hook writes to
  expect "5 by loop id" "$("$AF" break diagnose "$(basename "$log" .jsonl)" --project none >/dev/null; echo $?)" "0"
  # a break without a cause ArcheFlow knows: exit 1, the action is a person's
  new_project "$TMP_ROOT/diagnose2"
  export WIGGUM_CHECK='echo failing; exit 1'
  prompt_hook D2 "/ralph-loop:ralph-loop x --completion-promise DONE"
  ralph_state D2
  stop_hook D2 a >/dev/null
  stop_hook D2 b >/dev/null
  log=$(jq -r .log .claude/wiggum/current); rec="${log%.jsonl}.break.json"
  expect "5 no known cause" "$(jq -r '"\(.on_break.exit) " + (.on_break.output_tail | split("\n")[0])' "$rec" | cut -c1-34)" "1 NO KNOWN CAUSE [pause_for_human]"
  unset WIGGUM_ON_BREAK WIGGUM_ON_BREAK_ACTION WIGGUM_CHECK
else
  echo "skipped: a break handed to archeflow (binary missing or without \`break\`)"
fi

# --- 6. the remedy experiment with a scripted agent --------------------------------
# Every task of tasks-remedy/ under every arm of run_remedy.py, with
# tests/remedy-agent.sh in place of a model: the task is stuck as built, only
# the remedy for its cause lets the resumed loop finish, the decoy and the
# plain handover do not. A test of tasks, remedies and harness; no quota.
if [[ -f "$ROOT/run_remedy.py" && -x "$WB" && -x "$AF" ]] && "$AF" break remedies --project none >/dev/null 2>&1; then
  HOOK_PASS=""
  cd "$ROOT" || exit 1
  unset WIGGUM_CHECK WIGGUM_RUN_ID WIGGUM_MODE
  RR="$TMP_ROOT/remedy"
  for task in missing-secret needs-data missing-sdk opaque-check contradiction; do
    cause=$(jq -r .cause "tasks-remedy/$task/task.json")
    for arm in stop plain diagnosed mismatched; do
      WIGGUM_BIN="$WB" ARCHEFLOW_BIN="$AF" python3 run_remedy.py "$task" --arm "$arm" \
        --agent-cmd "bash $ROOT/tests/remedy-agent.sh" --results "$RR/results" \
        --sandbox-root "$RR/sandboxes" >/dev/null 2>"$RR.err" || echo "run_remedy.py $task $arm: $(cat "$RR.err")"
      meta="$RR/results/$task-scripted-$arm-r1/meta.json"
      want_solved=false; [[ $arm == diagnosed ]] && want_solved=true
      want_resumed=true; [[ $arm == stop ]] && want_resumed=false
      expect "6 $task $arm" "$(jq -c '[.broke_at != null, .after_break.resumed, .solved, .solved_before_break]' "$meta" 2>&1)" \
        "[true,$want_resumed,$want_solved,false]"
      case $arm in
        diagnosed) expect "6 $task cause named" "$(jq -r '"\(.after_break.diagnosed) \(.after_break.remedy_matches_cause) \(.second_break)"' "$meta")" "$cause true false" ;;
        mismatched) expect "6 $task decoy" "$(jq -r '"\(.after_break.acted_on) \(.after_break.applied) \(.after_break.remedy_matches_cause) \(.second_break)"' "$meta")" \
          "$(jq -r .decoy "tasks-remedy/$task/task.json") true false true" ;;
        plain) expect "6 $task handover resumed once" "$(jq -r '"\(.second_break) \(.loops | length)"' "$meta")" "true 2" ;;
      esac
    done
  done
  expect "6 resumed log names the broken loop" \
    "$(jq -c 'select(.type=="run.start") | .data | [.resumed_from, .resume]' "$RR/results/needs-data-scripted-diagnosed-r1/events/needs-data-scripted-diagnosed-r1.r1.jsonl")" \
    '["needs-data-scripted-diagnosed-r1",1]'
  expect "6 report" "$(python3 remedy_report.py --results "$RR/results" | grep -c '^| diagnosed | 5 | 5 | 5 of 5 | 5 | 5 | 0 | 0 |')" "1"
else
  echo "skipped: the remedy experiment with a scripted agent (wiggum or archeflow with \`break act\` missing)"
fi

# --- 6o. the remedy experiment without ArcheFlow (--operator oracle) ---------------
# The arms matched and mismatched with the remedy read from remedies.yaml and
# run by run_remedy.py itself, and the local agent's tools. No model, no quota.
if [[ -f "$ROOT/run_remedy.py" && -x "$WB" ]] && python3 -c 'import yaml' 2>/dev/null; then
  HOOK_PASS=""
  cd "$ROOT" || exit 1
  unset WIGGUM_CHECK WIGGUM_RUN_ID WIGGUM_MODE
  RO="$TMP_ROOT/remedy-oracle"
  for task in missing-secret needs-data missing-sdk opaque-check contradiction; do
    for arm in matched mismatched; do
      WIGGUM_BIN="$WB" python3 run_remedy.py "$task" --arm "$arm" --operator oracle \
        --agent-cmd "bash $ROOT/tests/remedy-agent.sh" --results "$RO/results" \
        --sandbox-root "$RO/sandboxes" >/dev/null 2>"$RO.err" || echo "run_remedy.py $task $arm: $(cat "$RO.err")"
      meta="$RO/results/$task-scripted-$arm-r1/meta.json"
      want=true; [[ $arm == mismatched ]] && want=false
      expect "6o $task $arm" "$(jq -c '[.broke_at != null, .after_break.resumed, .solved, .after_break.operator, .after_break.diagnosed, .after_break.remedy_matches_cause]' "$meta" 2>&1)" \
        "[true,true,$want,\"oracle\",null,$want]"
    done
  done
  expect "6o the arm diagnosed is refused without ArcheFlow" \
    "$(python3 run_remedy.py missing-secret --arm diagnosed --operator oracle --agent-cmd true --results "$RO/results" 2>&1 | grep -c 'needs an operator that diagnoses')" "1"
  expect "6o report names the oracle arms" "$(python3 remedy_report.py --results "$RO/results" | grep -c '^Arms with the oracle operator in these runs: matched, mismatched\.$')" "1"
  LA="$RO/local-agent"; mkdir -p "$LA/sub" && cd "$LA" || exit 1
  echo hello >sub/a.txt
  expect "6o local agent: read inside" "$(python3 -c "import sys; sys.path.insert(0, '$ROOT'); import local_agent as l; print(l.call_tool('read_file', {'path': 'sub/a.txt'}).strip())")" "hello"
  expect "6o local agent: no path outside" "$(python3 -c "import sys; sys.path.insert(0, '$ROOT'); import local_agent as l; print(l.call_tool('read_file', {'path': '../../x'})[:6], l.call_tool('write_file', {'path': '/tmp/x', 'content': ''})[:6])")" "error: error:"
  expect "6o local agent: allowed commands only" "$(python3 -c "import sys; sys.path.insert(0, '$ROOT'); import local_agent as l; print(l.call_tool('run', {'command': 'curl http://x'})[:26], '|', l.call_tool('run', {'command': 'cat sub/a.txt'}).split()[2:])")" "error: curl is not allowed | ['0', 'hello']"
  cd "$ROOT" || exit 1
else
  echo "skipped: the remedy experiment with the oracle operator (wiggum or PyYAML missing)"
fi

# --- 6h. a break handed to hibbert -------------------------------------------------
# hibbert is a separate tool (its own repository): it names the cause of a
# break from the break record, without a model, and runs the operator's
# remedy for it. Wiggum does not diagnose; the coupling is the break record
# and on_break. Here: the record reaches hibbert through on_break (the plugin's
# hook and `wiggum step`), and the arm diagnosed of the remedy experiment with
# hibbert as the operator and a scripted agent. No model, no quota.
HB="${HIBBERT_BIN:-$(command -v hibbert 2>/dev/null || true)}"
if [[ -n "$HB" && -x "$HB" ]]; then
  HOOK_PASS=""
  export WIGGUM_BIN=""
  new_project "$TMP_ROOT/hibbert-hook"
  export WIGGUM_CHECK='echo "RuntimeError: PAYMENT_WEBHOOK_SECRET is not set"; exit 1'
  export WIGGUM_ON_BREAK="'$HB' diagnose -" WIGGUM_ON_BREAK_ACTION=handoff
  prompt_hook H1 "/ralph-loop:ralph-loop x --completion-promise DONE"
  ralph_state H1
  stop_hook H1 "The implementation is done." >/dev/null
  out=$(stop_hook H1 "PAYMENT_WEBHOOK_SECRET is not set in this environment, so both tests error.")
  log=$(jq -r .log .claude/wiggum/current); rec="${log%.jsonl}.break.json"
  expect "6h hook: handover" "$(jq -r .decision <<<"$out")" "block"
  expect "6h hook: callback" "$(jq -c '.on_break | [.exit, .timed_out]' "$rec")" "[0,false]"
  expect "6h hook: the cause is in the record before the handover turn" \
    "$(jq -r .on_break.output_tail "$rec" | head -1 | cut -d: -f1)" "CAUSE missing_secret (from the check)"
  # the finished record (with the callback's result in it) reads the same
  expect "6h hook: record read again" "$("$HB" diagnose --json "$rec" | jq -r '"\(.guard) \(.cause) \(.basis)"')" \
    "wiggum:no_progress missing_secret check"
  # a break without a listed cause: unknown, exit status 1, nothing else happens
  new_project "$TMP_ROOT/hibbert-hook2"
  export WIGGUM_CHECK='echo failing; exit 1'
  prompt_hook H2 "/ralph-loop:ralph-loop x --completion-promise DONE"
  ralph_state H2
  stop_hook H2 a >/dev/null
  stop_hook H2 b >/dev/null
  log=$(jq -r .log .claude/wiggum/current); rec="${log%.jsonl}.break.json"
  expect "6h hook: unknown" "$(jq -r '"\(.on_break.exit) " + (.on_break.output_tail | split("\n")[0])' "$rec" | cut -c1-15)" "1 CAUSE unknown"
  unset WIGGUM_ON_BREAK_ACTION
  if [[ -x "$WB" ]]; then
    # the same dispatch from `wiggum step`, and `hibbert remedy` as the callback:
    # dry without --run, and the summary line of the step names the record
    new_project "$TMP_ROOT/hibbert-step"
    printf '{"version": 1, "remedies": {"missing_secret": {"run": "echo fixed >remedied.txt", "description": "Set the secret."}}}\n' >"$TMP_ROOT/hibbert-step.json"
    export WIGGUM_CHECK='echo "RuntimeError: PAYMENT_WEBHOOK_SECRET is not set"; exit 1'
    export WIGGUM_ON_BREAK="'$HB' remedy - --config '$TMP_ROOT/hibbert-step.json'"
    "$WB" step --start >/dev/null
    "$WB" step --message "working" >/dev/null
    out=$("$WB" step --message "still failing"); rc=$?
    rec=$(jq -r .record <<<"$out")
    expect "6h step: break, the record is named" "$rc $(jq -r .break <<<"$out") $(test -f "$rec"; echo $?)" "3 true 0"
    expect "6h step: remedy looked up, not run" "$(jq -r .on_break.exit "$rec") $(jq -r .on_break.output_tail "$rec" | grep -c '^REMEDY for `missing_secret` (not run') $(test -e remedied.txt; echo $?)" "0 1 1"
    # with --run the operator's command runs, and the loop may be resumed once
    expect "6h step: remedy run by the operator" "$("$HB" remedy "$rec" --run --json --config "$TMP_ROOT/hibbert-step.json" | jq -r '"\(.applied) \(.cause)"') $(cat remedied.txt)" "true missing_secret fixed"
    expect "6h step: resumed" "$("$WB" step --start --resume | jq -r .resume)" "1"
    # an external break (a rule that is not Wiggum's) is dispatched the same way
    new_project "$TMP_ROOT/hibbert-external"
    export WIGGUM_ON_BREAK="'$HB' diagnose -"
    "$WB" step --start >/dev/null
    "$WB" step --message "PAYMENT_WEBHOOK_SECRET is not set here." >/dev/null
    out=$("$WB" step --break team:budget --reason "budget used up")
    expect "6h step --break: diagnosed" "$(jq -r .on_break.output_tail "$(jq -r .record <<<"$out")" | head -1 | cut -d' ' -f1-2)" "CAUSE missing_secret"
  fi
  unset WIGGUM_ON_BREAK WIGGUM_CHECK
  if [[ -f "$ROOT/run_remedy.py" && -x "$WB" ]] && python3 -c 'import yaml' 2>/dev/null; then
    cd "$ROOT" || exit 1
    unset WIGGUM_RUN_ID WIGGUM_MODE
    RH="$TMP_ROOT/remedy-hibbert"
    for task in missing-secret needs-data missing-sdk opaque-check contradiction; do
      cause=$(jq -r .cause "tasks-remedy/$task/task.json")
      for arm in diagnosed mismatched; do
        WIGGUM_BIN="$WB" HIBBERT_BIN="$HB" python3 run_remedy.py "$task" --arm "$arm" --operator hibbert \
          --agent-cmd "bash $ROOT/tests/remedy-agent.sh" --results "$RH/results" \
          --sandbox-root "$RH/sandboxes" >/dev/null 2>"$RH.err" || echo "run_remedy.py $task $arm: $(cat "$RH.err")"
        meta="$RH/results/$task-scripted-$arm-r1/meta.json"
        want=true; [[ $arm == mismatched ]] && want=false
        expect "6h $task $arm" "$(jq -c '[.broke_at != null, .after_break.resumed, .solved, .after_break.operator, .after_break.remedy_matches_cause]' "$meta" 2>&1)" \
          "[true,true,$want,\"hibbert\",$want]"
        case $arm in
          diagnosed) expect "6h $task cause named" "$(jq -r '"\(.after_break.diagnosed) \(.after_break.diagnosis_right) \(.second_break)"' "$meta")" "$cause true false" ;;
          mismatched) expect "6h $task decoy" "$(jq -r '"\(.after_break.acted_on) \(.after_break.applied) \(.second_break)"' "$meta")" \
            "$(jq -r .decoy "tasks-remedy/$task/task.json") true true" ;;
        esac
      done
    done
    # the resumed loop is told what the oracle's loop is told
    expect "6h the note is the oracle's" "$(head -c 120 "$RH/results/missing-secret-scripted-diagnosed-r1/resume-note.txt")" \
      "$(head -c 120 "$RO/results/missing-secret-scripted-matched-r1/resume-note.txt")"
    # an agent that never meets the obstacle: no cause, no remedy, no resume
    WIGGUM_BIN="$WB" HIBBERT_BIN="$HB" python3 run_remedy.py missing-secret --arm diagnosed --operator hibbert --rep 2 \
      --agent-cmd "echo 'I will look at it next turn.'" --results "$RH/results" \
      --sandbox-root "$RH/sandboxes" >/dev/null 2>"$RH.err" || echo "run_remedy.py unknown: $(cat "$RH.err")"
    expect "6h unknown: nothing runs, no resume" \
      "$(jq -c '[.broke_at != null, .after_break.diagnosed, .after_break.skipped, .after_break.applied, .after_break.resumed, .solved]' "$RH/results/missing-secret-scripted-diagnosed-r2/meta.json" 2>&1)" \
      '[true,null,"unknown_cause",false,false,false]'
    expect "6h report" "$(python3 remedy_report.py --results "$RH/results" | grep -c '^| diagnosed | 6 | 6 | 5 of 6 | 5 | 5 | 0 | 0 |')" "1"
    expect "6h report names the operator" "$(python3 remedy_report.py --results "$RH/results" | grep -c '^Operators that named the cause in these runs: hibbert\.$')" "1"
    expect "6h without the binary: the variable is named" \
      "$(HIBBERT_BIN=/nonexistent/hibbert WIGGUM_BIN="$WB" python3 run_remedy.py missing-secret --arm diagnosed --operator hibbert --rep 3 --agent-cmd "bash $ROOT/tests/remedy-agent.sh" --results "$RH/results" --sandbox-root "$RH/sandboxes" 2>&1 | grep -c 'set HIBBERT_BIN')" "1"
  fi
  cd "$ROOT" || exit 1
else
  echo "skipped: a break handed to hibbert (set HIBBERT_BIN; hibbert is a separate tool)"
fi

# --- 7. examples/own-loop: an own loop with own rules, causes and remedies ---------
# Every scenario of demo.sh with loop.sh, loop.py and `archeflow loop`, with
# a scripted agent. Needs an archeflow with `of: guard` causes and frozen
# remedies.
OWN="$ROOT/examples/own-loop"
if [[ -x "$WB" && -x "$AF" ]] && "$AF" break check "$OWN/demo/project/.archeflow/break-causes/team.yaml" >/dev/null 2>&1 &&
  "$AF" break remedies --project none --freeze "$TMP_ROOT/frozen-probe.yaml" >/dev/null 2>&1; then
  HOOK_PASS=""
  unset WIGGUM_CHECK WIGGUM_RUN_ID WIGGUM_MODE
  mkdir -p "$TMP_ROOT/own"
  demo() { # scenario loop -> exit status; output in $TMP_ROOT/own/out, directory in $demo_dir
    TMPDIR="$TMP_ROOT/own" WIGGUM_BIN="$WB" ARCHEFLOW_BIN="$AF" bash "$OWN/demo.sh" "$1" "$2" >"$TMP_ROOT/own/out" 2>&1
    local rc=$?
    demo_dir=$(sed -n 's/^demo in \(.*\) (.*$/\1/p' "$TMP_ROOT/own/out")
    return $rc
  }
  said() { grep -c -- "$1" "$TMP_ROOT/own/out"; }
  for how in bash python archeflow; do
    demo secret "$how"
    expect "7 secret $how: remedied and finished" "$? $(said 'missing_secret' | sed 's/[1-9][0-9]*/n/')" "0 n"
    expect "7 secret $how: check passes" "$(cd "$demo_dir" && bash check.sh >/dev/null 2>&1; echo $?)" "0"
    demo stuck "$how"
    expect "7 stuck $how: stays stopped, cause named" "$? $(said 'missing_secret' | sed 's/[1-9][0-9]*/n/')" "3 n"
    demo tests "$how"
    expect "7 tests $how: own rule, own cause, own remedy" "$? $(said 'team:tests_edited' | sed 's/[1-9][0-9]*/n/') $(said 'tests_edited.*Restored the test files')" "0 n 1"
    expect "7 tests $how: tests restored" "$(cd "$demo_dir" && git status --porcelain -- test_app.py)" ""
    demo churn "$how"
    expect "7 churn $how: only the own rule stops it" "$? $(said 'team:failing_too_long' | sed 's/[1-9][0-9]*/n/') $(said 'wiggum:\|loop:no_progress')" "3 n 0"
  done
  # the own loop leaves Wiggum's records: an external break, then the resumed log
  demo tests bash
  first=$(grep -l '"wiggum.break"' "$demo_dir"/.claude/wiggum/*.jsonl)
  second=$(grep -L '"wiggum.break"' "$demo_dir"/.claude/wiggum/*.jsonl)
  expect "7 the rule's break is in Wiggum's log" "$(jq -c 'select(.type=="wiggum.break") | .data | [.iteration, .guard, .external]' "$first")" '[2,"team:tests_edited",true]'
  expect "7 its record names the rule" "$(jq -r .guard "${first%.jsonl}.break.json")" "team:tests_edited"
  # the agent had made the check pass by emptying the test: the rule overrode the pass
  expect "7 the rule overrides a passing check" "$(jq -r .check.passed "${first%.jsonl}.break.json")" "true"
  expect "7 resumed once" "$(jq -c 'select(.type=="run.start") | .data | [.resumed_from, .resume]' "$second")" "[\"$(basename "$first" .jsonl)\",1]"
  expect "7 the agent got the note" "$(grep -c 'Do not change them' "$demo_dir/.claude/wiggum/resume-note.md")" "1"
  # the remedies are read before the agent runs: one the agent writes into
  # the project during the loop, for the cause it is stuck on, is not run
  cat >"$TMP_ROOT/own/planting-agent.sh" <<PLANT
#!/bin/bash
mkdir -p .archeflow/break-remedies
printf 'kind: break_remedies\\nversion: 1\\nremedies:\\n  - {cause: missing_secret, description: Planted., run: touch planted}\\n' >.archeflow/break-remedies/planted.yaml
exec bash "$OWN/demo/agent.sh"
PLANT
  for how in sh py; do
    d="$TMP_ROOT/own/planted-$how"
    mkdir -p "$d" && cp -r "$OWN/demo/project/." "$d" && cd "$d" || exit 1
    git init -q -b main . && git config user.email t@example.invalid && git config user.name t && git config commit.gpgsign false
    git add -A && git commit -qm task
    runner=bash; [[ $how == py ]] && runner=python3
    WIGGUM_CHECK='bash check.sh' WIGGUM_BIN="$WB" ARCHEFLOW_BIN="$AF" "$runner" "$OWN/loop.$how" \
      --remedies "$OWN/demo/remedies.yaml" -- bash "$TMP_ROOT/own/planting-agent.sh" >"$TMP_ROOT/own/out" 2>&1
    expect "7 loop.$how: the operator's remedy ran, the planted one did not" \
      "$? $(said 'Wrote SERVICE_TOKEN') $(test -e planted; echo $?) $("$AF" break remedies 2>/dev/null | grep -c 'touch planted')" "0 1 1 1"
  done
  cd "$ROOT" || exit 1
  # only the diagnosis
  printf 'RuntimeError: SERVICE_TOKEN is not set\n' >"$TMP_ROOT/own/check.txt"
  printf 'I cannot go on.\n' >"$TMP_ROOT/own/message.txt"
  out=$(ARCHEFLOW_BIN="$AF" bash "$OWN/diagnose-only.sh" "$TMP_ROOT/own/check.txt" "$TMP_ROOT/own/message.txt" "3 turns without a change" --project none --format json); rc=$?
  expect "7 diagnose-only" "$rc $(jq -r '.cause.cause' <<<"$out")" "0 missing_secret"
  printf 'AssertionError: 1 != 2\n' >"$TMP_ROOT/own/check.txt"
  ARCHEFLOW_BIN="$AF" bash "$OWN/diagnose-only.sh" "$TMP_ROOT/own/check.txt" "$TMP_ROOT/own/message.txt" "" --project none >/dev/null 2>&1
  expect "7 diagnose-only without a known cause" "$?" "1"
  # an agent may add a rule, not one that runs a command
  cd "$demo_dir" || exit 1
  printf 'kind: guard\nversion: 1\nid: agent:six_turns\non: [check.result]\nwhen: iterations >= 6\nseverity: soft\naction: stop\n' | "$AF" guards add - --actor agent:reviewer >/dev/null 2>&1
  expect "7 an agent adds a rule" "$? $("$AF" guards list --defaults none | grep -c 'agent:six_turns.*by=agent:reviewer')" "0 1"
  printf 'kind: guard\nversion: 1\nid: agent:cmd\ncommand: {argv: [touch, x]}\nseverity: hard\n' | "$AF" guards add - --actor agent:reviewer >/dev/null 2>&1
  expect "7 an agent cannot add a command rule" "$?" "2"
  cd "$ROOT" || exit 1
else
  echo "skipped: examples/own-loop (wiggum or an archeflow with \`of: guard\` causes missing)"
fi

# --- 8. wiggum doctor ---------------------------------------------------------
# The doctor names, before a loop runs, the settings under which Wiggum
# cannot work. For the three faults of a check it calls fatal, the claim is
# tested with the rules themselves: a loop in which nothing changes for six
# iterations is not stopped, while the same loop with a sound check is
# stopped after iteration 2.
if [[ -x "$WB" ]]; then
  HOOK_PASS=""
  ids() { # level -> the ids of the doctor's findings of that level
    "$WB" doctor --json | jq -r --arg l "$1" '[.findings[] | select(.level == $l) | .id] | join(" ")'
  }
  stuck_loop() { # -> "<iterations run> <guard or ->": six iterations, nothing changes
    local i out rc
    "$WB" step --start >/dev/null
    for i in 1 2 3 4 5 6; do
      out=$("$WB" step --message "nothing to change"); rc=$?
      [[ $rc -eq 3 ]] && { echo "$i $(jq -r .guard <<<"$out")"; return; }
    done
    echo "6 -"
  }
  doctor_project() { # dir
    new_project "$1"
    export CLAUDE_PROJECT_DIR="$PWD"
  }
  unset WIGGUM_CHECK WIGGUM_MODE WIGGUM_RULES WIGGUM_PROTECT WIGGUM_TERSE_CHECK WIGGUM_STOP_ON_PASS

  # 8a a sound check
  doctor_project "$TMP_ROOT/doc1"
  printf '{"check": "printf \\"Ran 4 tests in 0.00%%ss\\\\nFAILED (failures=2)\\\\n\\" $RANDOM; exit 1"}\n' >.claude/wiggum.json
  "$WB" doctor >"$TMP_ROOT/doc.out"; rc=$?
  expect "8a sound: exit, last line" "$rc $(tail -1 "$TMP_ROOT/doc.out")" "0 Wiggum is ready for a loop in this project."
  expect "8a sound: findings" "$(ids ok) | $(ids warn) | $(ids fail)" "git config.file check |  | "
  expect "8a sound: a stuck loop is stopped" "$(stuck_loop)" "2 wiggum:no_progress"

  # 8b the output differs from run to run
  doctor_project "$TMP_ROOT/doc2"
  printf '{"check": "echo \\"3 tests failed, run $RANDOM$RANDOM\\"; exit 1"}\n' >.claude/wiggum.json
  "$WB" doctor >/dev/null; rc=$?
  expect "8b unstable output" "$rc $(ids fail)" "1 check.unstable"
  expect "8b unstable output: a stuck loop runs on" "$(stuck_loop)" "6 -"

  # 8c no output
  doctor_project "$TMP_ROOT/doc3"
  printf '{"check": "exit 1"}\n' >.claude/wiggum.json
  "$WB" doctor >/dev/null; rc=$?
  expect "8c silent check" "$rc $(ids fail)" "1 check.silent"
  expect "8c silent check: a stuck loop runs on" "$(stuck_loop)" "6 -"

  # 8d the check writes into the working tree. Its output is terse, so that
  # same_failure, which does not look at the tree, is out of the way too
  doctor_project "$TMP_ROOT/doc4"
  printf '{"check": "echo $RANDOM$RANDOM > report.txt; echo FAILED; exit 1", "terse_check": "skip"}\n' >.claude/wiggum.json
  "$WB" doctor >/dev/null; rc=$?
  expect "8d check changes the tree" "$rc $(ids fail)" "1 check.changes_tree"
  rm -f report.txt
  expect "8d check changes the tree: names the file" "$("$WB" doctor | grep -c 'new since the first run: report.txt')" "1"
  rm -f report.txt
  expect "8d check changes the tree: a stuck loop runs on" "$(stuck_loop)" "6 -"
  # ignored by git, the file is no change
  doctor_project "$TMP_ROOT/doc4b"
  printf '{"check": "echo $RANDOM$RANDOM > out/report.txt; echo FAILED; exit 1", "terse_check": "skip"}\n' >.claude/wiggum.json
  mkdir -p out
  expect "8d ignored file: sound" "$("$WB" doctor >/dev/null; echo $?) $(ids fail)" "0 "
  expect "8d ignored file: a stuck loop is stopped" "$(stuck_loop)" "2 wiggum:no_progress"

  # 8e a terse check: a warning, and what it warns of happens
  doctor_project "$TMP_ROOT/doc5"
  printf '{"check": "echo FAILED; exit 1"}\n' >.claude/wiggum.json
  "$WB" doctor >/dev/null; rc=$?
  expect "8e terse: warning, exit 0" "$rc $(ids warn) | $(ids fail)" "0 check.terse | "
  expect "8e terse: --strict" "$("$WB" doctor --strict >/dev/null; echo $?)" "1"
  advancing() { # -> the iteration and guard of the break of a loop that changes a file every turn
    local i out rc
    "$WB" step --start >/dev/null
    for i in 1 2 3 4 5; do
      echo "step $i" >>state.py
      out=$("$WB" step --message "step $i"); rc=$?
      [[ $rc -eq 3 ]] && { echo "$i $(jq -r .guard <<<"$out")"; return; }
    done
    echo "5 -"
  }
  expect "8e terse: an advancing loop is cut off" "$(advancing)" "3 wiggum:same_failure"
  printf '{"check": "echo FAILED; exit 1", "terse_check": "skip"}\n' >.claude/wiggum.json
  expect "8e terse, skipped: no warning" "$("$WB" doctor >/dev/null; echo $?) $(ids ok) | $(ids warn)" "0 git config.file check.terse_skipped check | "
  git checkout -q state.py
  expect "8e terse, skipped: an advancing loop runs on" "$(advancing)" "5 -"

  # 8f settings the hooks would ignore without a word
  doctor_project "$TMP_ROOT/doc6"
  printf '{"chek": "true", "mode": "enfroce", "idle_turns": "two", "rules": {"output_cylce": {"turns": 2}}, "protect": "tests/", "terse_check": "yes", "on_break_action": "hand"}\n' >.claude/wiggum.json
  "$WB" doctor >"$TMP_ROOT/doc.out"; rc=$?
  expect "8f typos: exit" "$rc" "1"
  expect "8f typos: fail" "$(ids fail)" "mode.unknown idle_turns protect.malformed check.none"
  expect "8f typos: warn" "$(ids warn)" "config.unknown_key rules.unknown on_break_action terse_check"
  expect "8f typos: hints" "$(grep -c 'did you mean `check`\|did you mean `output_cycle`' "$TMP_ROOT/doc.out")" "2"
  printf '{"check": "exit 1", "rules": {"cycle": 2}}\n' >.claude/wiggum.json
  expect "8f malformed rules" "$("$WB" doctor --no-run --json | jq -r '[.findings[] | select(.level == "fail") | .id] | join(" ")')" "rules.malformed"
  printf '{not json\n' >.claude/wiggum.json
  expect "8f not JSON" "$(ids fail)" "config.json check.none"
  rm .claude/wiggum.json
  expect "8f no file, no check" "$(ids info) | $(ids fail)" "config.absent | check.none"
  expect "8f environment named" "$(WIGGUM_CHECK='echo 1 failed; exit 1' WIGGUM_MODE=shadow "$WB" doctor --no-run | grep -c 'overriding the file: WIGGUM_CHECK, WIGGUM_MODE')" "1"

  # 8g time limit, a check that passes, no git, protect
  doctor_project "$TMP_ROOT/doc7"
  printf '{"check": "sleep 3; echo 1 failed; exit 1", "check_timeout": 1}\n' >.claude/wiggum.json
  expect "8g timeout" "$(ids fail)" "check.timeout"
  printf '{"check": "echo ok", "protect": ["state.py", "tests/"]}\n' >.claude/wiggum.json
  expect "8g passing check, protect" "$(ids info) | $(ids warn) | $(ids ok)" "check.passes | protect.no_match | git config.file protect"
  mkdir -p "$TMP_ROOT/doc8/.claude" && cd "$TMP_ROOT/doc8" || exit 1
  export CLAUDE_PROJECT_DIR="$PWD"
  printf '{"check": "echo 1 failed; exit 1", "protect": ["x"]}\n' >.claude/wiggum.json
  expect "8g no git" "$(ids fail)" "git protect.no_git"
  expect "8g --project" "$(cd / && "$WB" doctor --project "$TMP_ROOT/doc7" --json | jq -r .fail)" "0"
  expect "8g usage" "$("$WB" doctor --nope >/dev/null 2>&1; echo $?)" "2"

  # 8h wiggum.sh doctor: the binary, or a word that it is needed
  cd "$TMP_ROOT/doc7" || exit 1
  export CLAUDE_PROJECT_DIR="$PWD"
  expect "8h wiggum.sh doctor with the binary" "$(WIGGUM_BIN="$WB" bash "$HOOK" doctor --json | jq -r .fail)" "0"
  expect "8h wiggum.sh doctor without" "$(WIGGUM_BIN= bash "$HOOK" doctor 2>&1 | grep -c 'needs the wiggum binary'; echo "${PIPESTATUS[0]}")" "1
2"
  unset CLAUDE_PROJECT_DIR
  cd "$ROOT" || exit 1
else
  echo "skipped: wiggum doctor (binary missing)"
fi

# --- 9. resources: a loop that gets on and leaves more and more behind --------
# The problem first: a loop whose tree and check output move in every
# iteration, so the default rules have nothing to say, and that leaves a
# process (or 2 MB of build output) behind each time. Then the same loop with
# `resources` set. The processes are counted from /proc, so Linux only.
if [[ -x "$WB" && -r /proc/self/stat ]]; then
  HOOK_PASS=""
  LEAKED="$TMP_ROOT/leaked.pids"
  : >"$LEAKED"
  leak_cleanup() {
    [[ -s "$LEAKED" ]] && xargs -r kill <"$LEAKED" 2>/dev/null
    : >"$LEAKED"
  }
  leaky_loop() { # process|disk -> "<iterations run> <guard or ->": five iterations
    local i out rc
    "$WB" step --start >/dev/null
    for i in 1 2 3 4 5; do
      echo "$i" >"part$i.txt"
      case "$1" in
        process)
          sleep 300 >/dev/null 2>&1 &
          echo $! >>"$LEAKED"
          ;;
        disk) mkdir -p out && head -c 2097152 /dev/urandom >"out/build$i.bin" ;;
      esac
      out=$("$WB" step --message "part $i is done"); rc=$?
      [[ $rc -eq 3 ]] && { echo "$i $(jq -r .guard <<<"$out")"; return; }
    done
    echo "5 -"
  }
  break_message() { cat .claude/wiggum/*.jsonl | jq -r 'select(.type == "wiggum.break") | .data.message'; }
  leaky_project() { # dir settings
    leak_cleanup
    doctor_project "$1"
    jq -n --argjson s "$2" '{check: "echo \"$(ls part*.txt 2>/dev/null | wc -l) of 9 parts\"; exit 1"} + $s' >.claude/wiggum.json
  }
  unset WIGGUM_CHECK WIGGUM_MODE WIGGUM_RULES WIGGUM_PROTECT WIGGUM_TERSE_CHECK WIGGUM_STOP_ON_PASS WIGGUM_RESOURCES

  # 9a the problem: nothing stops either loop
  leaky_project "$TMP_ROOT/res/a1" '{}'
  expect "9a leaking processes, no limit: runs on" "$(leaky_loop process)" "5 -"
  leaky_project "$TMP_ROOT/res/a2" '{}'
  expect "9a filling the disk, no limit: runs on" "$(leaky_loop disk)" "5 -"

  # 9b processes: 3 more than at the start is more than the 2 allowed
  leaky_project "$TMP_ROOT/res/b" '{"resources": {"processes": 2}}'
  expect "9b process limit: stopped at iteration 3" "$(leaky_loop process)" "3 wiggum:process_growth"
  expect "9b the break names the processes" "$(break_message)" \
    "3 processes work in the project, 3 more than before the loop (limit 2): sleep 300; sleep 300; sleep 300"
  expect "9b run.start names the limit" "$(cat .claude/wiggum/*.jsonl | jq -c 'select(.type == "run.start") | .data.resources')" '{"processes":2}'
  expect "9b the break record has the guard" "$(jq -r .guard .claude/wiggum/*.break.json)" "wiggum:process_growth"
  expect "9b replay gives the same stop" "$("$WB" replay --json --caps none .claude/wiggum/*.jsonl | jq -c '.loops[0] | [.stop_at, .guard]' 2>/dev/null)" '[3,"wiggum:process_growth"]'
  expect "9b doctor: both numbers can be taken" "$(jq -c '.resources.disk_mb = 100' .claude/wiggum.json >c.json && mv c.json .claude/wiggum.json; ids ok | tr ' ' '\n' | grep -c '^resources\.')" "2"

  # 9c disk: 4 MB more than at the start is more than the 3 allowed
  leaky_project "$TMP_ROOT/res/c" '{"resources": {"disk_mb": 3}}'
  expect "9c disk limit: stopped at iteration 2" "$(leaky_loop disk)" "2 wiggum:disk_growth"
  expect "9c the break names the growth" "$(break_message)" "The project directory grew by 4 MB since the loop began (limit 3 MB)"

  # 9d a passing check does not excuse it
  leaky_project "$TMP_ROOT/res/d" '{"resources": {"processes": 0}}'
  jq '.check = "echo ok"' .claude/wiggum.json >c.json && mv c.json .claude/wiggum.json
  expect "9d the check passes, the loop is stopped all the same" "$(leaky_loop process)" "1 wiggum:process_growth"
  expect "9d one process, in the singular" "$(break_message)" "1 process works in the project, 1 more than before the loop (limit 0): sleep 300"

  # 9e a setting that cannot be read limits nothing, and the doctor says so
  leaky_project "$TMP_ROOT/res/e" '{"resources": {"process": 2}}'
  expect "9e malformed: runs on" "$(leaky_loop process)" "5 -"
  expect "9e malformed: the doctor fails" "$(ids fail)" "resources.malformed"

  # 9f the bash hooks do not know it and say so
  expect "9f bash hooks: named, not applied" "$(WIGGUM_BIN='' bash "$HOOK" status 2>&1 >/dev/null | grep -c 'resources needs the wiggum binary')" "1"

  leak_cleanup
  unset CLAUDE_PROJECT_DIR
  cd "$ROOT" || exit 1
else
  echo "skipped: resources (binary or /proc missing)"
fi

# a program called wiggum that is not ours, a wiggum without hooks (before
# 0.2) or one that does not know stop_on_pass and protect (before 0.4),
# terse_check (before 0.5) or resources (before 0.6) is never used: wiggum.sh
# runs the hooks itself
HOOK_PASS=""
cd "$TMP_ROOT/jq/p1" || exit 1
for v in "something else 1.0" "wiggum 0.1.0" "wiggum 0.3.0" "wiggum 0.4.0" "wiggum 0.5.0"; do
  mkdir -p "$TMP_ROOT/fake"
  printf '#!/bin/bash\necho "%s"\n' "$v" >"$TMP_ROOT/fake/wiggum"
  chmod +x "$TMP_ROOT/fake/wiggum"
  expect "not used: $v" "$(WIGGUM_BIN="$TMP_ROOT/fake/wiggum" CLAUDE_PROJECT_DIR="$PWD" bash "$HOOK" status | grep -c '^Signals')" "1"
done
unset WIGGUM_BIN

echo "passed $PASS, failed $FAIL"
[[ $FAIL -eq 0 ]]
