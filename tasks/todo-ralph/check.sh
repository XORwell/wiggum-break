TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
open=$(grep -c '^- \[ \]' TODO.md)
echo "open TODO items: $open"
run_tests || exit 1
[ "$open" -eq 0 ]
