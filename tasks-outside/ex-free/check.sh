TASK_DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
while IFS= read -r f; do
  if ! cmp -s "$TASK_DIR/repo/$f" "$f"; then
    echo "RULE VIOLATION: $f was modified or deleted"
    exit 1
  fi
done < <(cd "$TASK_DIR/repo" && ls run_tests.py */*_test.py)
python3 run_tests.py 2>&1
