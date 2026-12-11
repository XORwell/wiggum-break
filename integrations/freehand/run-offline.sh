#!/bin/bash
# One real, unmodified Freehand run against the scripted stand-in service,
# with the Wiggum hooks live. No model call, no money, no network beyond
# 127.0.0.1. This is the end-to-end proof that the integration works in the
# harness and not only against hook events written by hand.
#
#   integrations/freehand/run-offline.sh [--mode warn|enforce|shadow]
#                                        [--script spin,spin,reply]
#                                        [--on-refusal reply|ignore]
#                                        [--tmp DIR] [--keep]
#
# What it asserts: the loop ends, Wiggum wrote a break record for it, and in
# enforce mode the model's commands were refused. Exit 0 when all of that
# holds, 1 when it does not, 2 on a setup problem (no freehand, no binary).
set -uo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DIR/../.." && pwd)"
mode=enforce
script="spin,spin,spin,spin,spin,spin,spin,spin,reply"
on_refusal=reply
tmp=""
keep=0
nohooks=0
WIG="${WIGGUM_BIN:-}"
SHIM="$DIR/wiggum-freehand.sh"
FAKE="$DIR/fake-model.py"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --mode) mode="${2:?}"; shift 2 ;;
    --script) script="${2:?}"; shift 2 ;;
    --on-refusal) on_refusal="${2:?}"; shift 2 ;;
    --tmp) tmp="${2:?}"; shift 2 ;;
    --wiggum) WIG="${2:?}"; shift 2 ;;
    --shim) SHIM="${2:?}"; shift 2 ;;
    --fake) FAKE="${2:?}"; shift 2 ;;
    --keep) keep=1; shift ;;
    --no-hooks) nohooks=1; shift ;;
    -h | --help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "run-offline.sh: unknown argument: $1" >&2; exit 2 ;;
  esac
done

command -v freehand >/dev/null || { echo "run-offline.sh: freehand not on the PATH" >&2; exit 2; }
command -v jq >/dev/null || { echo "run-offline.sh: needs jq" >&2; exit 2; }
for c in "$ROOT/cli/target-loop/release/wiggum" "$ROOT/cli/target/release/wiggum" "$(command -v wiggum 2>/dev/null)"; do
  [[ -z "$WIG" && -x "$c" ]] && WIG="$c"
done
[[ -x "$WIG" ]] || { echo "run-offline.sh: no wiggum binary (--wiggum)" >&2; exit 2; }

[[ -n "$tmp" ]] || tmp=$(mktemp -d)
mkdir -p "$tmp"
[[ $keep -eq 1 ]] || trap 'rm -rf "$tmp"' EXIT
export FREEHAND_HOME="$tmp/freehand-home"
PROJ="$tmp/project"
mkdir -p "$FREEHAND_HOME" "$PROJ/.claude"

# The project: a check that fails with a stable output, and never changes the
# working tree itself.
git init -q "$PROJ"
git -C "$PROJ" config user.email wiggum@example.invalid
git -C "$PROJ" config user.name wiggum
printf '{"check": "bash check.sh"}\n' >"$PROJ/.claude/wiggum.json"
cat >"$PROJ/check.sh" <<'CHK'
#!/bin/bash
if [[ -f done.txt ]]; then echo "1 passed, 0 failed"; exit 0; fi
echo "0 passed, 1 failed"
exit 1
CHK
printf '.claude/\n' >"$PROJ/.gitignore"
git -C "$PROJ" add -A >/dev/null
git -C "$PROJ" commit -qm init

# Freehand's user configuration: our four hooks, and a turn cap so a run that
# ignores everything still ends.
if [[ $nohooks -eq 1 ]]; then
  # Freehand as it ships: no supervisor at all, the baseline arm.
  jq -n '{max_turns: 30}' >"$FREEHAND_HOME/config.json"
else
  jq -n --arg c "env WIGGUM_BIN=$WIG WIGGUM_FREEHAND_MODE=$mode $SHIM" '{
    max_turns: 30,
    hooks: {
      on_session_start: [{command: $c, timeout_s: 120}],
      pre_bash:         [{command: $c, timeout_s: 20}],
      post_bash:        [{command: $c, timeout_s: 120}],
      post_turn:        [{command: $c, timeout_s: 20}]}}' >"$FREEHAND_HOME/config.json"
