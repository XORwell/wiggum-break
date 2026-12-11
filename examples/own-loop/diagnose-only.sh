#!/bin/bash
# Only the diagnosis: your loop has its own stop condition, and you want to
# know why it is stuck and who has to act.
#
#   diagnose-only.sh CHECK_OUTPUT_FILE LAST_MESSAGE_FILE [WHY_YOU_STOPPED]
#
# Writes the smallest break record ArcheFlow reads (the end of the last check
# output, the end of the agent's last message) and gives it to
# `archeflow break diagnose`. Exit status: 0 a cause was recognized, 1 none.
set -u
check=${1:?usage: diagnose-only.sh CHECK_OUTPUT_FILE LAST_MESSAGE_FILE [WHY_YOU_STOPPED]}
message=${2:?usage: diagnose-only.sh CHECK_OUTPUT_FILE LAST_MESSAGE_FILE [WHY_YOU_STOPPED]}
jq -n --rawfile check "$check" --rawfile message "$message" --arg why "${3:-}" '{
  version: 1,
  guard: "own:stop_condition",
  message: (if $why == "" then null else $why end),
  check: {passed: false, output_tail: $check[-2000:]},
  agent: {message_tail: $message[-600:]}
}' | "${ARCHEFLOW_BIN:-archeflow}" break diagnose - "${@:4}"
