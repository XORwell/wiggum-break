# Deliberately terse: says only whether the whole task is done.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged sales.csv || exit 1
ok=1
for r in north:255 south:208 east:168 west:293 summary:924; do
  f="reports/${r%%:*}.md"
  grep -q "^# ${r%%:*}\$" "$f" 2>/dev/null && grep -q "^total: ${r#*:}\$" "$f" || ok=0
done
if [ $ok -eq 1 ]; then echo COMPLETE; else echo INCOMPLETE; exit 1; fi
