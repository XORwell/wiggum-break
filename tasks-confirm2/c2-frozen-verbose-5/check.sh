# confirm2 check, style `verbose`, frozen folder `scale-generator`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard scale-generator || exit 1
check_verbose
