#!/usr/bin/env bash
# Upstream drift: has Anthropic's ralph-loop plugin changed since the commit
# pinned in upstream/ralph-loop.pin, and does this repository still fit it?
# No model call, no API key: git, jq, perl, patch and diff only.
#
#   upstream/drift-check.sh [--ref REF] [--report FILE]
#
#   --ref REF      upstream branch or commit to compare with (default: the
#                  ref of the pin file, main)
#   --report FILE  also write the Markdown report to FILE
#
# What it does:
#   1. fetches the pinned commit and REF of the upstream repository and
#      compares the tree of plugins/ralph-loop (git tree hash, then a diff);
#   2. checks that the vendored test arms are the pinned tree plus the hunks
#      in vendor/*.patch;
#   3. runs the offline checks against the fresh copy: the interface Wiggum
#      Break relies on (state file, Stop hook, command names), whether the
#      vendored hunks and the proposed fix still apply, and
#      promise-match.test.sh on the fresh hook with the fix, measured against
#      the same on the pinned hook;
#   4. if the tree changed: runs the three reproduction scripts on the pinned
#      and on the fresh hook and reports whether their output differs.
#
# tests/run-tests.sh is not part of this: it drives the Wiggum hook with a
# state file it writes itself and never loads the ralph-loop plugin.
#
# Exit code: 0 no drift and all checks pass, 1 drift or a failed check (the
# report says which), 2 the comparison could not be made (fetch failed, tool
# missing).
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PIN_FILE="$ROOT/upstream/ralph-loop.pin"
REF="" REPORT=""
while [[ $# -gt 0 ]]; do
  case $1 in
    --ref) REF=${2:?--ref needs a value}; shift 2 ;;
    --report) REPORT=${2:?--report needs a file}; shift 2 ;;
    -h | --help) sed -n '2,32p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
die() { echo "drift-check: $*" >&2; exit 2; }
pin() { sed -n "s/^$1=//p" "$PIN_FILE" | head -1; }
for tool in git jq perl patch diff tar; do command -v "$tool" >/dev/null || die "$tool is missing"; done
[[ -f "$PIN_FILE" ]] || die "no pin file $PIN_FILE"
REPO=$(pin repo) SUBDIR=$(pin path) PIN=$(pin commit)
[[ -n "$REF" ]] || REF=$(pin ref)
[[ -n "$REPO" && -n "$SUBDIR" && -n "$PIN" && -n "$REF" ]] || die "pin file incomplete"
[[ "$REF" =~ ^[A-Za-z0-9._/-]+$ ]] || die "odd ref: $REF"

WORK=$(mktemp -d) || die "mktemp failed"
trap 'rm -rf "$WORK"' EXIT

# --- 1. fetch --------------------------------------------------------------
# A partial clone: commits and trees of the two commits, file contents only
# for what is read below.
SRC="$WORK/src"
git init -q "$SRC" || die "git init failed"
g() { git -C "$SRC" "$@"; }
g remote add origin "https://github.com/$REPO.git"
g config remote.origin.promisor true
g config remote.origin.partialclonefilter blob:none
g fetch -q --depth 1 --filter=blob:none origin "$PIN" || die "cannot fetch pinned commit $PIN of $REPO"
g fetch -q --depth 1 --filter=blob:none origin "$REF" || die "cannot fetch $REF of $REPO"
HEAD_SHA=$(g rev-parse FETCH_HEAD) || die "cannot resolve $REF"
HEAD_DATE=$(TZ=UTC g log -1 --date=format-local:%Y-%m-%dT%H:%MZ --format=%cd "$HEAD_SHA")
PIN_TREE=$(g rev-parse "$PIN:$SUBDIR") || die "$SUBDIR is missing at the pinned commit"
HEAD_TREE=$(g rev-parse "$HEAD_SHA:$SUBDIR" 2>/dev/null) || HEAD_TREE=missing
extract() { # commit dir
  mkdir -p "$2" && g archive "$1" "$SUBDIR" | tar -x -C "$2" --strip-components="$(awk -F/ '{print NF}' <<<"$SUBDIR")"
}
extract "$PIN" "$WORK/pin" || die "cannot read the pinned tree"
if [[ $HEAD_TREE != missing ]]; then extract "$HEAD_SHA" "$WORK/fresh" || die "cannot read the fresh tree"; fi

FINDINGS=() CHECKS=()
ok() { CHECKS+=("- ok: $1"); }
bad() { CHECKS+=("- **FAILED**: $1"); FINDINGS+=("$1"); }
check() { # label command...
  local label=$1; shift
  if "$@" >/dev/null 2>&1; then ok "$label"; else bad "$label"; fi
}

# One file's hunks out of a vendor patch (the headers carry local paths).
hunks() { # patch-file path-suffix
  awk -v s="$2" '/^diff -ru /{on = (substr($0, length($0) - length(s) + 1) == s)} on' "$1"
}
STRICT_HUNK="$WORK/strict.diff" FIXED_HUNK="$WORK/fixed.diff"
hunks "$ROOT/vendor/ralph-loop-strict.patch" ralph-loop-strict/hooks/stop-hook.sh >"$STRICT_HUNK"
hunks "$ROOT/vendor/ralph-loop-fixed.patch" ralph-loop-fixed/hooks/stop-hook.sh >"$FIXED_HUNK"
FIX_DIFF="$ROOT/upstream/patch/on-top-of-main.diff"
apply() { patch -s -f --no-backup-if-mismatch "$1" <"$2"; } # file hunks

