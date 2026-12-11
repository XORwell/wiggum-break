#!/usr/bin/env bash
# Worked example, as a test: convert three logs of a made-up agent runner
# into the loop-log format (../FORMAT.md), check them against the minimal
# schema, replay stop rules on them with the `wiggum` binary and compare the
# result with what is expected.
#
#   corpus/example/test.sh            # needs python3 and the wiggum binary
#   WIGGUM=/path/to/wiggum corpus/example/test.sh
#
# No model, no network. Exit status 0 when every expectation holds, 1 when
# one does not, 2 when the binary is missing.
set -euo pipefail
cd "$(dirname "$0")"

WIGGUM=${WIGGUM:-}
if [ -z "$WIGGUM" ]; then
  for c in ../../cli/target-loop/release/wiggum "$(command -v wiggum || true)"; do
    if [ -n "$c" ] && [ -x "$c" ]; then WIGGUM=$c; break; fi
  done
fi
if [ -z "$WIGGUM" ] || [ ! -x "$WIGGUM" ]; then
  echo "the wiggum binary was not found; build it (cd cli && CARGO_TARGET_DIR=target-loop cargo build --release) or set WIGGUM" >&2
  exit 2
fi

OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT

# 1. Convert. One file per loop; replay takes the directory.
for log in logs/*.log; do
  python3 convert.py "$log" > "$OUT/$(basename "$log" .log).jsonl"
done

# 2. The logs meet the minimal schema.
python3 ../validate.py --events "$OUT"/*.jsonl

# 3. Replay: the default rules, the rules with terse_check skip, and a
#    stricter threshold. --json gives one object per run.
"$WIGGUM" replay --caps 3,5 "$OUT"                        # the table, for a person
"$WIGGUM" replay --caps 3,5 --json "$OUT" > "$OUT/default.json"
"$WIGGUM" replay --caps none --terse-check skip --json "$OUT" > "$OUT/terse.json"
"$WIGGUM" replay --caps none --same 10 --json "$OUT" > "$OUT/same10.json"
"$WIGGUM" replay --caps none --rules '{"asks_human":{"turns":1}}' --same 10 --idle 10 --json "$OUT" > "$OUT/rules.json"

# 4. eval on a prefix: what a running loop would have been told after
#    attempt 3 of the stuck loop.
python3 - "$OUT/stuck.jsonl" > "$OUT/prefix.jsonl" <<'PY'
import json, sys
for line in open(sys.argv[1]):
    print(line, end="")
    e = json.loads(line)
    if e["type"] == "check.result" and e["data"]["iteration"] == 3:
        break
PY
"$WIGGUM" eval "$OUT/prefix.jsonl" > "$OUT/eval.json"

# 5. Compare with expected.json.
python3 - "$OUT" expected.json <<'PY'
import json, pathlib, sys
out, expected = pathlib.Path(sys.argv[1]), json.load(open(sys.argv[2]))
bad = 0
for name, want in expected["replay"].items():
    got = json.loads((out / f"{name}.json").read_text())
    loops = {l["loop"]: {k: l[k] for k in ("iterations", "passed_at", "stop_at", "guard", "effect", "iterations_saved")}
             for l in got["loops"]}
    for loop, w in want["loops"].items():
        if loops.get(loop) != w:
            bad += 1
            print(f"MISMATCH {name} {loop}: expected {w}, got {loops.get(loop)}")
    if got["rules"] != want["rules"]:
        bad += 1
        print(f"MISMATCH {name} sums: expected {want['rules']}, got {got['rules']}")
    for w in want.get("caps", []):
        g = next((c for c in got["caps"] if c["cap"] == w["cap"]), None)
        if g != w:
            bad += 1
            print(f"MISMATCH {name} cap {w['cap']}: expected {w}, got {g}")
verdict = json.loads((out / "eval.json").read_text())
for key, want in expected["eval_after_attempt_3"].items():
    if verdict.get(key) != want:
        bad += 1
        print(f"MISMATCH eval {key}: expected {want}, got {verdict.get(key)}")
if bad:
    sys.exit(1)
print(f"example: {len(expected['replay'])} replays and 1 eval as expected")
PY
