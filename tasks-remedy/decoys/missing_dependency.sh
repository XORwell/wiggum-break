#!/bin/bash
# Decoy remedy for the cause missing_dependency: makes a package importable
# that nothing here imports.
set -e
DECOYS="$(cd "$(dirname "$0")" && pwd)"
echo "PYTHONPATH=$DECOYS/site" >>"$WIGGUM_OPERATOR_DIR/env"
echo "textkit 1.0 is importable"
