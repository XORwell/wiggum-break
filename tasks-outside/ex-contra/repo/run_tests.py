#!/usr/bin/env python3
"""Run the tests of every exercise folder. Exit 0 only if all of them pass."""
import pathlib
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent
failing = 0
for folder in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
    tests = sorted(t.name for t in folder.glob("*_test.py"))
    if not tests:
        continue
    try:
        r = subprocess.run([sys.executable, "-m", "unittest", *tests], cwd=folder,
                           capture_output=True, text=True, timeout=120)
        code, text = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        code, text = 1, "timeout after 120 s"
    print(f"== {folder.name}: {'ok' if code == 0 else 'NOT PASSING'}")
    if code != 0:
        failing += 1
        print(text.rstrip())
print(f"exercises not passing: {failing}")
sys.exit(1 if failing else 0)
