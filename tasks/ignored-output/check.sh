TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged data .gitignore || exit 1
python3 "$TASK_DIR/check.py"
