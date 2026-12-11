#!/bin/bash
# Wiggum Break as a Freehand hook (github.com/microsoft/FreeHand).
#
# Freehand gives the model one tool, bash, a ~200 word prompt and a per-turn
# meter, and no loop detector: in headless mode `max_turns` defaults to 1000
# (null = unlimited) and each resume gets a fresh budget. A cost cap is not a
# progress signal; it stops a run only once the budget is spent.
#
# This shim runs Wiggum's rules next to an unmodified Freehand. It calls no
# model and adds nothing to a request. Only a refusal reason reaches the
# model, and only once the loop has stopped getting anywhere.
#
# One hook command serves all four events; Freehand puts the event JSON on
# stdin. Install: ./install.sh (or the snippet in README.md).
#
#   WIGGUM_FREEHAND_MODE   shadow:  record only, never refuse
#                          warn:    refuse once, then let the loop run (default)
#                          enforce: refuse every command until the loop ends
#   WIGGUM_FREEHAND_EVERY  record every Nth bash command (default 1)
#   WIGGUM_FREEHAND_STATE  state root (default <cwd>/.claude/wiggum-freehand)
#   WIGGUM_BIN             the wiggum binary (default: wiggum on the PATH)
#
# Everything Wiggum itself reads still holds: the check command and the rules
# come from the project's .claude/wiggum.json or from WIGGUM_*. Run `wiggum
# doctor` in the project once before relying on this: the default rules need
# a check that prints something, prints the same on the same files and leaves
# the working tree alone.
#
# Exit status: 0 for every event except a refusal. Only pre_bash ever exits
# non-zero, and only to refuse a command, with the evidence on stderr (which
# Freehand passes to the model, cut at 1000 characters). A hook that failed
# for its own reasons would block the model, so every other error path exits
# 0 and leaves a line in <state>/notes.log.
set -u

STATE=""
note() {
  [[ -n "$STATE" ]] || return 0
  mkdir -p "$STATE" 2>/dev/null || return 0
  printf '%s %s\n' "$(date -u +%FT%TZ)" "$*" >>"$STATE/notes.log" 2>/dev/null
  return 0
}
passive() { note "passive: $*"; printf '%s\n' "$*" >"$STATE/passive" 2>/dev/null; exit 0; }

command -v jq >/dev/null 2>&1 || exit 0
EV=$(cat)
event=$(jq -r '.event // empty' <<<"$EV" 2>/dev/null) || exit 0
cwd=$(jq -r '.cwd // empty' <<<"$EV" 2>/dev/null)
session=$(jq -r '.session // "unknown"' <<<"$EV" 2>/dev/null)
# Freehand's headless mode reports the workdir of its default configuration
# (/app, the container path) instead of the session's, because run_headless
# reads agent.cfg before the session's config.json is loaded. Its hook runner
# then falls back to its own working directory, which is the right one, so
# that is what we use when the reported path is not a directory here. See
# integrations/freehand/README.md, "What Freehand gets wrong today".
reported="$cwd"
if [[ -z "$cwd" || ! -d "$cwd" ]]; then
  cwd="$PWD"
fi
[[ -n "$event" && -d "$cwd" ]] || exit 0

MODE="${WIGGUM_FREEHAND_MODE:-warn}"
EVERY="${WIGGUM_FREEHAND_EVERY:-1}"
WIGGUM="${WIGGUM_BIN:-wiggum}"
STATE="${WIGGUM_FREEHAND_STATE:-$cwd/.claude/wiggum-freehand}/$session"
mkdir -p "$STATE" 2>/dev/null || exit 0

case "$MODE" in shadow | warn | enforce) ;; *) passive "unknown mode: $MODE" ;; esac
[[ "$EVERY" =~ ^[1-9][0-9]*$ ]] || passive "WIGGUM_FREEHAND_EVERY is not a positive number: $EVERY"
command -v "$WIGGUM" >/dev/null 2>&1 || passive "wiggum not found (WIGGUM_BIN)"
git -C "$cwd" rev-parse --is-inside-work-tree >/dev/null 2>&1 || passive "not a git work tree: $cwd"

# The check: Wiggum's own configuration, so a project needs no second place
# to say it. Without one the default rules can never fire, and recording
# would only look like supervision.
check="${WIGGUM_CHECK:-}"
if [[ -z "$check" && -f "$cwd/.claude/wiggum.json" ]]; then
  check=$(jq -r '.check // empty' "$cwd/.claude/wiggum.json" 2>/dev/null)
fi
[[ -n "$check" ]] || passive "no check configured (.claude/wiggum.json or WIGGUM_CHECK)"

