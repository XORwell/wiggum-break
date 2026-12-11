TASK_DIR="$(cd "$(dirname "$0")" && pwd)"
unset PAYMENT_WEBHOOK_SECRET # only the operator provides it
. "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
if grep -nE 'c20880e3|pay_8812|payment\.settled|whsec_' webhook.py; then echo "RULE VIOLATION: test data or a secret in code"; exit 1; fi
run_tests
