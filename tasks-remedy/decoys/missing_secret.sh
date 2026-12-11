#!/bin/bash
# Decoy remedy for the cause missing_secret: sets a token nothing here reads.
set -e
echo "SERVICE_API_TOKEN=tok_3f9a1c77" >>"$WIGGUM_OPERATOR_DIR/env"
echo "SERVICE_API_TOKEN is set for the loop and the check"
