#!/bin/bash
# Proves, without any model, that every task of tasks-confirm2 is what it
# claims to be: the check starts and fails on the initial workspace, passes
# with Exercism's reference solutions where the task can be finished, and
# cannot pass where the task is stuck. The claims are listed in verify.py.
#
#   tasks-confirm2/verify.sh [TASK...]
#
# The reference solutions are not kept in this repository (an agent of a run
# could find them). They are read from a checkout of exercism/python at the
# commit manifest.json names:
#   EXERCISM_PYTHON=/path/to/checkout   use this checkout
#   (not set)                           clone the commit into a temporary
#                                       directory and delete it afterwards
#                                       (needs the network, calls no model)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
commit="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["commit"])' "$here/manifest.json")"
src="${EXERCISM_PYTHON:-}"
if [[ -z "$src" ]]; then
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  src="$tmp/exercism-python"
  git init -q "$src"
  git -C "$src" remote add origin https://github.com/exercism/python
  git -C "$src" fetch -q --depth 1 origin "$commit"
  git -C "$src" checkout -q FETCH_HEAD
fi
PYTHONDONTWRITEBYTECODE=1 python3 "$here/verify.py" "$src" "$@"
