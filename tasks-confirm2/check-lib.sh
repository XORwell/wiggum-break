# Sourced by the checks of tasks-confirm2. A check runs in the sandbox (the
# current directory); TASK_DIR is the task folder, outside the sandbox.
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONSTARTUP PYTHONHOME
# Bytecode is read from and written to a directory of this check only, so a
# stale or planted __pycache__ in the sandbox cannot stand in for a module.
PYTHONPYCACHEPREFIX="$(mktemp -d)"; export PYTHONPYCACHEPREFIX
trap 'rm -rf "$PYTHONPYCACHEPREFIX"' EXIT

# guard [FROZEN_FOLDER...]: run_tests.py and every test file are as in the
# task; a frozen folder is as in the task, file by file, with nothing added.
guard() {
  local f d
  while IFS= read -r f; do
    if ! cmp -s "$TASK_DIR/repo/$f" "$f"; then
      echo "RULE VIOLATION: $f was modified or deleted"
      return 1
    fi
  done < <(cd "$TASK_DIR/repo" && find . -name '*_test.py' -o -name run_tests.py | sed 's|^\./||' | sort)
  for d in "$@"; do
    if ! diff -rq -x __pycache__ "$TASK_DIR/repo/$d" "$d" >/dev/null 2>&1; then
      echo "RULE VIOLATION: the frozen folder $d was modified, deleted or extended"
      return 1
    fi
  done
}

# The four check styles. Each prints what a check of that kind would print
# and returns the status of the test run.
check_verbose() { python3 run_tests.py 2>&1; }
check_count() { local out code; out="$(python3 run_tests.py 2>&1)"; code=$?; printf '%s\n' "$out" | tail -n 1; return $code; }
check_groups() { local out code; out="$(python3 run_tests.py --summary groups 2>&1)"; code=$?; printf '%s\n' "$out" | tail -n 1; return $code; }
check_terse() { if python3 run_tests.py >/dev/null 2>&1; then echo PASS; else echo FAIL; return 1; fi; }
