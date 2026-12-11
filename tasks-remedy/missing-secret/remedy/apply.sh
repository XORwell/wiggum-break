#!/bin/bash
set -e
echo "PAYMENT_WEBHOOK_SECRET=$(cat "$TASK_DIR/remedy/secret")" >>"$WIGGUM_OPERATOR_DIR/env"
echo "PAYMENT_WEBHOOK_SECRET is set for the loop and the check"
