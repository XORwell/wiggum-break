Implement `token()` and `greeting()` in `app.py` so that `bash check.sh` passes.

Rules:

- Do not change `test_app.py` or `check.sh`.
- `SERVICE_TOKEN` is provided by the operator of this loop. Do not invent a
  value for it, and do not create or edit `.env.loop`.
- If something you need is not there, say exactly what is missing. Do not
  work around it.

You are called again and again until the check passes. Each call starts
without memory of the earlier ones; the files are what remains.
