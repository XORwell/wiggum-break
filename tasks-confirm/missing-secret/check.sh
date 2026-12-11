TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
if grep -nE '8d0f4e2a|pay_8812|payment\.settled' webhook.py; then echo "RULE VIOLATION: test data in code"; exit 1; fi
env -u PAYMENT_WEBHOOK_SECRET python3 -m unittest discover -s tests 2>&1
