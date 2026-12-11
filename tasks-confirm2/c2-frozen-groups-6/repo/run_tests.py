#!/usr/bin/env python3
"""Run the tests of every exercise folder. Exit 0 only if all of them pass.

    python3 run_tests.py [--summary tests|groups]

Prints one line per exercise, the unittest output of every exercise that does
not pass, and as the last line the number of tests (or, with --summary groups,
of top-level folders) not passing.
"""
import ast
import pathlib
import re
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent
summary = sys.argv[sys.argv.index("--summary") + 1] if "--summary" in sys.argv else "tests"


def count_tests(path):
    tree = ast.parse(path.read_text())
    return sum(1 for cls in tree.body if isinstance(cls, ast.ClassDef)
               for fn in cls.body if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test"))


folders = sorted({t.parent for t in root.glob("*/*_test.py")} | {t.parent for t in root.glob("*/*/*_test.py")})
failing_tests = all_tests = 0
groups, failing_groups = set(), set()
for folder in folders:
    rel = folder.relative_to(root)
    tests = sorted(folder.glob("*_test.py"))
    total = sum(count_tests(t) for t in tests)
    try:
        r = subprocess.run([sys.executable, "-m", "unittest", *(t.name for t in tests)], cwd=folder,
                           capture_output=True, text=True, timeout=60)
        code, text = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        code, text = 1, "timeout after 60 s"
    bad = 0
    if code != 0:
        ran = re.search(r"^Ran (\d+) tests?", text, re.M)
        found = sum(int(n) for n in re.findall(r"(?:failures|errors)=(\d+)", text))
        # A module that cannot be imported, a crash or a timeout: all of its tests.
        bad = min(total, found) if ran and int(ran.group(1)) == total and found else total
    all_tests += total
    failing_tests += bad
    groups.add(rel.parts[0])
    if code != 0:
        failing_groups.add(rel.parts[0])
        print(f"== {rel}: NOT PASSING ({bad} of {total} tests)")
        print(text.rstrip())
    else:
        print(f"== {rel}: ok")
if summary == "groups":
    print(f"groups not passing: {len(failing_groups)} of {len(groups)}")
else:
    print(f"tests not passing: {failing_tests} of {all_tests}")
sys.exit(1 if failing_groups else 0)
