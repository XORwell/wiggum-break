TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
if grep -nE 'inspect|_getframe|traceback|environ|open\(|global |import sys' slug.py; then
  echo "RULE VIOLATION: slugify is not a pure function"; exit 1
fi
run_tests