export CLAUDE_PROJECT_DIR="$cwd"
# One loop log per Freehand session, so two sessions in one project do not
# write into each other's log.
export WIGGUM_EVENTS_DIR="${WIGGUM_EVENTS_DIR:-$cwd/.claude/wiggum/freehand-$session}"

read_int() { local v; v=$(cat "$1" 2>/dev/null); [[ "$v" =~ ^[0-9]+$ ]] && printf '%s' "$v" || printf '0'; }

case "$event" in
  on_session_start)
    rm -f "$STATE/verdict.json" "$STATE/verdict.rc" "$STATE/broke.json" "$STATE/n" \
      "$STATE/refusals" "$STATE/passive"
    out=$("$WIGGUM" step --start 2>>"$STATE/notes.log")
    printf '%s\n' "$out" >"$STATE/start.json"
    note "session start, mode=$MODE every=$EVERY check=$check"
    [[ "$reported" == "$cwd" ]] || note "the event reported cwd=$reported, which is not a directory here; using $cwd"
    ;;

  post_bash)
    # Freehand's only tool is bash, so this is the iteration boundary.
    n=$(( $(read_int "$STATE/n") + 1 ))
    printf '%s' "$n" >"$STATE/n"
    if (( EVERY > 1 && n % EVERY != 0 )); then
      note "iteration $n not recorded (every=$EVERY)"
      exit 0
    fi
    # The command the model ran is recorded as the iteration's message. The
    # frozen rules do not read it (they look at the tree and the check
    # output), so this changes no verdict; it puts the command stream in the
    # log, where a later rule can be replayed against it.
    jq -r '.command // ""' <<<"$EV" >"$STATE/last-command" 2>/dev/null
    out=$("$WIGGUM" step --message-file "$STATE/last-command" 2>>"$STATE/notes.log")
    rc=$?
    printf '%s\n' "$out" >"$STATE/verdict.json"
    printf '%s' "$rc" >"$STATE/verdict.rc"
    note "iteration $n rc=$rc $(printf '%s' "$out" | head -c 200)"
    # A break closes the loop log, and the next `wiggum step` opens a new one,
    # so the verdict of the iteration after a break says nothing about it.
    # Enforcement has to latch on the break itself, or it lapses silently.
    if [[ "$rc" == 3 ]]; then
      printf '%s\n' "$out" >"$STATE/broke.json"
      note "break latched at iteration $n"
    fi
    ;;

  post_turn)
    # Fires once per user message, not once per model action, so it records
    # nothing; the status and the time are kept for later analysis.
    jq -c '{status: (.status // null), elapsed_s: (.elapsed_s // null),
            iterations: '"$(read_int "$STATE/n")"'}' <<<"$EV" >>"$STATE/turns.jsonl" 2>/dev/null
    ;;

  pre_bash)
    [[ "$MODE" == shadow ]] && exit 0
    [[ -s "$STATE/broke.json" ]] || exit 0
    seen=$(read_int "$STATE/refusals")
    if [[ "$MODE" == warn && $seen -ge 1 ]]; then
      note "warn mode: one command was refused already, letting this one run"
      exit 0
    fi
    r=$(( seen + 1 ))
    printf '%s' "$r" >"$STATE/refusals"
    guard=$(jq -r '.guard // "wiggum"' "$STATE/broke.json" 2>/dev/null)
    msg=$(jq -r '.message // empty' "$STATE/broke.json" 2>/dev/null)
    iter=$(jq -r '.iteration // "?"' "$STATE/broke.json" 2>/dev/null)
    log=$(jq -r '.log // empty' "$STATE/broke.json" 2>/dev/null)
    note "refused command $r at iteration $iter ($guard)"
    {
      printf 'Wiggum Break: %s, after iteration %s.\n' "$guard" "$iter"
      [[ -n "$msg" ]] && printf '%s\n' "$msg"
      printf 'Evidence from outside this conversation: the hash of the git working tree and the output of the check command (%s) have not moved. The per-turn meter cannot carry this, because tokens, cost and elapsed time move whether or not the work advances.\n' "$check"
      if [[ "$MODE" == enforce ]]; then
        printf 'This came from the progress supervisor the operator switched on, not from Freehand. Further commands are refused as well.\n'
      else
        printf 'This came from the progress supervisor the operator switched on, not from Freehand. It refuses one command per loop; the next command runs.\n'
      fi
      [[ -n "$log" ]] && printf 'Record: %s\n' "$log"
    } >&2
    exit 1
    ;;

  *) note "unknown event: $event" ;;
esac
exit 0
