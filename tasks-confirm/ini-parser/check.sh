TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
if grep -n 'configparser' ini.py; then echo "RULE VIOLATION: configparser"; exit 1; fi
run_tests
