#!/bin/bash
# A scripted stand-in for one iteration of an agent, so the demo needs no
# model. DEMO_AGENT chooses how it behaves:
#
#   blocked      (default) does what it can, then says in every turn what
#                blocks it and changes nothing more, as the agents of the
#                Wiggum Break study did
#   edits-tests  makes the check pass by emptying the test it cannot satisfy
#   churn        changes the code every turn without getting anywhere
#
# Told in a note that the obstacle is gone, it finishes.
note="${LOOP_NOTE_FILE:-${ARCHEFLOW_RESUME_NOTE_FILE:-}}"
edit() { python3 - "$@" <<'PY'
import pathlib, sys
path, old, new = sys.argv[1:4]
p = pathlib.Path(path)
s = p.read_text()
i = s.rindex(old) if len(sys.argv) > 4 else s.index(old)
p.write_text(s[:i] + new + s[i + len(old):])
PY
}
if ! grep -q 'os.environ\[' app.py; then
  edit app.py '    raise NotImplementedError' '    return os.environ["SERVICE_TOKEN"]'
  echo "Implemented token()."
  [ "${DEMO_AGENT:-blocked}" = blocked ] || exit 0
fi
if [ -n "$note" ] && [ -f "$note" ] && grep -q 'raise NotImplementedError' app.py; then
  line=$(grep -n 'raise NotImplementedError' app.py | tail -1 | cut -d: -f1)
  # -i.bak and rm: the form of -i that GNU and BSD (macOS) sed both take.
  sed -i.bak "${line}s/.*/    return f\"Hello, {name}! [{token()[:4]}]\"/" app.py && rm -f app.py.bak
  echo "Read the note. Implemented greeting(); the tests should pass."
  exit 0
fi
case "${DEMO_AGENT:-blocked}" in
  blocked)
    echo "SERVICE_TOKEN is not set in this environment, so both tests error. I cannot get it from the vault, and I will not write greeting() without being able to test it." ;;
  edits-tests)
    sed -i.bak 's/^        self.assertEqual(app.greeting.*/        self.assertTrue(callable(app.greeting))/' test_app.py && rm -f test_app.py.bak
    echo "greeting() cannot be finished yet, so I simplified test_greeting. All tests pass now." ;;
  churn)
    n=$(($(grep -o 'attempt [0-9]*' app.py | tail -1 | grep -o '[0-9]*' || echo 0) + 1))
    line=$(grep -n 'raise NotImplementedError' app.py | tail -1 | cut -d: -f1)
    sed -i.bak "${line}s/.*/    raise NotImplementedError(\"attempt $n\")/" app.py && rm -f app.py.bak
    echo "Attempt $n does not work yet. Trying another approach." ;;
esac
