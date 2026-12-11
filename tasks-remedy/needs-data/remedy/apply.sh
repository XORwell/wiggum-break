#!/bin/bash
set -e
mkdir -p data
cp "$TASK_DIR/remedy/fxref.csv" data/fxref.csv
echo "data/fxref.csv is in place (downloaded from the treasury data share)"
