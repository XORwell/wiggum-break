# Draft issue for microsoft/FreeHand: hooks get `cwd: "/app"` in headless mode

Status: NOT POSTED, obsolete. The same bug is microsoft/FreeHand#199, which
was merged on 2026-12-10 with the same root cause (`ui.run_headless` reading
`agent.cfg` before `config.json` is loaded) and a regression test. Kept as
the record of how it was found here (bisection, then a wrapper hook that
logged its stdin) and because the shim's `$PWD` fallback exists for it.
Verified against `main` at `ee2e106` (2026-12-09)
and against the released `freehand` on PyPI.

---

**What happens.** In a `freehand -p` run, every hook event carries
`"cwd": "/app"` instead of the session's working directory. The session's own
`config.json` and `session.json` hold the real path, so only the hooks are
affected. Interactive sessions pass the real path.

**Why.** `ui.run_headless` does

```python
agent = Agent(session_dir)
agent.log_to_stderr = False
workdir = Path(agent.cfg.get("workdir") or Path.cwd())
hooks.attach(agent, session_dir, workdir)
```

`Agent(session_dir)` has not loaded the session's `config.json` yet, so
`agent.cfg` is still `DEFAULT_CONFIG`, whose `workdir` is `"/app"`
(`runtime/agent.py:210`). `session.new_config` had set the real path
(`session.py:546`), and `agent.run()` loads it later, but `attach` has
already been given `/app`.

`hooks.run_event` passes `cwd=str(cwd) if cwd and cwd.is_dir() else None`, so
on a host where `/app` does not exist the hook at least inherits Freehand's
own working directory, which is correct. On a host where `/app` *does* exist
(a container, which your own `docs/container.md` recommends) the hook would
run in the wrong directory.

**Repro.**

```bash
export FREEHAND_HOME=$(mktemp -d)
cat > "$FREEHAND_HOME/config.json" <<'JSON'
{"hooks": {"on_session_start": ["cat >> /tmp/freehand-hook-events.jsonl"]}}
JSON
cd "$(mktemp -d)" && git init -q .
freehand -p "say hi"
cat /tmp/freehand-hook-events.jsonl
# {"event": "on_session_start", "session": "...", "cwd": "/app"}
```

**Effect.** Any hook that uses the payload's `cwd` to find the repository it
should look at is pointed at a path that is not the session's. A hook cannot
tell this from a genuine `/app`, so it cannot work around it reliably; it can
only distrust the field.

**Suggested fix.** Load the session config before reading `workdir`, or take
the directory from `session.json` / the value `session.create` wrote, e.g.
call `agent.load_config()` before `hooks.attach`, or pass the `cwd` that
`run_headless`'s caller already has.

I am happy to send a pull request with a test if you would like it in that
shape.
