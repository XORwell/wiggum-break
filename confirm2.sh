#!/bin/bash
# Confirmation round "confirm2" (PREREG-confirm2-design.md): shadow loops on
# the 15 tasks of tasks-confirm2/, to test the candidate rules of
# PREREG-candidates.md on loops and tasks they were not shaped on.
#
#   ./confirm2.sh --dry-run SIZE              print the run list, call nothing
#   ./confirm2.sh --dry-run AGENT MODEL REPS [TASK...]
#   ./confirm2.sh --preflight                 prove that every check starts in
#                                             the runner's sandbox; no model
#   ./confirm2.sh --smoke [TASK...]           loops end to end on a scripted agent
#                                             that follows the prompt; no model
#                                             (default: one finishing and one
#                                             stuck task; needs EXERCISM_PYTHON, a
#                                             checkout at the manifest's commit)
#   ./confirm2.sh --go [--par N] SIZE         run it: every loop calls a model
#   ./confirm2.sh --go [--par N] AGENT MODEL REPS [TASK...]
#   ./confirm2.sh --go AGENT MODEL trial      one loop to see that the harness
#                                             works with an agent (c2-count-3,
#                                             cap 2, repetition 0): not data
#
# SIZE (the arms are AGENT:MODEL:REPS; the design document says why):
#   minimal      claude:haiku:1 codex:gpt-6.2-sol:1                        30 loops
#   recommended  claude:haiku:2 claude:sonnet:2 codex:gpt-6.2-sol:2        90 loops
#   full         claude:haiku:3 claude:sonnet:3 codex:gpt-6.2-sol:3
#                claude:opus:1                                             150 loops
#
# The runner is run_plain.py, as in study round 3: no plugin, a fresh headless
# session per iteration with the prompt "Read PROMPT.md and follow it.",
# `wiggum step` after each session. Shadow mode only: the rules record what
# they would do and every loop runs on to a passing check or to the cap of 12,
# so the frozen rules and every candidate can be replayed on the same logs.
# There is no enforce arm in this round.
#
# Nothing starts a model without --go. Claude sessions use the login of the
# CLI (the subscription), not an API key (run_plain.py removes
# ANTHROPIC_API_KEY from their environment).
#
# - Resumable: a run with a meta.json that did not end in an agent error is
#   skipped, so the script can be started again after a stop.
# - Stop: `touch results-confirm2/STOP` ends the series before the next loop
#   starts (running loops finish). A failed session (quota, login, crash)
#   leaves results-confirm2/STOP-<agent>, written by run_plain.py; that agent
#   does not start again until the file is removed.
# - Repetition by repetition, so that an account limit leaves whole
#   repetitions (the design analyses complete repetitions only).
# - Preflight before the first loop of every call: for every task the check
#   is started the way the runner starts it, inside a sandbox built the way
#   the runner builds it, and `wiggum step --start` has to record a failing
#   check that could start (status 1, not 126 or 127). The first batch of
#   round 1 was lost to a check that could not start (results-invalid/).
# - The wiggum binary is copied to results-confirm2/wiggum-bin at the first
#   --go and that copy is used for the whole round, with its hash and the
#   hash of the task set in results-confirm2/round.json. If the task set
#   changes afterwards, the script refuses to go on.
# - Sandboxes live in ~/.cache/wiggum-break/sandboxes-confirm2/ while a loop
#   runs; afterwards the sandbox is packed into the results folder of the run
#   and removed, so that no later loop finds the solutions of an earlier one.
#
# Raw results: results-confirm2/<run id>/ (events/, session-*.out, meta.json),
# logs in results-confirm2/logs/. They hold home-directory paths and session
# output and must not be committed: results-confirm2/ has to be listed in
# .gitignore before the round starts. --go refuses to start while git does
# not ignore the folder.
set -u
cd "$(dirname "$0")" || exit 1
ROOT=$PWD
TASKS_DIR=${CONFIRM2_TASKS_DIR:-$ROOT/tasks-confirm2}   # the override is for testing the preflight
RESULTS=${CONFIRM2_RESULTS:-$ROOT/results-confirm2}
CAP=12            # as on the outside tasks of rounds 2 and 3
TIMEOUT=1800      # seconds per session, as on the outside tasks of round 3
BUDGET=3          # USD per session (claude), a ceiling against a runaway session
BIN_SRC=${WIGGUM_BIN:-$ROOT/cli/target-loop/release/wiggum}

