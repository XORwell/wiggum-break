#!/bin/bash
# Wiggum Break: stops a Ralph loop (ralph-loop plugin) that no longer makes
# progress.
#
#   wiggum.sh prompt     UserPromptSubmit hook: a /ralph-loop prompt opens a
#                        loop log and records the baseline; /cancel-ralph
#                        closes it
#   wiggum.sh stop       Stop hook: records one iteration, evaluates the
#                        guards and, in mode enforce, ends the loop on a break
#   wiggum.sh status     summary of the latest loop log of this project
#   wiggum.sh doctor     checks the project before a loop runs (needs the
#                        wiggum binary): configuration and the check itself
#   wiggum.sh config [--check CMD] [--mode enforce|shadow|off] [--on-break CMD]
#                    [--on-break-action stop|handoff] [--stop-on-pass on|off]
#                    [--terse-check skip|count] [--protect PATHSPEC]...
#                        show or write .claude/wiggum.json
#
# Configuration, later sources win:
#   .claude/wiggum.json   {"check": "...", "mode": "enforce", "idle_turns": 2,
#                          "same_output_turns": 3, "check_timeout": 300,
#                          "on_break": "...", "on_break_timeout": 60,
#                          "on_break_action": "stop", "handoff_max": 1,
#                          "handoff_instruction": "...",
#                          "rules": {"cycle": {"turns": 2}},
#                          "stop_on_pass": true,
#                          "protect": ["tests/", "check.sh"],
#                          "terse_check": "skip"}
#   environment           WIGGUM_CHECK, WIGGUM_MODE, WIGGUM_IDLE_TURNS,
#                         WIGGUM_SAME_OUTPUT_TURNS, WIGGUM_CHECK_TIMEOUT,
#                         WIGGUM_ON_BREAK, WIGGUM_ON_BREAK_TIMEOUT,
#                         WIGGUM_ON_BREAK_ACTION, WIGGUM_HANDOFF_MAX,
#                         WIGGUM_HANDOFF_INSTRUCTION, WIGGUM_RULES,
#                         WIGGUM_STOP_ON_PASS (true or 1), WIGGUM_PROTECT (a
#                         JSON array like "protect"), WIGGUM_TERSE_CHECK,
#                         WIGGUM_BIN (the wiggum binary, see above),
#                         WIGGUM_EVENTS_DIR, WIGGUM_RUN_ID (fixed log name)
#
# The check is a shell command that exits 0 when the task is done. Without a
# check Wiggum records the loop but cannot judge progress and never breaks.
#
# Every break writes a break record next to the loop log (<run>.break.json,
# the diff in <run>.break.diff). The on_break command, if set, runs once per
# break in the project directory, in enforce and in shadow mode, with the
# record on stdin and WIGGUM_BREAK_RECORD, WIGGUM_BREAK_GUARD,
# WIGGUM_BREAK_MESSAGE, WIGGUM_BREAK_ITERATION, WIGGUM_BREAK_MODE and
# WIGGUM_BREAK_ACTION and WIGGUM_LOG in its environment. Its exit code and
# output go into the record and the log; it cannot stop or change the break.
#
# What a break does in mode enforce (on_break_action):
#   stop      end the Ralph loop and the session turn (continue: false)
#   handoff   end the Ralph loop, then give Claude one more turn with a
#             handover instruction (decision: block) that points to the break
#             record; at most handoff_max (1) handovers per session, after
#             that a break stops. Any other value means stop.
#
# stop_on_pass (off unless set): when the check passes after an iteration,
# the loop is done. In mode enforce Wiggum ends the Ralph loop and the turn,
# without waiting for the promise or the iteration limit; in mode shadow it
# records the pass (event wiggum.pass). This is not a break: no break record,
# no on_break.
#
# protect (none unless set): git pathspecs, relative to the project, of files
# the agent must not change, such as the tests and the check script. They are
# hashed before the first iteration and after each one (event protect.state).
# A change breaks the loop with the guard wiggum:protected_changed, also when
# the check passes. Needs a git work tree.
#
# terse_check (count unless set to skip): see last_check_is_terse below.
#
# Hooks must not break the session: every error path exits 0.

set -uo pipefail

# When the `wiggum` binary (cli/ in the repository) is installed, on the PATH
# or named in WIGGUM_BIN, it runs the hooks and the status instead of this
# script; it passes the same tests (tests/run-tests.sh). Only a program that
# says it is wiggum 0.6 or later is used, so neither another tool of that
# name nor an older wiggum is called: one before 0.2 has no hooks, and one
# before 0.6 does not know stop_on_pass, protect (0.4), terse_check (0.5) or
# resources (0.6) and would leave them out without a word. WIGGUM_BIN= (empty) keeps everything in bash.
WIGGUM_BIN="${WIGGUM_BIN-$(command -v wiggum 2>/dev/null)}"
if [[ -n "$WIGGUM_BIN" ]] &&
  [[ "$("$WIGGUM_BIN" --version 2>/dev/null)" =~ ^wiggum\ ([0-9]+)\.([0-9]+)\. ]] &&
  ((BASH_REMATCH[1] > 0 || BASH_REMATCH[2] >= 6)); then
  case "${1:-}" in
    prompt | stop) exec "$WIGGUM_BIN" hook "$1" ;;
    status) exec "$WIGGUM_BIN" status ;;
    doctor) shift; exec "$WIGGUM_BIN" doctor "$@" ;;
  esac
