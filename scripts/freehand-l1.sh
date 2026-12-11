#!/bin/bash
# L1: what the Freehand integration does to a loop that cannot finish, in a
# real unmodified Freehand driven by the scripted stand-in service. No model
# call, no money. Writes data/freehand-l1.md.
#
#   scripts/freehand-l1.sh [--out FILE]
#
# The task cannot be finished (the check fails until done.txt exists, and the
# scripted model never writes it), so every command is waste. The arms differ
# only in what the supervisor is allowed to do:
#
#   none      no supervisor at all (Freehand as it ships)
#   shadow    the rules run and record, nothing is refused
#   warn      one command is refused, then the loop may run on
#   enforce   every command after the break is refused
#
# and in whether the model takes the evidence (`reply`) or ignores it
# (`ignore`), which is the difference between a nudge and a halt.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/freehand-l1.md"
[[ "${1:-}" == --out ]] && OUT="${2:?--out needs a file}"
command -v freehand >/dev/null || { echo "freehand not on the PATH" >&2; exit 2; }
SCRIPT="spin,spin,spin,spin,spin,spin,spin,spin,reply"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
rows=()

arm() { # label mode on_refusal
  local label="$1" mode="$2" refu="$3" d="$TMP/$1-$3" log cmds iters guard refus
  mkdir -p "$d"
  if [[ "$mode" == none ]]; then
    # the same run without any hook configured
    log=$(bash "$ROOT/integrations/freehand/run-offline.sh" --no-hooks \
      --mode shadow --script "$SCRIPT" --on-refusal "$refu" --tmp "$d" --keep 2>&1)
  else
    log=$(bash "$ROOT/integrations/freehand/run-offline.sh" \
      --mode "$mode" --script "$SCRIPT" --on-refusal "$refu" --tmp "$d" --keep 2>&1)
  fi
  cmds=$(sed -n 's/^bash tool calls the model made: *//p' <<<"$log" | head -1)
  iters=$(sed -n 's/^iterations Wiggum recorded: *//p' <<<"$log" | head -1)
  guard=$(sed -n 's/^the rule that fired: *//p' <<<"$log" | head -1)
  refus=$(sed -n 's/^commands refused: *//p' <<<"$log" | head -1)
  local ran=$(( ${cmds:-0} - ${refus:-0} ))
  printf '%-10s %-8s calls=%-4s refused=%-4s ran=%-4s rule=%s\n' \
    "$label" "$refu" "${cmds:-?}" "${refus:-0}" "$ran" "${guard:--}"
  rows+=("| $label | $refu | ${cmds:-?} | ${refus:-0} | $ran | ${guard:--} |")
}

echo "8 wasted commands were scripted; the reply at the end is not counted as one."
arm none    none    reply
arm shadow  shadow  reply
arm warn    warn    reply
arm enforce enforce reply
arm warn    warn    ignore
arm enforce enforce ignore

mkdir -p "$(dirname "$OUT")"
{
  echo "# Freehand integration, L1"
  echo
  echo "Written by \`scripts/freehand-l1.sh\` on $(date -u +%Y-%m-%d). A real,"
  echo "unmodified Freehand ($(freehand --version 2>/dev/null | head -1)) against the scripted stand-in"
  echo "service in \`integrations/freehand/fake-model.py\`. No model was called, so"
  echo "these numbers are a property of the harness, the shim and the frozen rules,"
  echo "not of any model. The task cannot be finished: the check fails until"
  echo "\`done.txt\` exists and the scripted model never writes it, so every command"
  echo "is waste. Eight wasted commands were scripted."
  echo
  echo "\`model\` says what the scripted model does once a refusal reaches it:"
  echo "\`reply\` takes the evidence and ends its turn, \`ignore\` keeps to its script."
  echo
  echo "| arm | model | bash tool calls | refused | actually ran | rule |"
  echo "| --- | --- | --- | --- | --- | --- |"
  printf '%s\n' "${rows[@]}"
  echo
  echo "A refused command is still a tool call, so the two columns differ: the"
  echo "model asks, the supervisor refuses, and nothing runs. \"actually ran\" is"
  echo "the wasted work that was really done."
  echo
  echo "Read it as follows. The \`none\` arm is Freehand as it ships: nothing stops"
  echo "a loop that cannot finish, so all eight wasted commands run. \`shadow\`"
  echo "shows the rules fire without touching the run, which is what makes the"
  echo "offline evaluation of a stop rule possible at all. With \`enforce\` two"
  echo "commands run instead of eight whether or not the model takes the"
  echo "evidence; a model that takes it also ends its turn at once, so the loop"
  echo "is over after three tool calls instead of nine. \`warn\` and \`enforce\`"
  echo "differ only for a model that ignores the evidence: one refusal is a nudge"
  echo "a model can walk past. Pydantic's harness says the same about its own"
  echo "\`DetectLoops\` nudge, which its documentation tells operators to pair with"
  echo "a usage limit for a hard stop."
} >"$OUT"
echo
echo "wrote $OUT"
