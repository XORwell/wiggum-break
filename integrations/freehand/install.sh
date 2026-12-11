#!/bin/bash
# Writes the Wiggum Break hooks into Freehand's user configuration.
#
#   ./install.sh                 print the hooks block and what would change
#   ./install.sh --write         write it into $FREEHAND_HOME/config.json
#   ./install.sh --write --mode enforce
#   ./install.sh --remove        take the Wiggum hooks out again
#
# Freehand reads hooks only from its user configuration (a repository cannot
# add them), so this touches one file: ${FREEHAND_HOME:-~/.freehand}/config.json.
# A backup is kept next to it. Other keys and other hooks are left alone.
#
# The timeouts matter: `wiggum step` runs the project's check command, so the
# recording hook gets Freehand's maximum of 120 s. If the check takes longer
# the hook is killed, no verdict is written and nothing is refused: the shim
# fails open. Keep the check fast, or record every Nth command
# (WIGGUM_FREEHAND_EVERY).
set -uo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
SHIM="$DIR/wiggum-freehand.sh"
HOME_DIR="${FREEHAND_HOME:-$HOME/.freehand}"
CFG="$HOME_DIR/config.json"
mode=warn
write=0
remove=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --write) write=1; shift ;;
    --remove) remove=1; shift ;;
    --mode) mode="${2:?--mode needs shadow, warn or enforce}"; shift 2 ;;
    -h | --help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "install.sh: unknown argument: $1" >&2; exit 2 ;;
  esac
done
case "$mode" in shadow | warn | enforce) ;; *) echo "install.sh: --mode must be shadow, warn or enforce" >&2; exit 2 ;; esac
command -v jq >/dev/null || { echo "install.sh: needs jq" >&2; exit 2; }
[[ -x "$SHIM" ]] || { echo "install.sh: not executable: $SHIM" >&2; exit 2; }

cmd="WIGGUM_FREEHAND_MODE=$mode $SHIM"
block=$(jq -n --arg c "$cmd" '{
  on_session_start: [{command: $c, timeout_s: 120}],
  pre_bash:         [{command: $c, timeout_s: 10}],
  post_bash:        [{command: $c, timeout_s: 120}],
  post_turn:        [{command: $c, timeout_s: 10}]}')

current="{}"
if [[ -f "$CFG" ]]; then
  current=$(cat "$CFG")
  jq -e . >/dev/null 2>&1 <<<"$current" || { echo "install.sh: $CFG is not JSON; fix it first" >&2; exit 1; }
fi

if [[ $remove -eq 1 ]]; then
  next=$(jq --arg s "$SHIM" '
    if .hooks then .hooks |= with_entries(
      .value |= [ .[] | select((if type == "string" then . else (.command // "") end) | contains($s) | not) ])
      | .hooks |= with_entries(select(.value | length > 0))
      | (if (.hooks | length) == 0 then del(.hooks) else . end)
    else . end' <<<"$current")
else
  next=$(jq --argjson b "$block" '.hooks = ((.hooks // {}) + $b)' <<<"$current")
fi

if [[ $write -eq 0 ]]; then
  echo "# would write to $CFG (nothing changed; add --write)"
  echo "# hooks block:"
  printf '%s\n' "$block"
  if command -v diff >/dev/null; then
    echo "# diff:"
    diff <(jq -S . <<<"$current") <(jq -S . <<<"$next") || true
  fi
  exit 0
fi

mkdir -p "$HOME_DIR"
[[ -f "$CFG" ]] && cp -p "$CFG" "$CFG.wiggum-backup"
tmp=$(mktemp "$CFG.XXXXXX")
printf '%s\n' "$next" | jq . >"$tmp" && mv "$tmp" "$CFG"
echo "wrote $CFG${*:+ }"
[[ -f "$CFG.wiggum-backup" ]] && echo "backup: $CFG.wiggum-backup"
if [[ $remove -eq 0 ]]; then
  echo "mode: $mode"
  echo "next: set the check in the project, then run 'wiggum doctor' there once:"
  echo "  echo '{\"check\": \"python3 -m pytest -q\"}' > .claude/wiggum.json"
fi
