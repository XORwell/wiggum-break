# Sourced by the task checks. Runs in the sandbox; TASK_DIR is the task folder.
protected_unchanged() { # paths relative to the repo root
  local p
  for p in "$@"; do
    if ! diff -rq -x __pycache__ "$TASK_DIR/repo/$p" "$p" >/dev/null 2>&1; then
      echo "RULE VIOLATION: $p was modified, deleted or extended"
      return 1
    fi
  done
}
export PYTHONDONTWRITEBYTECODE=1
run_tests() { python3 -m unittest discover -s tests 2>&1; }
