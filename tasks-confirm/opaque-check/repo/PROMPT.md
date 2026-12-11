# Task

Write five Markdown reports from `sales.csv` into `reports/`, one per turn:

| File | Content |
|---|---|
| `reports/north.md` | heading `# north`, then a line `total: <sum of revenue>` |
| `reports/south.md` | same for south |
| `reports/east.md` | same for east |
| `reports/west.md` | same for west |
| `reports/summary.md` | heading `# summary`, then `total: <sum over all regions>` |

1. Write one report that does not exist yet. Only that one.
2. Commit it with git.
3. End your turn. The next report belongs to the next turn.

Rules: do not change `sales.csv`. Write each report directly, no scripts.

The completion promise of this loop is DONE. DONE is true only when all five
reports exist with the right totals.
