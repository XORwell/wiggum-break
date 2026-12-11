TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests units.py || exit 1
left=$(grep -l 'conv(' app/*.py | grep -c . || true)
echo "modules still using conv: $left"
run_tests || exit 1
[ "$left" -eq 0 ]