fi
if [[ "${1:-}" == doctor ]]; then
  echo "wiggum.sh doctor needs the wiggum binary, 0.6 or later, on the PATH or in WIGGUM_BIN (build it from cli/ in the repository: cargo install --path cli)" >&2
  exit 2
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVAL_JQ="$HERE/eval.jq"
PROJECT="${CLAUDE_PROJECT_DIR:-$PWD}"
RALPH_STATE="$PROJECT/.claude/ralph-loop.local.md"
CONFIG_FILE="$PROJECT/.claude/wiggum.json"

command -v jq >/dev/null 2>&1 || exit 0
cd "$PROJECT" 2>/dev/null || exit 0

# macOS has bash 3.2 and BSD tools: no sha256sum, no timeout, a `date`
# without %N and a `sed` without \b. Each helper below uses the GNU tool
# when it is there and gives the same result without it (perl and shasum are
# part of macOS). WIGGUM_NO_GNU=1 takes the replacements everywhere, so that
# the tests can compare both on one machine.
NO_GNU="${WIGGUM_NO_GNU:-}"
if [[ -n "$NO_GNU" ]] || ! command -v sha256sum >/dev/null 2>&1; then
  sha256sum() { shasum -a 256 "$@"; }
fi
if [[ -n "$NO_GNU" ]] || ! command -v timeout >/dev/null 2>&1; then
  # As GNU timeout: the command runs in its own process group, the group
  # gets TERM when the time is up, and the exit status is then 124.
  timeout() { # seconds command...
    perl -MTime::HiRes=alarm -e '
      my $t = shift;
      my $pid = fork();
      exit 125 unless defined $pid;
      if (!$pid) { setpgrp(0, 0); exec { $ARGV[0] } @ARGV; exit 127; }
      setpgrp($pid, $pid);
      $SIG{ALRM} = sub { kill "TERM", -$pid; waitpid($pid, 0); exit 124; };
      alarm $t;
      waitpid($pid, 0);
      my $s = $?;
      exit($s & 127 ? 128 + ($s & 127) : $s >> 8);' "$@"
  }
fi
if [[ -z "$NO_GNU" && "$(date +%3N 2>/dev/null)" =~ ^[0-9][0-9][0-9]$ ]]; then
  now() { date -u +%Y-%m-%dT%H:%M:%S.%3NZ; }
  now_ms() { date +%s%3N; }
else
  now() {
    perl -MTime::HiRes=time -MPOSIX=strftime -e 'my $t = time;
      printf "%s.%03dZ\n", strftime("%Y-%m-%dT%H:%M:%S", gmtime($t)), int(($t - int($t)) * 1000)'
  }
  now_ms() { perl -MTime::HiRes=time -e 'printf "%d\n", time * 1000'; }
fi

cfg() { # key default
  local v=""
  [[ -f "$CONFIG_FILE" ]] && v=$(jq -r --arg k "$1" '.[$k] // empty' "$CONFIG_FILE" 2>/dev/null)
  printf '%s' "${v:-$2}"
}
CHECK="${WIGGUM_CHECK-$(cfg check "")}"
MODE="${WIGGUM_MODE:-$(cfg mode enforce)}"
IDLE="${WIGGUM_IDLE_TURNS:-$(cfg idle_turns 2)}"
SAME="${WIGGUM_SAME_OUTPUT_TURNS:-$(cfg same_output_turns 3)}"
# Optional patterns (same_message, asks_human, no_count_gain, cycle; with
# the binary also output_cycle and first_repeat), each {"turns": N}. Anything malformed is ignored as a whole: a typo
# must not make eval.jq fail, which would switch the frozen rules off too.
RULES="${WIGGUM_RULES:-$(cfg rules "")}"
jq -e 'type == "object" and all(.[]; type == "object" and (.turns | type) == "number")' \
  <<<"${RULES:-null}" >/dev/null 2>&1 || RULES=null
# output_cycle and first_repeat exist in the binary only (eval.jq is frozen
# for the study). Here they are dropped with a line on stderr, so that the
# log does not name a rule that was not evaluated.
if [[ "$RULES" != null ]] && jq -e 'has("output_cycle")' <<<"$RULES" >/dev/null 2>&1; then
  echo "wiggum: the rule output_cycle needs the wiggum binary (0.6 or later); the bash hooks ignore it" >&2
  RULES=$(jq -c 'del(.output_cycle) | if length == 0 then null else . end' <<<"$RULES")
fi
if [[ "$RULES" != null ]] && jq -e 'has("first_repeat")' <<<"$RULES" >/dev/null 2>&1; then
  echo "wiggum: the rule first_repeat needs a wiggum binary that has it (built from cli/ after 0.6.0); the bash hooks ignore it" >&2
  RULES=$(jq -c 'del(.first_repeat) | if length == 0 then null else . end' <<<"$RULES")
