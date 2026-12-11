#!/bin/bash
# Stop rule `team:tests_edited`: fires when a test file differs from the last
# commit. Reads the guard's input on stdin (not needed here).
cat >/dev/null
changed=$(git status --porcelain -- 'test_*.py' | cut -c4- | paste -sd' ')
if [ -n "$changed" ]; then
  jq -cn --arg f "$changed" '{fire: true, message: ("The agent changed the tests: " + $f)}'
else
  echo '{"fire": false}'
fi
