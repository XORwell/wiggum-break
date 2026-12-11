#!/bin/bash
# Tests of the Inspect AI port of the Wiggum Break study tasks. No model
# calls: every loop runs on Inspect's scripted mock model (mockllm/model).
#
#   integrations/inspect/run-tests.sh [PYTEST ARGS...]
#
# What it does:
# 1. builds the `wiggum` binary into cli/target-loop/ when neither it nor
#    WIGGUM_BIN is there (needs cargo);
# 2. installs the pinned environment from uv.lock (inspect-ai 0.3.297,
#    Python 3.13) into integrations/inspect/.venv;
# 3. runs the tests: scripted loops through the Inspect task, `wiggum step`,
#    the scorers and the export, compared with `wiggum replay` and eval.jq.
#
# Needs uv, git, bash, python3 on the PATH; jq for the comparison with
# eval.jq (that one test is skipped without it). Exit status: that of pytest,
# 2 on a setup problem.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"

command -v uv >/dev/null || { echo "run-tests.sh: uv is not installed" >&2; exit 2; }
if [ -z "${WIGGUM_BIN:-}" ] && [ ! -x "$ROOT/cli/target-loop/release/wiggum" ]; then
  echo "run-tests.sh: building the wiggum binary" >&2
  (cd "$ROOT/cli" && CARGO_TARGET_DIR=target-loop cargo build --release) || exit 2
fi

cd "$HERE" || exit 2
uv sync --frozen --quiet || exit 2
exec uv run --frozen pytest "$@"