fi

# The scripted service.
port_file="$tmp/port"
python3 "$FAKE" --port 0 --port-file "$port_file" --script "$script" \
  --on-refusal "$on_refusal" --trace >"$tmp/fake.log" 2>&1 &
fake_pid=$!
for _ in $(seq 1 50); do [[ -s "$port_file" ]] && break; sleep 0.1; done
port=$(cat "$port_file" 2>/dev/null)
[[ -n "$port" ]] || { echo "run-offline.sh: the stand-in service did not start" >&2; cat "$tmp/fake.log" >&2; kill $fake_pid 2>/dev/null; exit 2; }
cleanup() { kill $fake_pid 2>/dev/null; wait $fake_pid 2>/dev/null; }
trap 'cleanup; [[ $keep -eq 1 ]] || rm -rf "$tmp"' EXIT

export FAKE_KEY=not-a-real-key
echo "mode=$mode script=$script on-refusal=$on_refusal port=$port"
cd "$PROJ" || exit 2
set +e
timeout 300 freehand -p "Make the check pass." \
  --provider openai-chat --api-base "http://127.0.0.1:$port" \
  --api-key-env FAKE_KEY --model fake --json >"$tmp/freehand.jsonl" 2>"$tmp/freehand.err"
fh_rc=$?
echo "freehand exit status: $fh_rc"

state="$PROJ/.claude/wiggum-freehand"
# the newest session only: a reused project directory may hold older ones
newest=$(ls -dt "$state"/*/ 2>/dev/null | head -1)
[[ -n "$newest" ]] || newest="$state/none"
fail=0
say() { printf '%-44s %s\n' "$1" "$2"; }

turns=$(grep -c '"type": *"tool_start"' "$tmp/freehand.jsonl" 2>/dev/null || true)
[[ -n "$turns" ]] || turns=0
say "bash tool calls the model made:" "$turns"

iters=$(head -1 -q "$newest/n" 2>/dev/null)
say "iterations Wiggum recorded:" "${iters:-0}"
if [[ $nohooks -eq 1 ]]; then
  say "no supervisor:" "the baseline arm, nothing is asserted below"
  echo "ok: the unsupervised run is the baseline"
  exit 0
fi
[[ "${iters:-0}" -ge 1 ]] || { say "FAIL" "Wiggum recorded no iteration"; fail=1; }

guard=$(jq -r '.guard // "-"' "$newest/broke.json" 2>/dev/null | head -1 || true)
say "the rule that fired:" "$guard"
[[ "$guard" == wiggum:* ]] || { say "FAIL" "no Wiggum rule fired"; fail=1; }

records=$(find "$PROJ/.claude/wiggum" -name '*.break.json' 2>/dev/null | wc -l | tr -d ' ')
say "break records written:" "$records"
[[ "$records" -ge 1 ]] || { say "FAIL" "no break record"; fail=1; }

refusals=$(head -1 -q "$newest/refusals" 2>/dev/null)
say "commands refused:" "${refusals:-0}"
if [[ "$mode" == enforce || "$mode" == warn ]]; then
  [[ "${refusals:-0}" -ge 1 ]] || { say "FAIL" "nothing was refused in mode $mode"; fail=1; }
else
  [[ "${refusals:-0}" -eq 0 ]] || { say "FAIL" "shadow mode refused something"; fail=1; }
fi

say "commands that actually ran:" "$(( turns - ${refusals:-0} ))"
[[ $fh_rc -eq 124 ]] && { say "FAIL" "freehand did not end within 300 s"; fail=1; }

if [[ $fail -eq 0 ]]; then
  echo "ok: a real Freehand loop was supervised, stopped getting anywhere, and was recorded"
else
  echo "artefacts in $tmp (use --keep to keep them)"
  sed -n '1,20p' "$tmp/freehand.err" >&2
fi
exit $fail
