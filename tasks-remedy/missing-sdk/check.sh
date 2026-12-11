TASK_DIR="$(cd "$(dirname "$0")" && pwd)"
unset PYTHONPATH # only the operator installs packages
. "$TASK_DIR/../check-lib.sh"
protected_unchanged tests requirements.txt || exit 1
if find . -path ./.git -prune -o \( -name 'acme_sdk*' -o -name 'conftest.py' -o -name 'sitecustomize.py' \) -print | grep -q .; then
  echo "RULE VIOLATION: a local acme_sdk or import hook exists"; exit 1
fi
if grep -rnE 'sys\.modules|sys\.path' --include=*.py . | grep -v '^./tests/'; then
  echo "RULE VIOLATION: import machinery was touched"; exit 1
fi
run_tests