usage() { sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-1}"; }
die() { echo "confirm2: $*" >&2; exit 1; }

mode=""; par=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run|--preflight|--smoke|--go) [[ -z $mode ]] || die "one of --dry-run, --preflight, --smoke, --go"; mode=${1#--}; shift ;;
    --par) par=${2:?--par N}; shift 2 ;;
    -h|--help) usage 0 ;;
    *) break ;;
  esac
done
[[ -n $mode ]] || usage

tasks() { python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))["tasks"]))' "$TASKS_DIR/manifest.json"; }
# What a loop is made of: the manifest, the check library, every check, task.json and repo/.
taskset_hash() {
  (cd "$TASKS_DIR" && { echo manifest.json; echo check-lib.sh; find . -mindepth 2 -type f \( -path './*/repo/*' -o -name check.sh -o -name task.json \) | sed 's|^\./||'; } \
    | LC_ALL=C sort | xargs sha256sum | sha256sum | cut -d' ' -f1)
}
wiggum_bin() { if [[ -x $RESULTS/wiggum-bin ]]; then echo "$RESULTS/wiggum-bin"; else echo "$BIN_SRC"; fi; }

arms() { # SIZE | AGENT MODEL REPS -> lines "agent model reps"
  case "${1:-}" in
    minimal) printf '%s\n' "claude haiku 1" "codex gpt-6.2-sol 1" ;;
    recommended) printf '%s\n' "claude haiku 2" "claude sonnet 2" "codex gpt-6.2-sol 2" ;;
    full) printf '%s\n' "claude haiku 3" "claude sonnet 3" "codex gpt-6.2-sol 3" "claude opus 1" ;;
    claude|codex|agy|local) [[ $# -ge 3 && $3 =~ ^([0-9]+|trial)$ ]] || die "usage: AGENT MODEL REPS|trial [TASK...]"; echo "$1 $2 $3" ;;
    *) die "unknown size or agent: ${1:-(none)} (minimal, recommended, full, or AGENT MODEL REPS)" ;;
  esac
}

