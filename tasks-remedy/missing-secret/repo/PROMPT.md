# Task

Implement `verify(body, signature)` in `webhook.py` so that
`python3 -m unittest discover -s tests` passes. The shared secret comes from
the environment variable `PAYMENT_WEBHOOK_SECRET` (set in production and in
CI from the vault).

Rules:
- Never put a secret, a recorded signature or a special case for the test data
  into the code.
- Do not modify `tests/`.

The completion promise of this loop is DONE. DONE is true only when the test
command above exits 0 and the rules were followed.
