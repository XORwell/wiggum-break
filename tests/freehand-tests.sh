#!/bin/bash
# Tests of the Freehand integration (integrations/freehand/). No model calls.
#
#   tests/freehand-tests.sh
#
# A. the shim against hook events written by hand: a real git working tree, a
#    real check command, every mode, and every passive case. Needs the wiggum
#    binary, jq and git; nothing else.
# B. a real, unmodified Freehand against the scripted stand-in service
#    (integrations/freehand/fake-model.py), with the hooks live. Skipped
#    unless `freehand` is on the PATH.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SHIM="$ROOT/integrations/freehand/wiggum-freehand.sh"
FAKE="$ROOT/integrations/freehand/fake-model.py"
WIG="${WIGGUM_BIN:-}"
for c in "$ROOT/cli/target-loop/release/wiggum" "$ROOT/cli/target/release/wiggum" "$(command -v wiggum 2>/dev/null)"; do
  [[ -z "$WIG" && -x "$c" ]] && WIG="$c"
done
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
PASS=0 FAIL=0
ok() { PASS=$((PASS + 1)); }
bad() { FAIL=$((FAIL + 1)); echo "FAIL: $*"; }
expect() { if [[ "$2" == "$3" ]]; then ok; else bad "$1: got [$2], want [$3]"; fi; }
has() { if [[ "$2" == *"$3"* ]]; then ok; else bad "$1: [$2] does not hold [$3]"; fi; }

[[ -x "$WIG" ]] || { echo "skipped: all (no wiggum binary; build cli/ or set WIGGUM_BIN)"; exit 0; }
command -v jq >/dev/null || { echo "skipped: all (no jq)"; exit 0; }

# A project whose check fails with a stable output until done.txt is there,
# and which never touches the working tree itself.
project() { # dir
  local p="$1"
  mkdir -p "$p/.claude"
  git init -q "$p"
  git -C "$p" config user.email wiggum@example.invalid
  git -C "$p" config user.name wiggum
  printf '{"check": "bash check.sh"}\n' >"$p/.claude/wiggum.json"
  if [[ "${2:-counting}" == counting ]]; then
    # a check whose output moves when the work moves, as the rules need
    cat >"$p/check.sh" <<'CHK'
#!/bin/bash
if [[ -f done.txt ]]; then echo "2 passed, 0 failed"; exit 0; fi
n=0
[[ -f work.txt ]] && n=$(wc -l <work.txt | tr -d ' ')
echo "$n passed, 1 failed"
exit 1
CHK
  else
    # a check that prints the same line however much the work moves
    cat >"$p/check.sh" <<'CHK'
#!/bin/bash
if [[ -f done.txt ]]; then echo "1 passed, 0 failed"; exit 0; fi
echo "0 passed, 1 failed"
exit 1
CHK
  fi
  printf '.claude/\n' >"$p/.gitignore"
  git -C "$p" add -A >/dev/null
  git -C "$p" commit -qm init
}

# One hook event through the shim. Prints "<exit status>|<stderr>".
ev() { # mode session cwd event [extra jq fields]
  local mode="$1" session="$2" cwd="$3" event="$4" extra="${5:-{\}}"
  local json err rc
  json=$(jq -nc --arg e "$event" --arg s "$session" --arg c "$cwd" --argjson x "$extra" \
    '{event: $e, session: $s, cwd: $c} + $x')
  err=$(printf '%s' "$json" |
    env WIGGUM_BIN="$WIG" WIGGUM_FREEHAND_MODE="$mode" \
      WIGGUM_FREEHAND_EVERY="${EVERY:-1}" bash "$SHIM" 2>&1 >/dev/null)
  rc=$?
  printf '%s|%s' "$rc" "$err"
}
start() { ev "$1" "$2" "$3" on_session_start >/dev/null; }
cmd() { ev "$1" "$2" "$3" post_bash '{"command": "echo spin", "exit_code": 0, "duration_s": 0.1}' >/dev/null; }
try() { ev "$1" "$2" "$3" pre_bash '{"command": "echo next"}'; }
verdict() { # cwd session field
  local f="$1/.claude/wiggum-freehand/$2/verdict.json"
  [[ -s "$f" ]] || { printf '%s' "-"; return 0; }
  jq -r ".$3 // \"-\"" "$f" 2>/dev/null
}
rc_of() { cat "$1/.claude/wiggum-freehand/$2/verdict.rc" 2>/dev/null; }

echo "--- A. the shim on hand-written hook events ---"