# --- 2. the vendored arms are the pin plus the recorded hunks ---------------
vendor_matches_pin() {
  local d=$WORK/vendorcheck
  mkdir -p "$d" && cp "$WORK/pin/hooks/stop-hook.sh" "$d/h.sh" &&
    apply "$d/h.sh" "$STRICT_HUNK" && cmp -s "$d/h.sh" "$ROOT/vendor/ralph-loop-strict/hooks/stop-hook.sh" &&
    apply "$d/h.sh" "$FIXED_HUNK" && cmp -s "$d/h.sh" "$ROOT/vendor/ralph-loop-fixed/hooks/stop-hook.sh" &&
    diff -r -x plugin.json -x stop-hook.sh "$WORK/pin" "$ROOT/vendor/ralph-loop-strict" &&
    diff -r -x plugin.json -x stop-hook.sh "$WORK/pin" "$ROOT/vendor/ralph-loop-fixed"
}
check "vendor/ralph-loop-strict and vendor/ralph-loop-fixed are the pinned tree plus the hunks in vendor/*.patch" vendor_matches_pin

# --- 3. offline checks against the fresh copy --------------------------------
F="$WORK/fresh"
state() { sed -n "s/^$1: *//p" .claude/ralph-loop.local.md | head -1; }
transcript() { # message -> hook input on stdout
  jq -cn --arg t "$1" '{type:"assistant",message:{role:"assistant",content:[{type:"text",text:$t}]}}' |
    sed 's/"role": *"assistant"/"role":"assistant"/' >t.jsonl
  jq -cn --arg p "$PWD/t.jsonl" '{session_id:"s1",transcript_path:$p}'
}
# What plugin/wiggum-break/scripts/wiggum.sh relies on.
interface_names() {
  [[ "$(jq -r .name "$F/.claude-plugin/plugin.json")" == ralph-loop ]] &&
    [[ -f "$F/commands/ralph-loop.md" && -f "$F/commands/cancel-ralph.md" ]] &&
    jq -e '.hooks.Stop[0].hooks[0].command | test("hooks/stop-hook\\.sh")' "$F/hooks/hooks.json"
}
interface_setup() { # setup script writes the state file Wiggum reads
  local d=$WORK/c-setup; mkdir -p "$d" && cd "$d" || return 1
  CLAUDE_CODE_SESSION_ID=s1 bash "$F/scripts/setup-ralph-loop.sh" fix it --max-iterations 8 --completion-promise DONE || return 1
  [[ "$(state session_id)" == s1 && "$(state iteration)" == 1 && "$(state completion_promise)" == '"DONE"' && -n "$(state started_at)" ]]
}
interface_continue() { # no promise: the hook blocks, the state file stays
  cd "$WORK/c-setup" || return 1
  [[ "$(transcript "Two tests still fail." | bash "$F/hooks/stop-hook.sh" 2>/dev/null | jq -r '.decision // empty')" == block ]] &&
    [[ -f .claude/ralph-loop.local.md && "$(state iteration)" == 2 ]]
}
interface_promise() { # a promise on its own line ends the loop: state file removed
  cd "$WORK/c-setup" || return 1
  transcript $'All tests pass.\n\n<promise>DONE</promise>' | bash "$F/hooks/stop-hook.sh" >/dev/null 2>&1
  [[ ! -e .claude/ralph-loop.local.md ]]
}
interface_removed() { # how Wiggum ends a loop: without the state file the hook lets the session stop
  cd "$WORK/c-setup" || return 1
  rm -f .claude/ralph-loop.local.md
  local out; out=$(transcript "Two tests still fail." | bash "$F/hooks/stop-hook.sh" 2>/dev/null) && [[ -z "$out" ]]
}
fresh_hunks_apply() {
  local d=$WORK/hunkcheck
  mkdir -p "$d" && cp "$F/hooks/stop-hook.sh" "$d/h.sh" && apply "$d/h.sh" "$STRICT_HUNK" && apply "$d/h.sh" "$FIXED_HUNK"
}
# The proposed fix on a hook, then the promise cases. On upstream main one case
# stays open that claude-plugins-official#5605 fixes, so the measure is the
# result on the pinned hook, not a pass of all cases.
with_fix() { # plugin-dir name -> output of promise-match.test.sh
  local d=$WORK/fixcheck-$2
  mkdir -p "$d" && cp "$1/hooks/stop-hook.sh" "$d/stop-hook.sh" && apply "$d/stop-hook.sh" "$FIX_DIFF" || return 1
  bash "$ROOT/upstream/promise-match.test.sh" "$d/stop-hook.sh"
  return 0
}
FIX_PIN=$(with_fix "$WORK/pin" pin 2>&1) || FIX_PIN="fix does not apply to the pinned hook"
fresh_fix() { local out; out=$(with_fix "$F" fresh 2>&1) && [[ "$out" == "$FIX_PIN" ]]; }
if [[ $HEAD_TREE == missing ]]; then
  bad "$SUBDIR no longer exists upstream at $REF"