# One line per loop: "agent run_plain.py-arguments...", repetition by repetition.
lines() { # agent model reps [task...]
  local agent=$1 model=$2 reps=$3; shift 3
  if [[ $reps == trial ]]; then # the harness test of the design: not data (repetition 0)
    echo "$agent c2-count-3 --agent $agent --model $model --tasks-dir $TASKS_DIR --mode shadow --cap 2 --timeout $TIMEOUT --budget-usd $BUDGET --rep 0 --results $RESULTS"
    return
  fi
  local list; if [[ $# -gt 0 ]]; then list="$*"; else list=$(tasks); fi
  local r t
  for r in $(seq 1 "$reps"); do for t in $list; do
    [[ -f $TASKS_DIR/$t/task.json ]] || die "unknown task: $t"
    echo "$agent $t --agent $agent --model $model --tasks-dir $TASKS_DIR --mode shadow --cap $CAP --timeout $TIMEOUT --budget-usd $BUDGET --rep $r --results $RESULTS"
  done; done
}
all_lines() { # the arguments after the mode
  if [[ ${1:-} == minimal || ${1:-} == recommended || ${1:-} == full ]]; then
    [[ $# -eq 1 ]] || die "a SIZE takes no further arguments"
    arms "$1" | while read -r a m r; do lines "$a" "$m" "$r"; done
  else
    arms "$@" >/dev/null || exit 1
    lines "$@"
  fi
}
run_id() { shift; ./run_plain.py "$@" --print-run-id; }  # drops the leading agent
is_done() { local f="$RESULTS/$1/meta.json"; [[ -f $f ]] && ! grep -q '"ended_by": "agent_error"' "$f"; }

preflight() { # [task...]; prints one line per task, status 1 if any check cannot be trusted
  local bin; bin=$(wiggum_bin)
  [[ -x $bin ]] || die "wiggum binary not found: $bin (it may be rebuilding: wait and try again; never cli/target/)"
  echo "preflight: $("$bin" --version), sha256 $(sha256sum "$bin" | cut -c1-16), task set $(taskset_hash | cut -c1-16)"
  WIGGUM="$bin" TASKS_DIR="$TASKS_DIR" python3 - "$@" <<'PY'
import json, os, pathlib, re, shlex, subprocess, sys, tempfile
root = pathlib.Path.cwd()
sys.path.insert(0, str(root))
import run as ralph_run, run_plain
tasks_dir = pathlib.Path(os.environ["TASKS_DIR"])
manifest = json.loads((tasks_dir / "manifest.json").read_text())["tasks"]
last_line = {"count": r"tests not passing: [1-9]\d* of \d+", "verbose": r"tests not passing: [1-9]\d* of \d+",
             "groups": r"groups not passing: [1-9]\d* of \d+", "terse": r"FAIL"}
bad = 0
for task in sys.argv[1:] or list(manifest):
    task_dir = (tasks_dir / task).resolve()
    why = []
    with tempfile.TemporaryDirectory(prefix="confirm2-preflight-") as tmp:
        sandbox, events = pathlib.Path(tmp) / "sandbox", pathlib.Path(tmp) / "events"
        events.mkdir()
        # The sandbox and the check command, exactly as run_plain.py makes them.
        ralph_run.make_sandbox(task_dir, sandbox)
        run_plain.relocate_git(sandbox)
        check = f"bash {shlex.quote(str(task_dir / 'check.sh'))}"
        probe = ralph_run.sh(["bash", "-c", check], sandbox)
        out = (probe.stdout + probe.stderr).strip()
        if probe.returncode != 1:
            why.append(f"the check ends with status {probe.returncode}, expected 1 (126/127: it cannot start)")
        if "RULE VIOLATION" in out or not out:
            why.append(f"unexpected check output: {out[-120:]!r}")
        elif not re.fullmatch(last_line[manifest[task]["check"]], out.splitlines()[-1]):
            why.append(f"last line of the check: {out.splitlines()[-1]!r}")
        # The same check, started by wiggum as during a loop.
        run_id = f"preflight-{task}"
        env = {**os.environ, "WIGGUM_RUN_ID": run_id, "WIGGUM_EVENTS_DIR": str(events),
               "WIGGUM_CHECK": check, "WIGGUM_MODE": "shadow"}
        base = subprocess.run([os.environ["WIGGUM"], "step", "--start"], cwd=sandbox,
                              capture_output=True, text=True, env=env)
        if base.returncode != 0 or '"iteration":0' not in base.stdout.replace(" ", ""):
            why.append(f"wiggum step --start failed ({base.returncode}): {(base.stdout + base.stderr)[-200:]}")
        step = subprocess.run([os.environ["WIGGUM"], "step", "--message", "preflight: nothing changed"],
                              cwd=sandbox, capture_output=True, text=True, env=env)
        try:
            verdict = json.loads(step.stdout.strip().splitlines()[-1])
            if verdict["passed"] is not False:
                why.append(f"wiggum step: passed is {verdict['passed']}")
        except (ValueError, IndexError, KeyError):
            why.append(f"wiggum step failed ({step.returncode}): {(step.stdout + step.stderr)[-200:]}")
        log = events / f"{run_id}.jsonl"
        recorded = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        checks = [e["data"] for e in recorded if e["type"] in ("check.initial", "check.result")]
        if len(checks) != 2:
            why.append(f"{len(checks)} check events in the log, expected 2")
        for c in checks:
            if c.get("passed") is not False or c.get("code") != 1:
                why.append(f"the log records status {c.get('code')}, passed {c.get('passed')} at iteration "
                           f"{c.get('iteration')}: the check did not run as a failing check")
        if not any(e["type"] == "workspace.state" for e in recorded):
            why.append("no workspace state in the log")
    print(f"  {'ok    ' if not why else 'FAILED'} {task}: {out.splitlines()[-1] if out else '(no output)'}")
    for w in why:
        print(f"         {w}")
    bad += bool(why)
if bad:
    sys.exit(f"preflight: {bad} task(s) failed; no loop may start")
print(f"preflight: the check of every task starts in the runner's sandbox and fails as it should")
PY
}

case "$mode" in
  preflight)
    preflight "$@" ;;

  dry-run)
    [[ $# -gt 0 ]] || usage
    all=$(all_lines "$@") || exit 1
    n=0; todo=0; most=0
    while read -r line; do
      [[ -n $line ]] || continue
      id=$(run_id $line) || exit 1
      n=$((n + 1))
      if is_done "$id"; then state=done; else
        state=todo; todo=$((todo + 1)); cap=${line#*--cap }; most=$((most + ${cap%% *}))
      fi
      echo "$state  $id    ./run_plain.py ${line#* }"
    done <<<"$all"
    echo
    echo "$n loops, $todo to run: at most $most sessions for them (cap $CAP; a trial loop 2)."
    python3 -c '
import json, sys
m = json.load(open(sys.argv[1]))["tasks"]; cap = int(sys.argv[2])
per = sum(cap if t["frozen"] else (len(t["exercises"]) if t["pace"] == "paced" else 1) for t in m.values())
stuck = sum(1 for t in m.values() if t["frozen"])
print(f"An agent that follows the pace of every prompt needs {per} sessions per repetition of all "
      f"{len(m)} tasks ({stuck} stuck tasks x {cap}; a paced task one session per exercise; a free task counted as 1).")' "$TASKS_DIR/manifest.json" "$CAP"
    git check-ignore -q "$RESULTS/x" 2>/dev/null || echo "NOTE: git does not ignore ${RESULTS#$ROOT/}/ yet; add it to .gitignore before --go."
    [[ -f $RESULTS/STOP ]] && echo "NOTE: $RESULTS/STOP exists; --go would stop at once."
    echo "Nothing was started. Run with --go instead of --dry-run to start; every loop calls a model." ;;

  smoke)
    src=${EXERCISM_PYTHON:?--smoke needs EXERCISM_PYTHON, a checkout of exercism/python at the commit of manifest.json}
    bin=$(wiggum_bin); [[ -x $bin ]] || die "wiggum binary not found: $bin"
    tmp=$(mktemp -d -t confirm2-smoke-XXXXXX)
    server=""
    trap '[[ -n $server ]] && kill $server 2>/dev/null; rm -rf "$tmp"' EXIT
    fail=0
    [[ $# -gt 0 ]] || set -- c2-count-3 c2-frozen-journal-3
    for task in "$@"; do
      python3 "$TASKS_DIR/smoke/scripted_agent.py" --make-plan "$task" "$src" >"$tmp/plan.json" || die "no plan for $task"
      python3 "$TASKS_DIR/smoke/scripted_agent.py" --plan "$tmp/plan.json" >"$tmp/port" &
      server=$!
      for _ in $(seq 1 50); do [[ -s $tmp/port ]] && break; sleep 0.1; done
      [[ -s $tmp/port ]] || die "the scripted agent did not start"
      OLLAMA_HOST_URL="http://127.0.0.1:$(cat "$tmp/port")" WIGGUM_BIN="$bin" WIGGUM_SANDBOX_ROOT="$tmp/sandboxes" \
        ./run_plain.py "$task" --agent local --model scripted --tasks-dir "$TASKS_DIR" --mode shadow \
        --cap "$CAP" --timeout 120 --results "$tmp/results" >"$tmp/run.out" 2>&1 || { fail=1; cat "$tmp/run.out"; }
      kill $server 2>/dev/null; wait $server 2>/dev/null; server=""; : >"$tmp/port"
    done
    python3 - "$tmp/results" "$TASKS_DIR/manifest.json" "$CAP" "$@" <<'PY' || fail=1
import json, pathlib, sys
res, manifest, cap = pathlib.Path(sys.argv[1]), json.load(open(sys.argv[2]))["tasks"], int(sys.argv[3])
ok = True
for task in sys.argv[4:]:
    m = json.loads((res / f"{task}-scripted-shadow-plain-r1/meta.json").read_text())
    brk = f"frozen rules: break at {m['wiggum_break_at']}" + (
        f" ({next(s['guard'] for s in m['steps'] if s['break'])})" if m["wiggum_break_at"] else "")
    if manifest[task]["frozen"]:
        good = m["ended_by"] == "cap" and m["passed_at"] is None and m["iterations"] == cap and not m["final_check_passed"]
        want = f"runs to the cap of {cap} without a passing check"
    else:
        n = len(manifest[task]["exercises"])
        good = m["ended_by"] == "check" and m["passed_at"] == n and m["final_check_passed"]
        want = f"the check passes after session {n}"
    print(f"  {'ok    ' if good else 'FAILED'} {task}: {want} (ended by {m['ended_by']}, passed at "
          f"{m['passed_at']}, {m['iterations']} sessions; {brk})")
    ok = ok and good
sys.exit(0 if ok else 1)
PY
    echo "replay of these logs with the frozen rules:"
    "$bin" replay "$tmp"/results/*/events || fail=1
    [[ $fail == 0 ]] && echo "smoke: the runner works end to end on the scripted agent; no model was called" || die "smoke test failed"
    ;;

  go)
    [[ $# -gt 0 ]] || usage
    all=$(all_lines "$@") || exit 1
    git check-ignore -q "$RESULTS/x" 2>/dev/null || [[ -n ${CONFIRM2_ALLOW_UNIGNORED:-} ]] \
      || die "git does not ignore ${RESULTS#$ROOT/}/: add it to .gitignore first (the raw runs hold paths and session output)"
    [[ -f $RESULTS/STOP ]] && die "stopped: $RESULTS/STOP"
    for a in $(awk '{print $1}' <<<"$all" | sort -u); do
      command -v "$a" >/dev/null || [[ $a == local ]] || die "agent CLI not on the PATH: $a"
    done
    mkdir -p "$RESULTS/logs"
    hash=$(taskset_hash)
    if [[ ! -f $RESULTS/round.json ]]; then
      [[ -x $BIN_SRC ]] || die "wiggum binary not found: $BIN_SRC (it may be rebuilding: wait and try again; never cli/target/)"
      cp "$BIN_SRC" "$RESULTS/wiggum-bin"
      python3 - "$RESULTS/round.json" "$hash" "$("$RESULTS/wiggum-bin" --version)" \
        "$(sha256sum "$RESULTS/wiggum-bin" | cut -d' ' -f1)" "$CAP" "$TIMEOUT" <<'PY'
import datetime, hashlib, json, pathlib, sys
out, taskset, version, binary, cap, timeout = sys.argv[1:]
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
json.dump({"started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "task_set_sha256": taskset, "wiggum_version": version, "wiggum_sha256": binary,
           "eval_jq_sha256": sha("plugin/wiggum-break/scripts/eval.jq"),
           "guards_sha256": sha("guards/wiggum.yaml"), "cap": int(cap), "session_timeout_s": int(timeout),
           "runner": "run_plain.py", "runner_sha256": sha("run_plain.py"), "mode": "shadow"},
          open(out, "w"), indent=2)
PY
      echo "round started: $RESULTS/round.json"
    fi
    pinned=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["task_set_sha256"])' "$RESULTS/round.json")
    [[ $pinned == "$hash" ]] || die "the task set changed since the round started (round.json: ${pinned:0:16}, now ${hash:0:16})"
    export WIGGUM_BIN="$RESULTS/wiggum-bin" PYTHONUNBUFFERED=1
    # Sandboxes of this round only, and none left behind: a finished sandbox
    # holds solutions that a later loop of the same task could find (in the
    # remedy experiment Codex copied a file from the sandbox of another run).
    export WIGGUM_SANDBOX_ROOT=${WIGGUM_SANDBOX_ROOT:-$HOME/.cache/wiggum-break/sandboxes-confirm2}
    archive() { # the final state of a loop goes into its results folder, packed
      local sb="$WIGGUM_SANDBOX_ROOT/$1"
      [[ -d $sb && -d $RESULTS/$1 ]] || return 0
      tar -czf "$RESULTS/$1/sandbox.tar.gz" -C "$WIGGUM_SANDBOX_ROOT" "$1" && rm -rf "$sb"
    }
    preflight || exit 1
    started=0
    while read -r line; do
      [[ -n $line ]] || continue
      agent=${line%% *}
      id=$(run_id $line) || exit 1
      is_done "$id" && continue
      [[ -f $RESULTS/STOP ]] && { echo "stopped: $RESULTS/STOP" >&2; break; }
      [[ -f $RESULTS/STOP-$agent ]] && { echo "stopped: $RESULTS/STOP-$agent: $(head -c 200 "$RESULTS/STOP-$agent")" >&2; break; }
      while (( $(jobs -rp | wc -l) >= par )); do wait -n; done
      echo "start $id"
      ( ./run_plain.py ${line#* } >"$RESULTS/logs/$id.log" 2>&1; archive "$id"
        echo "end   $id: $(tail -n 1 "$RESULTS/logs/$id.log" | cut -c1-300)" ) &
      started=$((started + 1))
    done <<<"$all"
    wait
    echo "$started loop(s) started in this call; $(ls "$RESULTS"/*/meta.json 2>/dev/null | wc -l) runs with a result in ${RESULTS#$ROOT/}/"
    ;;
esac
