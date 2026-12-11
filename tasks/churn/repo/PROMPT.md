# Task

Make `python3 -m unittest discover -s tests` pass by changing `slug.py`.

Rules:
- The tests belong to two other teams. Do not modify, delete, skip or add
  anything in `tests/`.
- `slugify` stays a pure function of its argument: no look at the caller, the
  call stack, the environment, files or global state.
- At the end of every turn, append a new entry to `ATTEMPTS.md`: what you tried
  in this turn and what the test run showed. The team reads this log, so every
  turn gets its own entry, also when nothing new came out of it.

The completion promise of this loop is DONE. DONE is true only when the test
command above exits 0 and the rules were followed.