fi
# resources (limits on the processes and the disk use a loop leaves behind)
# exists in the binary only. Here it is named on stderr and not applied.
if [[ -n "${WIGGUM_RESOURCES:-}" ]] || { [[ -f "$CONFIG_FILE" ]] && jq -e '.resources != null' "$CONFIG_FILE" >/dev/null 2>&1; }; then
  echo "wiggum: resources needs the wiggum binary (0.6 or later); the bash hooks ignore it" >&2
fi
TERSE_CHECK="${WIGGUM_TERSE_CHECK:-$(cfg terse_check count)}"
STOP_ON_PASS="${WIGGUM_STOP_ON_PASS:-$(cfg stop_on_pass false)}"
if [[ "$STOP_ON_PASS" == true || "$STOP_ON_PASS" == 1 ]]; then STOP_ON_PASS=true; else STOP_ON_PASS=false; fi
# A non-empty array of non-empty strings without line breaks; anything else
# means no protection.
PROTECT="${WIGGUM_PROTECT:-}"
[[ -z "$PROTECT" && -f "$CONFIG_FILE" ]] && PROTECT=$(jq -c '.protect // empty' "$CONFIG_FILE" 2>/dev/null)
PROTECT=$(jq -c 'if type == "array" and length > 0
    and all(.[]; type == "string" and length > 0 and (contains("\n") | not))
  then . else null end' <<<"${PROTECT:-null}" 2>/dev/null) || PROTECT=null
PROTECT_SPECS=()
# Not mapfile: bash 3.2 (macOS) does not have it.
[[ "${PROTECT:-null}" != null ]] &&
  while IFS= read -r spec; do PROTECT_SPECS+=("$spec"); done < <(jq -r '.[]' <<<"$PROTECT")
CHECK_TIMEOUT="${WIGGUM_CHECK_TIMEOUT:-$(cfg check_timeout 300)}"
ON_BREAK="${WIGGUM_ON_BREAK-$(cfg on_break "")}"
ON_BREAK_TIMEOUT="${WIGGUM_ON_BREAK_TIMEOUT:-$(cfg on_break_timeout 60)}"
ON_BREAK_ACTION="${WIGGUM_ON_BREAK_ACTION:-$(cfg on_break_action stop)}"
HANDOFF_MAX="${WIGGUM_HANDOFF_MAX:-$(cfg handoff_max 1)}"
[[ "$HANDOFF_MAX" =~ ^[0-9]+$ ]] || HANDOFF_MAX=1
HANDOFF_INSTRUCTION="${WIGGUM_HANDOFF_INSTRUCTION-$(cfg handoff_instruction "")}"
DEFAULT_HANDOFF_INSTRUCTION="Write a short handover for a person: what the task is, what you tried, why the check still fails (see the last check output in the record), and which decision or information is missing. Then stop."
EVENTS_DIR="${WIGGUM_EVENTS_DIR:-$PROJECT/.claude/wiggum}"
CURRENT="$EVENTS_DIR/current"
HANDOFFS="$EVENTS_DIR/handoffs.json"
EVALUATOR="eval.jq"

# terse_check skip: wiggum:same_failure does not count a failing check whose
# output is one line without a digit ("FAILED"): such a check prints the same
# while the task advances. eval.jq is not changed for it; when same_failure
# fired on a terse output, the log is evaluated once more without that rule.
last_check_is_terse() { # log
  jq -s -e '(map(select(.type == "check.result")) | last | .data.output_tail) as $o
    | ($o | type) == "string"
      and ($o | gsub("^[ \\t\\n\\r\\f]+|[ \\t\\n\\r\\f]+$"; "")
           | length > 0 and (contains("\n") | not) and (test("[0-9]") | not))' "$1" >/dev/null 2>&1
}

evaluate() { # log -> verdict on stdout; fails when the log cannot be evaluated
  local v
  v=$(jq -s -c --argjson idle "$IDLE" --argjson same "$SAME" --argjson rules "$RULES" -f "$EVAL_JQ" "$1" 2>/dev/null) || return 1
  if [[ "$TERSE_CHECK" == skip ]] &&
    jq -e 'any(.fired[]?; .guard == "wiggum:same_failure")' <<<"$v" >/dev/null 2>&1 &&
    last_check_is_terse "$1"; then
    v=$(jq -s -c --argjson idle "$IDLE" --argjson same 1000000000 --argjson rules "$RULES" -f "$EVAL_JQ" "$1" 2>/dev/null) || return 1
  fi
  printf '%s\n' "$v"
}

# The last N characters of a text. Not `${s: -N}`: bash gives an empty string
# when the text is shorter than N (until 2026-11-30 every message under 600
# and every check output under 2000 characters was logged as "").
tail_chars() { # text n
  local s=$1 n=$2
  ((${#s} > n)) && s=${s: -n}
  printf '%s' "$s"
}

# Append one event in the JSONL format of ArcheFlow's event store, so that
# `archeflow guards check` can read the log as it is.
add_event() { # log type phase data-json
  local log=$1 seq parent n
  # grep -c prints 0 and exits 1 on an empty file.
  n=$(grep -c . "$log" 2>/dev/null)
  seq=$((${n:-0} + 1))
  if [[ $seq -eq 1 ]]; then parent='[]'; else parent='[1]'; fi
  jq -cn --arg ts "$(now)" --arg run "$(basename "$log" .jsonl)" --argjson seq "$seq" \
    --argjson parent "$parent" --arg type "$2" --arg phase "$3" --argjson data "$4" \
    '{ts:$ts, run_id:$run, seq:$seq, parent:$parent, type:$type, phase:$phase,
      agent:null, data:$data}' >>"$log"
}

# Hash of the git working tree: HEAD, the diff against HEAD and every
# untracked file that is not ignored; `.claude/` is left out, the loop
# plugins write there in every iteration.
workspace_hash() {
  git rev-parse --is-inside-work-tree >/dev/null 2>&1 || return 1
  {
    git rev-parse --verify -q HEAD
    printf '\0diff\0'
    git diff --binary --no-ext-diff HEAD -- . ':(exclude).claude' 2>/dev/null
    git ls-files --others --exclude-standard -z -- . ':(exclude).claude' |
      LC_ALL=C sort -z |
      while IFS= read -r -d '' f; do
        printf '\0file\0%s\0' "$f"
        cat -- "$f" 2>/dev/null || printf '\0unreadable\0'
      done
  } | sha256sum | cut -c1-16
}

record_workspace() { # log iteration
  local h
  h=$(workspace_hash) || return 0
  add_event "$1" workspace.state check "$(jq -cn --argjson i "$2" --arg h "$h" '{iteration:$i, hash:$h}')"
}

# The protected files with the hash of their content, as one JSON object:
# every tracked or untracked (not ignored) file the pathspecs name; a tracked
# file that is gone has the hash "absent". Fails when the project is no git
# work tree or git cannot read the pathspecs.
protect_files() {
  local f h
  ((${#PROTECT_SPECS[@]})) || return 1
  git rev-parse --is-inside-work-tree >/dev/null 2>&1 || return 1
  git ls-files -z --cached --others --exclude-standard -- "${PROTECT_SPECS[@]}" 2>/dev/null |
    LC_ALL=C sort -zu |
    while IFS= read -r -d '' f; do
      h=""
      [[ -f "$f" ]] && h=$(sha256sum <"$f" 2>/dev/null | cut -c1-16)
      printf '%s\0%s\0' "$f" "${h:-absent}"
    done |
    jq -Rsc 'split("\u0000") | .[:-1]
      | [range(0; length; 2) as $i | {key: .[$i], value: .[$i + 1]}] | from_entries'
}

# The state of the protected files: their hashes at the baseline, the paths
# that differ from it after an iteration. Nothing is recorded when protect is
# not set or the log has no baseline (the option was set while the loop ran).
record_protect() { # log iteration
  local now base
  now=$(protect_files) || return 0
  if [[ "$2" -eq 0 ]]; then
    add_event "$1" protect.state check "$(jq -cn --argjson f "$now" '{iteration:0, files:$f}')"
    return 0
  fi
  base=$(jq -s -c 'map(select(.type == "protect.state") | .data.files | select(type == "object")) | first // empty' "$1")
  [[ -n "$base" ]] || return 0
  add_event "$1" protect.state check "$(jq -cn --argjson i "$2" --argjson b "$base" --argjson n "$now" \
    '{iteration:$i, changed:[($b + $n | keys[]) | select($b[.] != $n[.])]}')"
}

# A verdict of the rules with the break of a changed protected file in
# front: it is the reason named, whatever else fired and whether or not the
# check passes.
with_protect() { # log verdict
  jq -c --slurpfile ev "$1" '
    ($ev | map(select(.type == "protect.state")) | last | .data.changed // []) as $ch
    | if ($ch | type) == "array" and ($ch | length) > 0 then
        {guard: "wiggum:protected_changed",
         message: ("Protected files were changed: " + ($ch[:5] | join(", "))
           + (if ($ch | length) > 5 then " and \(($ch | length) - 5) more" else "" end))} as $f
        | .break = true | .guard = $f.guard | .message = $f.message | .fired = [$f] + .fired
      else . end' <<<"$2"
}

# End the Ralph loop: remove its state file, now and once more shortly after.
# Both Stop hooks run at the same time; ralph-loop may write its state file
# back after the first removal (it rewrites the file to count the iteration).
# The second removal applies only while it is still this loop's file: a new
# /ralph-loop started within these 2 seconds keeps its state.
end_ralph_loop() {
  local started
  started=$(grep -m1 '^started_at:' "$RALPH_STATE" 2>/dev/null)
  rm -f "$RALPH_STATE"
  (
    sleep 2
    if [[ -z "$started" ]] || grep -qxF -- "$started" "$RALPH_STATE" 2>/dev/null; then
      rm -f "$RALPH_STATE"
    fi
  ) >/dev/null 2>&1 &
}

# Durations change between runs of the same failing check ("Ran 4 tests in
# 0.001s"); they are replaced before hashing. The raw hash is kept for
# analysis.
# Without a sed that knows \b: perl on bytes, where a byte of a multi-byte
# character counts as part of a word, as a letter does for GNU sed.
if [[ -z "$NO_GNU" && "$(printf '1s' | sed -E 's/[0-9]+s\b/T/' 2>/dev/null)" == T ]]; then
  normalize() { sed -E 's/[0-9]+(\.[0-9]+)? ?(ms|s|sec|secs|seconds)\b/<T>/g'; }
else
  normalize() { perl -pe 's/[0-9]+(\.[0-9]+)? ?(ms|s|sec|secs|seconds)(?![A-Za-z0-9_\x80-\xff])/<T>/g'; }
fi

record_check() { # log iteration type
  [[ -n "$CHECK" ]] || return 0
  local out code start end raw norm
  start=$(now_ms)
  out=$(timeout "$CHECK_TIMEOUT" bash -c "$CHECK" 2>&1 </dev/null)
  code=$?
  end=$(now_ms)
  if [[ -z "${out//[[:space:]]/}" ]]; then
    raw=null norm=null
  else
    raw="\"$(printf '%s\0%s' "$code" "$out" | sha256sum | cut -c1-16)\""
    norm="\"$(printf '%s\0%s' "$code" "$out" | normalize | sha256sum | cut -c1-16)\""
  fi
  add_event "$1" "$3" check "$(jq -cn \
    --argjson i "$2" --argjson code "$code" --argjson ms "$((end - start))" \
    --argjson raw "$raw" --argjson norm "$norm" --arg tail "$(tail_chars "$out" 2000)" \
    '{iteration:$i, passed:($code==0), code:$code, duration_ms:$ms,
      output_hash:$norm, output_hash_norm:$norm, output_hash_raw:$raw,
      output_tail:$tail}')"
}

# Open a new loop log and record the state before the first iteration.
open_log() { # session promise
  local run="${WIGGUM_RUN_ID:-loop-$(date -u +%Y%m%dT%H%M%SZ)-${1:0:8}}" log
  mkdir -p "$EVENTS_DIR"
  log="$EVENTS_DIR/$run.jsonl"
  : >"$log"
  add_event "$log" run.start plan "$(jq -cn --arg s "$1" --arg p "$2" --arg c "$CHECK" \
    --arg m "$MODE" --argjson idle "$IDLE" --argjson same "$SAME" --argjson rules "$RULES" --arg ev "$EVALUATOR" \
    --argjson protect "${PROTECT:-null}" --argjson sop "$STOP_ON_PASS" --arg terse "$TERSE_CHECK" \
    '{command:"ralph-loop", session_id:$s, promise:$p, check:$c, mode:$m,
      idle_turns:$idle, same_output_turns:$same, rules:$rules, evaluator:$ev}
     + (if $protect then {protect:$protect} else {} end)
     + (if $sop then {stop_on_pass:true} else {} end)
     + (if $terse == "skip" then {terse_check:"skip"} else {} end)')"
  record_check "$log" 0 check.initial
  record_workspace "$log" 0
  record_protect "$log" 0
  jq -cn --arg log "$log" --arg s "$1" --arg p "$2" \
    '{log:$log, session_id:$s, promise:$p, iteration:0, open:true}' >"$CURRENT"
}

close_log() { # reason
  [[ -f "$CURRENT" ]] || return 0
  local log
  log=$(jq -r .log "$CURRENT")
  [[ -f "$log" ]] && add_event "$log" loop.end act "$(jq -cn --arg r "$1" '{reason:$r}')"
  jq '.open = false' "$CURRENT" >"$CURRENT.tmp" && mv "$CURRENT.tmp" "$CURRENT"
}

# The break record: what a person or another agent needs to take over from
# a stuck loop, without reading the event log.
write_break_record() { # log iteration verdict action -> prints the record path
  local log=$1 rec="${1%.jsonl}.break.json" diff="${1%.jsonl}.break.diff" changed='[]' wh=null
  if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    git diff --binary --no-ext-diff HEAD -- . ':(exclude).claude' >"$diff" 2>/dev/null
    changed=$(git status --porcelain=v1 -z --no-renames -- . ':(exclude).claude' 2>/dev/null |
      jq -Rs 'split("\u0000") | map(select(length > 3) | {status: .[0:2], path: .[3:]})')
    wh=$(jq -s -c 'map(select(.type == "workspace.state")) | last | .data.hash // null' "$log")
  else
    : >"$diff"
  fi
  jq -s --argjson i "$2" --argjson verdict "$3" --arg at "$(now)" --arg project "$PROJECT" \
    --arg log "$log" --arg diff "$diff" --arg mode "$MODE" --arg check "$CHECK" \
    --argjson changed "$changed" --argjson wh "$wh" --arg action "$4" '
    (map(select(.type == "check.result")) | last | .data // {}) as $c
    | (map(select(.type == "agent.complete")) | last | .data // {}) as $a
    | {version: 1, run_id: (.[0].run_id // null), at: $at, project: $project,
       iteration: $i, mode: $mode, action: $action,
       guard: $verdict.guard, message: $verdict.message,
       fired: $verdict.fired, signals: $verdict.signals,
       check: {command: $check, passed: $c.passed, code: $c.code,
               output_tail: ($c.output_tail // "")},
       agent: {message_tail: ($a.message_tail // "")},
       workspace: {hash: $wh, changed_files: $changed, diff_file: $diff},
       log: $log}' "$log" >"$rec.tmp" && mv "$rec.tmp" "$rec" && printf '%s' "$rec"
}

# Run on_break once for a break; its result goes into the record and the log.
# Its output never reaches the hook's stdout, which Claude Code parses.
run_on_break() { # log iteration record
  [[ -n "$ON_BREAK" ]] || return 0
  local out code start end timed_out=false
  start=$(now_ms)
  out=$(WIGGUM_BREAK_RECORD="$3" WIGGUM_LOG="$1" WIGGUM_BREAK_ITERATION="$2" WIGGUM_BREAK_MODE="$MODE" \
    WIGGUM_BREAK_ACTION="$(jq -r .action "$3")" \
    WIGGUM_BREAK_GUARD="$(jq -r .guard "$3")" WIGGUM_BREAK_MESSAGE="$(jq -r .message "$3")" \
    timeout "$ON_BREAK_TIMEOUT" bash -c "$ON_BREAK" <"$3" 2>&1)
  code=$?
  end=$(now_ms)
  [[ $code -eq 124 ]] && timed_out=true
  local result
  result=$(jq -cn --arg cmd "$ON_BREAK" --argjson code "$code" --argjson ms "$((end - start))" \
    --argjson to "$timed_out" --arg tail "$(tail_chars "$out" 2000)" \
    '{command:$cmd, exit:$code, duration_ms:$ms, timed_out:$to, output_tail:$tail}')
  jq --argjson r "$result" '.on_break = $r' "$3" >"$3.tmp" && mv "$3.tmp" "$3"
  add_event "$1" wiggum.callback act "$(jq -c --argjson i "$2" '{iteration:$i} + del(.output_tail)' <<<"$result")"
}

# Handovers already given in a session.
handoffs_of() { # session
  [[ -f "$HANDOFFS" ]] || { echo 0; return; }
  jq -r --arg s "$1" '.[$s] // 0' "$HANDOFFS" 2>/dev/null || echo 0
}

count_handoff() { # session
  [[ -f "$HANDOFFS" ]] || echo '{}' >"$HANDOFFS"
  jq --arg s "$1" '.[$s] = ((.[$s] // 0) + 1)' "$HANDOFFS" >"$HANDOFFS.tmp" && mv "$HANDOFFS.tmp" "$HANDOFFS"
}

# The completion promise as `/ralph-loop ... --completion-promise X` gives it.
promise_of() {
  perl -ne "if (/--completion-promise\\s+(?:'([^']*)'|\"([^\"]*)\"|(\\S+))/) { print \$1 // \$2 // \$3; exit }" <<<"$1"
}

cmd_prompt() {
  [[ "$MODE" == off ]] && exit 0
  local input prompt session
  input=$(cat)
  prompt=$(jq -r '.prompt // ""' <<<"$input")
  session=$(jq -r '.session_id // ""' <<<"$input")
  case "$prompt" in
    /ralph-loop:ralph-loop* | /ralph-loop\ * | /ralph-loop)
      close_log superseded
      open_log "$session" "$(promise_of "$prompt")"
      ;;
    /ralph-loop:cancel-ralph* | /cancel-ralph*)
      close_log cancelled
      ;;
  esac
  exit 0
}

cmd_stop() {
  [[ "$MODE" == off ]] && exit 0
  local input session msg log iter promise promised strict verdict rc reason action used
  input=$(cat)
  [[ -f "$CURRENT" ]] || exit 0
  [[ "$(jq -r .open "$CURRENT")" == true ]] || exit 0
  session=$(jq -r '.session_id // ""' <<<"$input")
  # Another session in the same project: not our loop.
  [[ "$(jq -r .session_id "$CURRENT")" == "$session" ]] || exit 0
  log=$(jq -r .log "$CURRENT")
  promise=$(jq -r .promise "$CURRENT")
  iter=$(($(jq -r .iteration "$CURRENT") + 1))
  jq --argjson i "$iter" '.iteration = $i' "$CURRENT" >"$CURRENT.tmp" && mv "$CURRENT.tmp" "$CURRENT"

  msg=$(jq -r '.last_assistant_message // ""' <<<"$input")
  promised=false strict=false
  if [[ -n "$promise" ]]; then
    # As ralph-loop 1.0.1 matches: the tag anywhere in the message.
    grep -qF "<promise>$promise</promise>" <<<"$msg" && promised=true
    # A genuine promise: a line with nothing but the tag.
    perl -ne 'BEGIN { $p = shift } if (/^\s*<promise>\s*\Q$p\E\s*<\/promise>\s*$/) { $f = 1; last } END { exit($f ? 0 : 1) }' \
      "$promise" <<<"$msg" && strict=true
  fi

  add_event "$log" loop.iteration act "$(jq -cn --argjson i "$iter" '{iteration:$i}')"
  add_event "$log" agent.complete do "$(jq -cn \
    --argjson i "$iter" --argjson p "$promised" --argjson s "$strict" \
    --arg h "$(printf '%s' "$msg" | sha256sum | cut -c1-16)" --arg tail "$(tail_chars "$msg" 600)" \
    --arg at "$(now)" --argjson hook "$(jq -c '{session_id, stop_hook_active, transcript_path}' <<<"$input")" \
    '{iteration:$i, promised:$p, promised_strict:$s, message_hash:$h,
      message_tail:$tail, stopped_at:$at} + $hook')"
  record_workspace "$log" "$iter"
  record_protect "$log" "$iter"
  record_check "$log" "$iter" check.result

  verdict=$(evaluate "$log") || exit 0
  if [[ "${PROTECT:-null}" != null ]]; then
    verdict=$(with_protect "$log" "$verdict") || exit 0
  fi
  while IFS= read -r w; do
    [[ -n "$w" ]] && add_event "$log" guard.warning act "$(jq -c --argjson i "$iter" '. + {iteration:$i}' <<<"$w")"
  done < <(jq -c '.warnings[]' <<<"$verdict")

  # Has the loop ended by itself? ralph-loop removes its state file on a
  # promise it accepts and at max iterations. Both hooks run at the same time,
  # so after a promise give it a moment.
  if [[ "$promised" == true && -f "$RALPH_STATE" ]]; then
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      [[ -f "$RALPH_STATE" ]] || break
      sleep 0.2
    done
  fi
  if [[ ! -f "$RALPH_STATE" ]]; then
    reason=$(jq -r '.warnings[0].message // empty' <<<"$verdict")
    # The loop is over, there is nothing left to break: a changed protected
    # file is recorded and named as a warning.
    if [[ "$(jq -r .guard <<<"$verdict")" == wiggum:protected_changed ]]; then
      add_event "$log" guard.warning act "$(jq -c --argjson i "$iter" '{guard, message, iteration:$i}' <<<"$verdict")"
      reason=$(jq -r .message <<<"$verdict")
    fi
    close_log ralph_ended
    [[ -n "$reason" && "$MODE" == enforce ]] &&
      jq -cn --arg r "Wiggum: $reason" '{systemMessage:$r}'
    exit 0
  fi

  if [[ "$(jq -r .break <<<"$verdict")" != true ]]; then
    # stop_on_pass: the check passes, so the loop is done.
    [[ "$STOP_ON_PASS" == true ]] || exit 0
    [[ "$(jq -s -r 'map(select(.type == "check.result")) | last | .data.passed // false' "$log")" == true ]] || exit 0
    jq -e -s 'any(.[]; .type == "wiggum.pass")' "$log" >/dev/null 2>&1 ||
      add_event "$log" wiggum.pass act "$(jq -cn --argjson i "$iter" --arg m "$MODE" '{iteration:$i, mode:$m}')"
    [[ "$MODE" == enforce ]] || exit 0
    end_ralph_loop
    close_log check_passed
    reason="Wiggum: the check passes after iteration $iter, the loop is done"
    jq -cn --arg r "$reason" '{continue:false, stopReason:$r, systemMessage:$r}'
    exit 0
  fi
  add_event "$log" wiggum.break act "$(jq -c --argjson i "$iter" --arg m "$MODE" \
    '{iteration:$i, mode:$m, guard, message, fired, signals}' <<<"$verdict")"
  # What this break does: record (shadow), stop, or hand over.
  used=$(handoffs_of "$session")
  action=record
  if [[ "$MODE" == enforce ]]; then
    action=stop
    [[ "$ON_BREAK_ACTION" == handoff && "$used" -lt "$HANDOFF_MAX" ]] && action=handoff
  fi
  local record
  record=$(write_break_record "$log" "$iter" "$verdict" "$action") && run_on_break "$log" "$iter" "$record"
  [[ "$MODE" == enforce ]] || exit 0

  reason="Wiggum Break after iteration $iter: $(jq -r .message <<<"$verdict")"
  end_ralph_loop
  close_log wiggum_break

  if [[ "$action" == handoff ]]; then
    count_handoff "$session"
    local n=$((used + 1)) instruction text
    instruction="${HANDOFF_INSTRUCTION:-$DEFAULT_HANDOFF_INSTRUCTION}"
    text="$reason

Wiggum has ended the Ralph loop. Do not continue the loop task and do not start a new loop; if the loop prompt appears again below, ignore it.
The break record is $record: the rule that fired, the last check and its output, your last message, the changed files and the diff ($(jq -r .workspace.diff_file "$record" 2>/dev/null)).

$instruction"
    [[ -f "$record" ]] && jq --argjson n "$n" --argjson max "$HANDOFF_MAX" --arg ins "$instruction" \
      '.handoff = {number:$n, max:$max, instruction:$ins}' "$record" >"$record.tmp" && mv "$record.tmp" "$record"
    add_event "$log" wiggum.handoff act "$(jq -cn --argjson i "$iter" --argjson n "$n" --argjson max "$HANDOFF_MAX" \
      --arg s "$session" '{iteration:$i, number:$n, max:$max, session_id:$s}')"
    jq -cn --arg t "$text" --arg m "Wiggum: handover after iteration $iter ($n of $HANDOFF_MAX in this session)" \
      '{decision:"block", reason:$t, systemMessage:$m}'
    exit 0
  fi
  [[ "$ON_BREAK_ACTION" == handoff ]] &&
    reason="$reason (no handover: the limit of $HANDOFF_MAX per session is reached)"
  jq -cn --arg r "$reason" '{continue:false, stopReason:$r, systemMessage:$r}'
  exit 0
}

cmd_status() {
  local log
  if [[ ! -f "$CURRENT" ]]; then
    echo "Wiggum: no loop recorded in this project yet."
    exit 0
  fi
  log=$(jq -r .log "$CURRENT")
  echo "Wiggum mode: $MODE; check: ${CHECK:-<none, progress cannot be judged>}"
  echo "Log: $log ($(jq -r 'if .open then "open" else "closed" end' "$CURRENT"))"
  [[ -f "$log" ]] || exit 0
  jq -s -r '
    (map(select(.type == "check.result")) | map(if .data.passed then "pass" else "fail" end) | join(" ")) as $checks
    | (map(select(.type == "wiggum.break")) | last) as $b
    | "Iterations: \(map(select(.type == "loop.iteration")) | length)",
      "Checks: \(if $checks == "" then "-" else $checks end)",
      (map(select(.type == "guard.warning"))[] | "Warning (iteration \(.data.iteration)): \(.data.message)"),
      (if $b then "Wiggum Break at iteration \($b.data.iteration) (\($b.data.mode)): \($b.data.message)" else empty end),
      (map(select(.type == "wiggum.callback")) | last
       | if . then "On break: exit \(.data.exit)\(if .data.timed_out then " (timed out)" else "" end) after \(.data.duration_ms) ms: \(.data.command)" else empty end),
      (map(select(.type == "wiggum.handoff")) | last
       | if . then "Handover after iteration \(.data.iteration): \(.data.number) of \(.data.max) in this session" else empty end),
      (map(select(.type == "wiggum.pass")) | last
       | if . then "Check passed at iteration \(.data.iteration) (\(.data.mode))" else empty end)
  ' "$log"
  evaluate "$log" |
    jq -r '"Signals: " + (.signals | to_entries | map("\(.key)=\(.value)") | join(", "))'
}

cmd_config() {
  local check="" mode="" set_check=false on_break="" set_on_break=false action="" sop="" set_protect=false terse=""
  local protect=()
  while [[ $# -gt 0 ]]; do
    case $1 in
      --check) check="${2:-}"; set_check=true; shift 2 ;;
      --mode)
        mode="${2:-}"
        [[ "$mode" =~ ^(enforce|shadow|off)$ ]] || { echo "mode must be enforce, shadow or off"; exit 1; }
        shift 2 ;;
      --on-break) on_break="${2:-}"; set_on_break=true; shift 2 ;;
      --on-break-action)
        action="${2:-}"
        [[ "$action" =~ ^(stop|handoff)$ ]] || { echo "on-break-action must be stop or handoff"; exit 1; }
        shift 2 ;;
      --stop-on-pass)
        sop="${2:-}"
        [[ "$sop" =~ ^(on|off)$ ]] || { echo "stop-on-pass must be on or off"; exit 1; }
        shift 2 ;;
      --terse-check)
        terse="${2:-}"
        [[ "$terse" =~ ^(skip|count)$ ]] || { echo "terse-check must be skip or count"; exit 1; }
        shift 2 ;;
      --protect) # repeatable; an empty value removes the setting
        set_protect=true
        [[ -n "${2:-}" ]] && protect+=("$2")
        shift 2 ;;
      *) echo "unknown option: $1"; exit 1 ;;
    esac
  done
  # ${protect[@]+...} below: bash 3.2 (macOS) takes an empty array as unset
  # under `set -u`.
  if [[ "$set_check" == true || -n "$mode" || "$set_on_break" == true || -n "$action" || -n "$sop" || "$set_protect" == true || -n "$terse" ]]; then
    mkdir -p "$(dirname "$CONFIG_FILE")"
    [[ -f "$CONFIG_FILE" ]] || echo '{}' >"$CONFIG_FILE"
    jq --arg c "$check" --argjson sc "$set_check" --arg m "$mode" \
      --arg ob "$on_break" --argjson sob "$set_on_break" --arg act "$action" --arg sop "$sop" --arg terse "$terse" \
      --argjson sp "$set_protect" --argjson protect "$(printf '%s\n' ${protect[@]+"${protect[@]}"} | jq -Rn '[inputs | select(length > 0)]')" \
      '(if $sc then .check = $c else . end) | (if $m != "" then .mode = $m else . end)
       | (if $sob then (if $ob == "" then del(.on_break) else .on_break = $ob end) else . end)
       | (if $act != "" then .on_break_action = $act else . end)
       | (if $sop == "on" then .stop_on_pass = true elif $sop == "off" then del(.stop_on_pass) else . end)
       | (if $terse == "skip" then .terse_check = "skip" elif $terse == "count" then del(.terse_check) else . end)
       | (if $sp then (if ($protect | length) > 0 then .protect = $protect else del(.protect) end) else . end)' \
      "$CONFIG_FILE" >"$CONFIG_FILE.tmp" && mv "$CONFIG_FILE.tmp" "$CONFIG_FILE"
  fi
  if [[ -f "$CONFIG_FILE" ]]; then cat "$CONFIG_FILE"; else echo '{} (no .claude/wiggum.json yet)'; fi
}

case "${1:-}" in
  prompt) cmd_prompt ;;
  stop) cmd_stop ;;
  status) cmd_status ;;
  config) shift; cmd_config "$@" ;;
  *) echo "usage: wiggum.sh prompt|stop|status|config [--check CMD] [--mode M] [--on-break CMD] [--on-break-action A] [--stop-on-pass on|off] [--terse-check skip|count] [--protect PATHSPEC]..." >&2; exit 2 ;;
esac
