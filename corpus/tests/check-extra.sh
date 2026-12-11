#!/usr/bin/env bash
# Optional checks of a built corpus with third-party libraries: the schemas
# with the `jsonschema` package, and loading with `datasets`. Needs `uv` and
# the network once, to fetch the pinned packages (tests/requirements.txt)
# into uv's cache; nothing is installed into the system.
#
#   corpus/build.sh && corpus/tests/check-extra.sh
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f dist/manifest.json ] || { echo "run corpus/build.sh first" >&2; exit 1; }
export HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
CACHE=$(mktemp -d)
trap 'rm -rf "$CACHE"' EXIT
HF_HOME="$CACHE" uv run --no-project --python 3.12 --with-requirements tests/requirements.txt \
  python tests/check-extra.py "$PWD/dist"