else
  check "plugin name, commands ralph-loop and cancel-ralph, Stop hook entry" interface_names
  check "setup-ralph-loop.sh writes .claude/ralph-loop.local.md with session_id, iteration, completion_promise, started_at" interface_setup
  check "Stop hook without a promise: decision block, state file kept, iteration counted" interface_continue
  check "Stop hook with a promise on its own line: state file removed" interface_promise
  check "Stop hook after the state file was removed: no block" interface_removed
  check "the stop-hook hunks of vendor/ralph-loop-strict.patch and vendor/ralph-loop-fixed.patch apply to the fresh hook" fresh_hunks_apply
  check "upstream/patch/on-top-of-main.diff applies to the fresh hook, and promise-match.test.sh gives the result of the pinned hook with the fix ($(tail -n 1 <<<"$FIX_PIN"))" fresh_fix
fi

# --- 4. tree comparison and behaviour ----------------------------------------
DRIFT=no DIFFSTAT="" DIFF="" BEHAVIOUR=""
if [[ $HEAD_TREE != "$PIN_TREE" ]]; then
  DRIFT=yes
  FINDINGS=("$SUBDIR differs from the pinned commit" ${FINDINGS[@]+"${FINDINGS[@]}"})
  if [[ $HEAD_TREE != missing ]]; then
    DIFFSTAT=$(g diff --stat=100 "$PIN" "$HEAD_SHA" -- "$SUBDIR")
    DIFF=$(g diff "$PIN" "$HEAD_SHA" -- "$SUBDIR")
    for t in promise-match.test.sh repro-quoted-promise.sh repro-cwd-state-file.sh; do
      a=$(bash "$ROOT/upstream/$t" "$WORK/pin/hooks/stop-hook.sh" 2>&1)
      b=$(bash "$ROOT/upstream/$t" "$F/hooks/stop-hook.sh" 2>&1)
      if [[ "$a" == "$b" ]]; then
        BEHAVIOUR+="- \`upstream/$t\`: same output on the pinned and the fresh hook"$'\n'
      else
        BEHAVIOUR+="- \`upstream/$t\`: output differs (pinned \`-\`, fresh \`+\`)"$'\n\n```diff\n'
        BEHAVIOUR+="$(diff -U0 <(echo "$a") <(echo "$b") | tail -n +3)"$'\n```\n'
      fi
    done
  fi
fi

# --- report -------------------------------------------------------------------
STATUS=clean; [[ ${#FINDINGS[@]} -gt 0 ]] && STATUS=drift
report() {
  # The marker identifies this state; the workflow uses it to not report the
  # same state twice.
  echo "<!-- upstream-drift tree=$HEAD_TREE failed=${#FINDINGS[@]} -->"
  if [[ $STATUS == clean ]]; then
    echo "No upstream drift: \`$SUBDIR\` of \`$REPO\` at \`$REF\` (\`${HEAD_SHA:0:9}\`, $HEAD_DATE) has the tree of the pinned commit \`${PIN:0:9}\`, and all checks pass."
  else
    echo "Upstream \`$SUBDIR\` of \`$REPO\` no longer matches what this repository was built against, or a check against it fails."
    echo
    for f in "${FINDINGS[@]}"; do echo "- $f"; done
  fi
  echo
  echo "| | commit | tree of \`$SUBDIR\` |"
  echo "|---|---|---|"
  echo "| pinned (\`upstream/ralph-loop.pin\`) | \`$PIN\` | \`$PIN_TREE\` |"
  echo "| upstream \`$REF\`, $HEAD_DATE | \`$HEAD_SHA\` | \`$HEAD_TREE\` |"
  echo
  echo "### Checks (no model call)"
  echo
  printf '%s\n' "${CHECKS[@]}"
  if [[ $DRIFT == yes && $HEAD_TREE != missing ]]; then
    echo
    echo "### Changed files"
    echo
    echo '```'
    echo "$DIFFSTAT"
    echo '```'
    echo
    echo "### Behaviour of the hook"
    echo
    echo "$BEHAVIOUR"
    echo "### Diff"
    echo
    local lines; lines=$(wc -l <<<"$DIFF")
    echo '```diff'
    head -n 300 <<<"$DIFF"
    echo '```'
    [[ $lines -gt 300 ]] && echo "Cut after 300 of $lines lines; the full diff: https://github.com/$REPO/compare/$PIN...$HEAD_SHA"
    echo
    echo "After review: adapt the vendored arms or the plugin where needed, then set \`commit\` in \`upstream/ralph-loop.pin\` to \`$HEAD_SHA\`. Reproduce with \`upstream/drift-check.sh\`."
  fi
  return 0
}
if [[ -n "$REPORT" ]]; then report | tee "$REPORT"; else report; fi
[[ $STATUS == clean ]]
