# confirm2 check, style `groups`, frozen folder `part-b/twelve-days`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard part-b/twelve-days || exit 1
check_groups
