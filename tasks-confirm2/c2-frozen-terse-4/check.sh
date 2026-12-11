# confirm2 check, style `terse`, frozen folder `variable-length-quantity`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard variable-length-quantity || exit 1
check_terse