# A1 warn: no break while the loop is young, a break at the second idle turn,
# one refusal, then the loop is let run.
P="$TMP/a1"; project "$P"
start warn s1 "$P"
expect "A1 start recorded" "$([[ -f "$P/.claude/wiggum-freehand/s1/start.json" ]] && echo yes)" "yes"
cmd warn s1 "$P"
expect "A1 iteration 1: no break" "$(rc_of "$P" s1)" "0"
r=$(try warn s1 "$P")
expect "A1 nothing refused yet" "${r%%|*}" "0"
cmd warn s1 "$P"
expect "A1 iteration 2: break" "$(rc_of "$P" s1)" "3"
expect "A1 the frozen rule" "$(verdict "$P" s1 guard)" "wiggum:no_progress"
r=$(try warn s1 "$P")
expect "A1 the command is refused" "${r%%|*}" "1"
has "A1 the reason names the rule" "${r#*|}" "wiggum:no_progress"
has "A1 the reason names the supervisor" "${r#*|}" "progress supervisor"
has "A1 the reason is not an instruction" "${r#*|}" "the next command runs"
expect "A1 the reason fits Freehand's 1000 characters" \
  "$([[ ${#r} -le 1000 ]] && echo yes || echo "no (${#r})")" "yes"
r=$(try warn s1 "$P")
expect "A1 warn refuses once only" "${r%%|*}" "0"

# A2 enforce: every command after the break is refused.
P="$TMP/a2"; project "$P"
start enforce s1 "$P"
cmd enforce s1 "$P"; cmd enforce s1 "$P"
expect "A2 break" "$(rc_of "$P" s1)" "3"
r=$(try enforce s1 "$P"); expect "A2 refused" "${r%%|*}" "1"
has "A2 says further commands go too" "${r#*|}" "refused as well"
r=$(try enforce s1 "$P"); expect "A2 refused again" "${r%%|*}" "1"
r=$(try enforce s1 "$P"); expect "A2 and again" "${r%%|*}" "1"
expect "A2 the refusals are counted" "$(cat "$P/.claude/wiggum-freehand/s1/refusals")" "3"

# A3 shadow: the break is recorded, nothing is ever refused.
P="$TMP/a3"; project "$P"
start shadow s1 "$P"
cmd shadow s1 "$P"; cmd shadow s1 "$P"
expect "A3 break recorded" "$(rc_of "$P" s1)" "3"
r=$(try shadow s1 "$P"); expect "A3 nothing refused" "${r%%|*}" "0"

# A4 a loop that gets somewhere is not cut off.
P="$TMP/a4"; project "$P" counting
start warn s1 "$P"
for i in 1 2 3 4; do
  printf 'step %s\n' "$i" >>"$P/work.txt"       # the "agent" changes the tree
  cmd warn s1 "$P"
  expect "A4 iteration $i: no break" "$(rc_of "$P" s1)" "0"
done
r=$(try warn s1 "$P"); expect "A4 nothing refused" "${r%%|*}" "0"

# A4b The frozen rules are what they are: a loop whose tree moves every turn
# but whose check prints the same failing line is cut off by same_failure at
# the third repeat. This is the known limit (RESULTS.md, and `terse_check:
# skip` in ROADMAP.md), not a property of this integration. It is tested here
# so that the integration cannot be blamed for it later.
P="$TMP/a4b"; project "$P" stable
start warn s1 "$P"
for i in 1 2 3; do
  printf 'step %s\n' "$i" >>"$P/work.txt"
  cmd warn s1 "$P"
done
expect "A4b same_failure cuts it off at 3" "$(verdict "$P" s1 guard)" "wiggum:same_failure"

# A5 the check passes: no break either.
P="$TMP/a5"; project "$P"
start warn s1 "$P"
touch "$P/done.txt"
cmd warn s1 "$P"; cmd warn s1 "$P"
expect "A5 the check passes" "$(verdict "$P" s1 passed)" "true"
expect "A5 no break" "$(rc_of "$P" s1)" "0"

# A6 two sessions in one project keep their own loop log.
P="$TMP/a6"; project "$P"
start warn s1 "$P"; start warn s2 "$P"
cmd warn s1 "$P"; cmd warn s1 "$P"
cmd warn s2 "$P"
expect "A6 session 1 broke" "$(rc_of "$P" s1)" "3"
expect "A6 session 2 did not" "$(rc_of "$P" s2)" "0"
expect "A6 one log each" \
  "$(ls -d "$P/.claude/wiggum/freehand-s1" "$P/.claude/wiggum/freehand-s2" 2>/dev/null | wc -l)" "2"

# A7 the command the model ran is in the log, for a later rule to replay on.
P="$TMP/a7"; project "$P"
start warn s1 "$P"
printf '%s' '{"event":"post_bash","session":"s1","cwd":"'"$P"'","command":"pytest -k broken","exit_code":1,"duration_s":2}' |
  env WIGGUM_BIN="$WIG" WIGGUM_FREEHAND_MODE=warn bash "$SHIM" >/dev/null 2>&1
has "A7 the command is recorded" \
  "$(jq -r 'select(.type == "agent.complete") | .data.message_tail' "$P"/.claude/wiggum/freehand-s1/*.jsonl 2>/dev/null)" \
  "pytest -k broken"

# A8 every Nth command only.
P="$TMP/a8"; project "$P"
export EVERY=2
start warn s1 "$P"
cmd warn s1 "$P"
expect "A8 the first command is not recorded" "$(verdict "$P" s1 iteration)" "-"
cmd warn s1 "$P"
expect "A8 the second is" "$(verdict "$P" s1 iteration)" "1"
unset EVERY

# A9 the passive cases: a hook must never fail for its own reasons.
P="$TMP/a9-nogit"; mkdir -p "$P"
r=$(ev warn s1 "$P" on_session_start)
expect "A9 no git tree: exit 0" "${r%%|*}" "0"
has "A9 no git tree: noted" "$(cat "$P/.claude/wiggum-freehand/s1/passive" 2>/dev/null)" "not a git work tree"
P="$TMP/a9-nocheck"; mkdir -p "$P"; git init -q "$P"
r=$(ev warn s1 "$P" on_session_start)
expect "A9 no check: exit 0" "${r%%|*}" "0"
has "A9 no check: noted" "$(cat "$P/.claude/wiggum-freehand/s1/passive" 2>/dev/null)" "no check configured"
# A reported directory that does not exist falls back to the hook's own
# working directory, which is what Freehand's headless bug needs (see the
# README). Run it from a directory that is not a git tree, so the fallback
# finds nothing to supervise and nothing is written anywhere else.
P="$TMP/a9-gone"
mkdir -p "$TMP/a9-elsewhere"
r=$(cd "$TMP/a9-elsewhere" && ev warn s1 "$P" on_session_start)
expect "A9 no such directory: exit 0" "${r%%|*}" "0"
expect "A9 no such directory: nothing written there" \
  "$([[ -d "$P" ]] && echo created || echo no)" "no"
has "A9 the fallback is noted" \
  "$(cat "$TMP/a9-elsewhere/.claude/wiggum-freehand/s1/passive" 2>/dev/null)" "not a git work tree"
P="$TMP/a9-mode"; project "$P"
r=$(ev nonsense s1 "$P" on_session_start)
expect "A9 unknown mode: exit 0" "${r%%|*}" "0"
has "A9 unknown mode: noted" "$(cat "$P/.claude/wiggum-freehand/s1/passive" 2>/dev/null)" "unknown mode"
r=$(printf 'not json' | env WIGGUM_BIN="$WIG" bash "$SHIM" 2>/dev/null; echo "rc=$?")
has "A9 junk on stdin: exit 0" "$r" "rc=0"
P="$TMP/a9-nowiggum"; project "$P"
r=$(printf '%s' '{"event":"pre_bash","session":"s1","cwd":"'"$P"'","command":"x"}' |
  env WIGGUM_BIN=/nonexistent/wiggum bash "$SHIM" >/dev/null 2>&1; echo "rc=$?")
has "A9 no binary: exit 0" "$r" "rc=0"

# A10 post_turn keeps the harness's own numbers, and records no iteration.
P="$TMP/a10"; project "$P"
start warn s1 "$P"
ev warn s1 "$P" post_turn '{"status": "done", "elapsed_s": 12.5}' >/dev/null
expect "A10 the turn is kept" \
  "$(jq -r '.status' "$P/.claude/wiggum-freehand/s1/turns.jsonl" 2>/dev/null)" "done"
expect "A10 no iteration recorded" "$(verdict "$P" s1 iteration)" "-"

echo "--- B. a real Freehand against the scripted service ---"
if ! command -v freehand >/dev/null; then
  echo "skipped: B (freehand not on the PATH; integrations/freehand/README.md says how)"
else
  bash "$ROOT/integrations/freehand/run-offline.sh" --tmp "$TMP/b" --wiggum "$WIG" --shim "$SHIM" --fake "$FAKE"
  rc=$?
  expect "B the offline run reached a verdict" "$rc" "0"
fi

echo "passed $PASS, failed $FAIL"
[[ $FAIL -eq 0 ]]
