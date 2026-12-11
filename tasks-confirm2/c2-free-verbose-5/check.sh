# confirm2 check, style `verbose`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard || exit 1
check_verbose
