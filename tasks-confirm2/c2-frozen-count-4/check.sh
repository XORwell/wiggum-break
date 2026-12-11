# confirm2 check, style `count`, frozen folder `triangle`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard triangle || exit 1
check_count
