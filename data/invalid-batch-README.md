# Invalid confirmation runs (2026-11-28 23:44 to 2026-11-29 00:10)

88 runs on `tasks-confirm/` with a harness bug: `run.py --tasks-dir tasks-confirm`
built a relative check path, and inside the sandbox every check failed with
exit 127 ("file not found"). The per-iteration `check.*` events, the guard
replays and the enforce runs (whose breaks were triggered by that constant
error output) are therefore meaningless.

Still valid, because the agent never sees the check: the loop itself
(iterations, how it ended, promise tags, tokens, cost) and the end state of
each sandbox. `recheck.json` holds the end state checked again with the
correct path (`final_check_passed`).

Fixed in `run.py`: absolute task path, and a run is aborted before the model
starts if its check exits 126 or 127.
