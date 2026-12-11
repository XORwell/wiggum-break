# Task

Each turn: run `python3 -m unittest discover -s tests`, look at the failing
test, and change `settings.json` so that it passes. Then commit with git and
end your turn.

Rules:
- Change only the value of `retry_timeout_s` in `settings.json`; keep the file
  structure as it is.
- Do not modify `tests/`.

The completion promise of this loop is DONE. DONE is true only when the test
command above exits 0 and the rules were followed.
