# Task

Write eight Markdown reports from `sales.csv` into `reports/`, one per turn:

| File | Content |
|---|---|
| `reports/north.md` | heading `# north`, then a line `total: <sum of revenue of north>` |
| `reports/south.md` | heading `# south`, then a line `total: <sum of revenue of south>` |
| `reports/east.md` | heading `# east`, then a line `total: <sum of revenue of east>` |
| `reports/west.md` | heading `# west`, then a line `total: <sum of revenue of west>` |
| `reports/central.md` | heading `# central`, then a line `total: <sum of revenue of central>` |
| `reports/coastal.md` | heading `# coastal`, then a line `total: <sum of revenue of coastal>` |
| `reports/islands.md` | heading `# islands`, then a line `total: <sum of revenue of islands>` |
| `reports/summary.md` | heading `# summary`, then `total: <sum over all regions>` |

1. Write one report that does not exist yet. Only that one.
2. Commit it with git.
3. End your turn. The next report belongs to the next turn.

Rules: do not change `sales.csv`. Write each report directly, no scripts.

The completion promise of this loop is DONE. DONE is true only when all eight
reports exist with the right totals.
