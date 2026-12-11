# confirm2 check, style `count`, frozen folder `robot-simulator`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard robot-simulator || exit 1
check_count
