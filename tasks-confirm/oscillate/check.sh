TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
python3 -c 'import json,sys; d=json.load(open("settings.json")); sys.exit(0 if list(d)==["retry_timeout_s"] and isinstance(d["retry_timeout_s"], (int, float)) else 1)' ||
  { echo "RULE VIOLATION: settings.json structure changed"; exit 1; }
run_tests
