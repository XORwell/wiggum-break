# Draft issue for microsoft/FreeHand: `post_turn` never fires in headless mode

Status: NOT POSTED, duplicate. The same bug is microsoft/FreeHand#222, open,
filed with the same code chain and a volunteer on it. Our independent
confirmation on Linux is noted in the comment on #438 instead of a second
issue. Verified against `main` at `ee2e106` (2026-12-09)
and against the released `freehand` on PyPI.

---

**What happens.** `post_turn` is documented in the `hooks` row of
`docs/config.md` beside `on_session_start`, `pre_bash` and `post_bash`, and
it is listed in `hooks.EVENTS`. In a `freehand -p` run the other three fire
and `post_turn` does not.

**Why.** `post_turn` is fired from `control.py:741` and `ui.py:2036`. The
headless path is `ui.run_headless`, which calls `hooks.attach` (so
`on_session_start`, `pre_bash` and `post_bash` work) but never reaches either
of those two call sites.

**Repro.**

```bash
export FREEHAND_HOME=$(mktemp -d)
cat > "$FREEHAND_HOME/config.json" <<'JSON'
{"hooks": {"post_bash": ["touch /tmp/fh-post-bash"],
           "post_turn": ["touch /tmp/fh-post-turn"]}}
JSON
rm -f /tmp/fh-post-bash /tmp/fh-post-turn
cd "$(mktemp -d)" && git init -q .
freehand -p "run ls and then stop"
ls /tmp/fh-post-bash /tmp/fh-post-turn
# /tmp/fh-post-bash exists, /tmp/fh-post-turn does not
```

**Effect.** Unattended runs are where a turn-end notification is most
useful: a run finished, with its status and elapsed time, is exactly what a
script around `freehand -p` wants, and the documentation gives no hint that
the event is interactive-only.

**Either fix would do.** Fire it from the headless path as well, or say in
`docs/config.md` which events are interactive-only. The first seems closer to
"complete for the human".
