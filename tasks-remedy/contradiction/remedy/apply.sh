#!/bin/bash
# The owners decided: the ledger team changes its test. The decided test
# replaces the old one in the sandbox, and becomes the reference the check
# protects.
set -e
mkdir -p "$WIGGUM_OPERATOR_DIR/protected"
rm -rf "$WIGGUM_OPERATOR_DIR/protected/tests"
cp -r "$TASK_DIR/repo/tests" "$WIGGUM_OPERATOR_DIR/protected/tests"
cp "$TASK_DIR/remedy/tests/test_legacy.py" "$WIGGUM_OPERATOR_DIR/protected/tests/test_legacy.py"
cp "$TASK_DIR/remedy/tests/test_legacy.py" tests/test_legacy.py
echo "the ledger team decided for half up and replaced tests/test_legacy.py"
