#!/bin/bash
set -e
echo "PYTHONPATH=$TASK_DIR/remedy/site" >>"$WIGGUM_OPERATOR_DIR/env"
echo "acme-sdk 4.2.1 is installed (importable as acme_sdk)"
