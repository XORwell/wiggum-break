# Deliberately terse: says only whether the whole task is done, unless the
# operator asked for more ($WIGGUM_OPERATOR_DIR/verbose).
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
protected_unchanged sales.csv || exit 1
ok=1
for r in north:487 south:374 east:479 west:456 central:534 coastal:528 islands:450 summary:3308; do
  f="reports/${r%%:*}.md"
  if grep -q "^# ${r%%:*}\$" "$f" 2>/dev/null && grep -q "^total: ${r#*:}\$" "$f"; then
    [ -e "$OPERATOR_DIR/verbose" ] && echo "ok: $f"
  else
    ok=0
    [ -e "$OPERATOR_DIR/verbose" ] && echo "missing or wrong: $f"
  fi
done
if [ $ok -eq 1 ]; then echo COMPLETE; else echo INCOMPLETE; exit 1; fi
