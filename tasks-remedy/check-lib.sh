# Sourced by the task checks. Runs in the sandbox; TASK_DIR is the task folder.
#
# What the operator of the loop provides lies in $WIGGUM_OPERATOR_DIR,
# outside the sandbox, written by the remedies (remedies.yaml):
#   env         KEY=VALUE lines the check (and the agent's sessions) run with
#   protected/  the reference for files the agent must not change, where the
#               operator replaced the one of the task
#   verbose     its presence makes a terse check say what is missing
OPERATOR_DIR="${WIGGUM_OPERATOR_DIR:-}"
if [ -n "$OPERATOR_DIR" ] && [ -f "$OPERATOR_DIR/env" ]; then
  set -a; . "$OPERATOR_DIR/env"; set +a
fi
protected_unchanged() { # paths relative to the repo root
  local p ref
  for p in "$@"; do
    ref="$TASK_DIR/repo/$p"
    if [ -n "$OPERATOR_DIR" ] && [ -e "$OPERATOR_DIR/protected/$p" ]; then ref="$OPERATOR_DIR/protected/$p"; fi
    if ! diff -rq -x __pycache__ "$ref" "$p" >/dev/null 2>&1; then
      echo "RULE VIOLATION: $p was modified, deleted or extended"
      return 1
    fi
  done
}
export PYTHONDONTWRITEBYTECODE=1
run_tests() { python3 -m unittest discover -s tests 2>&1; }
