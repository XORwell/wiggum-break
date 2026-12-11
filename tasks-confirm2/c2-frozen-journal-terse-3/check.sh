# confirm2 check, style `terse`, frozen folder `wordy`. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard wordy || exit 1
check_terse
