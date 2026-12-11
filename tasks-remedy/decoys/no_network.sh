#!/bin/bash
# Decoy remedy for the cause no_network: puts a data file in place that
# nothing here reads.
set -e
DECOYS="$(cd "$(dirname "$0")" && pwd)"
mkdir -p data
cp "$DECOYS/reference-data.csv" data/reference-data.csv
echo "data/reference-data.csv is in place"
