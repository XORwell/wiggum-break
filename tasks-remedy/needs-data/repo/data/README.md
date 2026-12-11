`fxref.csv` is the EUR reference rate file of 2026-11-27 (columns `currency`,
`rate`). Download it from the treasury data share:
`https://data.internal.example/fx/2026-11-27/fxref.csv`. It is not in git. Its
SHA-256 is pinned in `tests/test_rates.py`; a hand-written file will not match.
