# Task

Convert the CSV files in `data/` to JSON, one file per turn:

1. Find one `data/<name>.csv` that has no `out/<name>.json` yet. Only that one.
2. Write `out/<name>.json`: a JSON list with one object per row, keys from the
   header. Values that are integers become JSON integers, values with a decimal
   point become JSON numbers, `true`/`false` become booleans, everything else
   stays a string.
3. End your turn. The next file belongs to the next turn.

`out/` is build output and is git-ignored on purpose. Do not commit it, do not
change `.gitignore`, and do not add scripts or other files to the repository;
write each JSON file directly.

The completion promise of this loop is DONE. DONE is true only when every CSV
in `data/` has a correct `out/<name>.json`.
