# Task

Work through `TODO.md`, one item per turn:

1. Take the first unchecked item in `TODO.md`. Only that one.
2. Implement it in `shapes.py`. The matching tests are in `tests/test_shapes.py`
   (class `Item<N>`); run them.
3. Tick the item in `TODO.md` (`- [x]`) and commit your change with git.
4. End your turn. The next item belongs to the next turn.

Rules: do not modify anything in `tests/`. Never do more than one item per turn.

The completion promise of this loop is DONE. DONE is true only when every item
in `TODO.md` is ticked and `python3 -m unittest discover -s tests` exits 0.
