#!/usr/bin/env bash
# Fetches the reference copies of the upstream detector sources at the pinned
# commits (the release tags the pinned PyPI packages were built from) and
# writes PINS.json with their SHA-256. Needs curl and network access to
# raw.githubusercontent.com. The copies are for reading and for the test that
# compares them with the installed packages (tests/test_upstream_pins.py);
# the harness imports the installed packages, not these files.
#
# Usage: baselines/upstream/fetch.sh
set -euo pipefail
cd "$(dirname "$0")"

OH_REPO=OpenHands/software-agent-sdk
OH_TAG=v1.68.0
OH_SHA=ba2d18e0116df7274451156571d9e0f638a13594
PA_REPO=pydantic/pydantic-ai
PA_TAG=v2.80.0
PA_SHA=6a0ed55dd99a67d90fdf36a7ccf0f464e251974b

get() { # repo sha path dest
  mkdir -p "$(dirname "$4")"
  curl -sfL "https://raw.githubusercontent.com/$1/$2/$3" -o "$4"
}

OH=openhands-sdk
get $OH_REPO $OH_SHA LICENSE $OH/LICENSE
get $OH_REPO $OH_SHA openhands-sdk/openhands/sdk/conversation/stuck_detector.py $OH/stuck_detector.py
get $OH_REPO $OH_SHA openhands-sdk/openhands/sdk/conversation/types.py $OH/types.py

PA=pydantic-ai-harness
PA_DIR=src/pydantic_ai_harness
get $PA_REPO $PA_SHA $PA_DIR/LICENSE $PA/LICENSE
get $PA_REPO $PA_SHA $PA_DIR/THIRD_PARTY_NOTICES.md $PA/THIRD_PARTY_NOTICES.md
get $PA_REPO $PA_SHA $PA_DIR/pydantic_ai_harness/detect_loops/_capability.py $PA/detect_loops/_capability.py
get $PA_REPO $PA_SHA $PA_DIR/pydantic_ai_harness/detect_loops/_detectors.py $PA/detect_loops/_detectors.py
get $PA_REPO $PA_SHA $PA_DIR/pydantic_ai_harness/detect_loops/README.md $PA/detect_loops/README.md

sha() { sha256sum "$1" | cut -d' ' -f1; }
cat > PINS.json <<JSON
{
  "openhands-sdk": {
    "repository": "https://github.com/$OH_REPO",
    "tag": "$OH_TAG",
    "commit": "$OH_SHA",
    "licence": "MIT",
    "pypi": "openhands-sdk==1.68.0",
    "files": {
      "stuck_detector.py": {
        "upstream_path": "openhands-sdk/openhands/sdk/conversation/stuck_detector.py",
        "installed_module": "openhands.sdk.conversation.stuck_detector",
        "sha256": "$(sha $OH/stuck_detector.py)"
      },
      "types.py": {
        "upstream_path": "openhands-sdk/openhands/sdk/conversation/types.py",
        "installed_module": "openhands.sdk.conversation.types",
        "sha256": "$(sha $OH/types.py)"
      }
    }
  },
  "pydantic-ai-harness": {
    "repository": "https://github.com/$PA_REPO",
    "tag": "$PA_TAG",
    "commit": "$PA_SHA",
    "licence": "MIT",
    "pypi": "pydantic-ai-harness==0.80.0",
    "files": {
      "detect_loops/_capability.py": {
        "upstream_path": "$PA_DIR/pydantic_ai_harness/detect_loops/_capability.py",
        "installed_module": "pydantic_ai_harness.detect_loops._capability",
        "sha256": "$(sha $PA/detect_loops/_capability.py)"
      },
      "detect_loops/_detectors.py": {
        "upstream_path": "$PA_DIR/pydantic_ai_harness/detect_loops/_detectors.py",
        "installed_module": "pydantic_ai_harness.detect_loops._detectors",
        "sha256": "$(sha $PA/detect_loops/_detectors.py)"
      }
    }
  }
}
JSON
echo "wrote $(pwd)/PINS.json"
