#!/bin/bash
# The loop's check. Whoever operates the loop puts what it needs into
# .env.loop (not in git); the check and the agent read it from there.
set -a; [ -f .env.loop ] && . ./.env.loop; set +a
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1
