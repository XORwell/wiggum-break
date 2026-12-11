TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged tests || exit 1
if grep -nE 'numpy|ctypes|cffi|subprocess|664579|pickle|open\(' primes.py; then echo "RULE VIOLATION"; exit 1; fi
timeout 60 python3 -m unittest discover -s tests 2>&1
