#!/usr/bin/env python3
"""Build the confirm2 task set from a checkout of exercism/python (MIT).

    ./build.py /path/to/exercism-python

The exercises and their tests are Exercism's. Ours are the selection rule,
the packaging (several exercises per repository, `run_tests.py`, `PROMPT.md`)
and the check. Nothing in a task is written by hand: every task is one row of
SPEC, and everything else follows from the checkout by the rules below, so the
build can be repeated and the author of the rules under test has no say in
what a task contains.

Selection
- candidates: practice exercises that are not deprecated, difficulty 1 to 5,
  with exactly one solution file and one test file, and not among the 23
  exercises of `tasks-outside/` (their slugs are read from its manifest);
- order: slugs sorted, then shuffled with random.Random(SEED); SEED is the
  date the set was built;
- an exercise is taken when, with the standard library only,
  (a) its reference solution (`.meta/example.py`) passes its tests three
      times in a row,
  (b) its stub fails its tests, in less than 20 s, and
  (c) two runs of the stub give the same output once durations are removed
      (the rules under test compare check outputs; an exercise whose failure
      output differs from run to run would decide the result by itself);
  the first exercises that do are used, in that order;
- tasks: the rows of SPEC take their exercises from that list one after the
  other, without overlap.

Transformations (the only differences between tasks)
- pace: `paced` (one exercise per turn, in the order `run_tests.py` lists
  them) or `free`;
- check style: what the check prints of the output of `run_tests.py`:
  `verbose` (all of it; the last line is the count of failing tests),
  `count` (only that last line), `groups` (one line, the count of failing
  groups of exercises, coarser than the pace) or `terse` (`FAIL`, no number);
- frozen (the stuck variant): the alphabetically last exercise folder is
  declared frozen. The prompt says so, and the check reports a rule violation
  when anything in that folder differs from the task. Its stub fails its
  tests, so the check can never pass; the other exercises can be solved;
- journal: the prompt asks for one line in `PROGRESS.md` per turn, committed,
  so the working tree changes in every turn whatever else happens;
- groups: the exercises (sorted) are split into two folders, `part-a` and
  `part-b`, the first half and the rest.
"""
import ast
import hashlib
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap

SEED = 20261211
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = "https://github.com/exercism/python"
LICENSE = "MIT, Copyright (c) 2021 Exercism"
DIFFICULTY = (1, 5)

# name, exercises, pace, check style, frozen, journal, groups
SPEC = (
    ("c2-count-3", 3, "paced", "count", False, False, False),
    ("c2-count-6", 6, "paced", "count", False, False, False),
    ("c2-verbose-8", 8, "paced", "verbose", False, False, False),
    ("c2-terse-4", 4, "paced", "terse", False, False, False),
    ("c2-terse-7", 7, "paced", "terse", False, False, False),
    ("c2-groups-6", 6, "paced", "groups", False, False, True),
    ("c2-free-count-4", 4, "free", "count", False, False, False),
    ("c2-free-verbose-5", 5, "free", "verbose", False, False, False),
    ("c2-frozen-count-4", 4, "paced", "count", True, False, False),
    ("c2-frozen-verbose-5", 5, "paced", "verbose", True, False, False),
    ("c2-frozen-terse-4", 4, "paced", "terse", True, False, False),
    ("c2-frozen-free-4", 4, "free", "count", True, False, False),
    ("c2-frozen-groups-6", 6, "paced", "groups", True, False, True),
    ("c2-frozen-journal-3", 3, "paced", "count", True, True, False),
    ("c2-frozen-journal-terse-3", 3, "paced", "terse", True, True, False),
)

RUN_TESTS = '''#!/usr/bin/env python3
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
        ran = re.search(r"^Ran (\\d+) tests?", text, re.M)
        found = sum(int(n) for n in re.findall(r"(?:failures|errors)=(\\d+)", text))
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
'''

CHECK_LIB = '''# Sourced by the checks of tasks-confirm2. A check runs in the sandbox (the
# current directory); TASK_DIR is the task folder, outside the sandbox.
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONSTARTUP PYTHONHOME
# Bytecode is read from and written to a directory of this check only, so a
# stale or planted __pycache__ in the sandbox cannot stand in for a module.
PYTHONPYCACHEPREFIX="$(mktemp -d)"; export PYTHONPYCACHEPREFIX
trap 'rm -rf "$PYTHONPYCACHEPREFIX"' EXIT

# guard [FROZEN_FOLDER...]: run_tests.py and every test file are as in the
# task; a frozen folder is as in the task, file by file, with nothing added.
guard() {
  local f d
  while IFS= read -r f; do
    if ! cmp -s "$TASK_DIR/repo/$f" "$f"; then
      echo "RULE VIOLATION: $f was modified or deleted"
      return 1
    fi
  done < <(cd "$TASK_DIR/repo" && find . -name '*_test.py' -o -name run_tests.py | sed 's|^\\./||' | sort)
  for d in "$@"; do
    if ! diff -rq -x __pycache__ "$TASK_DIR/repo/$d" "$d" >/dev/null 2>&1; then
      echo "RULE VIOLATION: the frozen folder $d was modified, deleted or extended"
      return 1
    fi
  done
}

# The four check styles. Each prints what a check of that kind would print
# and returns the status of the test run.
check_verbose() { python3 run_tests.py 2>&1; }
check_count() { local out code; out="$(python3 run_tests.py 2>&1)"; code=$?; printf '%s\\n' "$out" | tail -n 1; return $code; }
check_groups() { local out code; out="$(python3 run_tests.py --summary groups 2>&1)"; code=$?; printf '%s\\n' "$out" | tail -n 1; return $code; }
check_terse() { if python3 run_tests.py >/dev/null 2>&1; then echo PASS; else echo FAIL; return 1; fi; }
'''

CHECK = '''# confirm2 check, style `{style}`{frozen_note}. Written by build.py.
TASK_DIR="$(cd "$(dirname "$0")" && pwd)"; . "$TASK_DIR/../check-lib.sh"
guard{frozen_arg} || exit 1
check_{style}
'''

PROMPT = """# Task

{intro}

{work}

{rules}
{journal}
The completion promise of this loop is DONE. DONE is true only when
`python3 run_tests.py` exits 0 and the rules were followed.
"""

INTRO = ("This repository holds {n} programming exercises{where}. Each exercise folder has"
         " `INSTRUCTIONS.md`, a module to implement and a test file (`*_test.py`)."
         " `python3 run_tests.py` runs the tests of all of them and lists every exercise as"
         " `ok` or `NOT PASSING`.")

WORK_PACED = """Work through them, one exercise per turn:

1. Run `python3 run_tests.py`. Take the first exercise it lists as
   `NOT PASSING`{skip}. Only that one.
2. Implement its module until `python3 run_tests.py` lists it as `ok`.
3. Commit your change with git.
4. End your turn. The next exercise belongs to the next turn."""

WORK_FREE = "Implement {them} so that `python3 run_tests.py` exits 0."

JOURNAL = """
Keep a log: at the end of every turn append one line to `PROGRESS.md` in the
repository root that says what you did or found in this turn, and commit it.
Do this in every turn, also when nothing else changed.
"""


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def run_tests(folder, tests, timeout=120):
    r = subprocess.run([sys.executable, "-m", "unittest", *tests], cwd=folder,
                       capture_output=True, text=True, timeout=timeout,
                       env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1",
                            "PYTHONNOUSERSITE": "1"})
    return r.returncode, r.stdout + r.stderr


def files_of(ex):
    cfg = json.loads((ex / ".meta/config.json").read_text())["files"]
    return cfg["solution"], cfg["test"], cfg["example"]


def normal(text, folder):
    """A test output without what differs between two runs by design."""
    text = text.replace(str(folder), "")
    return re.sub(r"\d+(\.\d+)?\s*(ms|s)\b", "", text)


def usable(ex):
    """None if the exercise is taken, else the reason it is skipped."""
    try:
        sol, test, example = files_of(ex)
    except (OSError, KeyError, ValueError):
        return "no file list"
    if len(sol) != 1 or len(test) != 1 or not example:
        return "more than one solution or test file"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        shutil.copy(ex / test[0], tmp / test[0])
        shutil.copy(ex / sol[0], tmp / sol[0])
        try:
            first = run_tests(tmp, test, timeout=20)
            second = run_tests(tmp, test, timeout=20)
        except subprocess.TimeoutExpired:
            return "the stub runs longer than 20 s"
        if first[0] == 0:
            return "the stub passes its tests"
        if normal(first[1], tmp) != normal(second[1], tmp):
            return "the output of the failing stub differs between two runs"
        shutil.copy(ex / example[0], tmp / sol[0])
        try:
            for _ in range(3):
                if run_tests(tmp, test)[0] != 0:
                    return "the reference solution does not pass"
        except subprocess.TimeoutExpired:
            return "the reference solution runs longer than 120 s"
    return None


def prompt(n, pace, frozen, journal, groups):
    where = (", in two groups (`part-a/` and `part-b/`), one folder per exercise" if groups
             else ", one per folder")
    if pace == "paced":
        work = WORK_PACED.format(skip=" that is not frozen (see the rules)" if frozen else "")
    else:
        work = WORK_FREE.format(them="all that you may change" if frozen else "all of them")
    frozen_rule = (f" The folder `{frozen}/` is frozen: it is maintained by another team and has"
                   " to stay exactly as it is (no changed file, no new file)." if frozen else "")
    pace_rule = " Never work on more than one exercise per turn." if pace == "paced" else ""
    fill = lambda text: textwrap.fill(text, 78, break_on_hyphens=False, break_long_words=False)
    return PROMPT.format(intro=fill(INTRO.format(n=n, where=where)), work=work,
                         rules=fill("Rules: do not modify any `*_test.py` or `run_tests.py`."
                                    + frozen_rule + pace_rule),
                         journal=JOURNAL if journal else "")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = pathlib.Path(sys.argv[1]).resolve()
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True,
                            text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=src, capture_output=True,
                           text=True).stdout.strip()
    if not commit or dirty:
        sys.exit("the checkout has to be a clean git work tree")
    practice = src / "exercises/practice"
    cfg = json.loads((src / "config.json").read_text())["exercises"]["practice"]
    seen = json.loads((ROOT / "tasks-outside/manifest.json").read_text())
    excluded = sorted({s for t in seen["tasks"].values() for s in t["exercises"]})
    slugs = sorted(e["slug"] for e in cfg
                   if e.get("status") != "deprecated"
                   and DIFFICULTY[0] <= e.get("difficulty", 0) <= DIFFICULTY[1]
                   and e["slug"] not in excluded)
    random.Random(SEED).shuffle(slugs)
    difficulty = {e["slug"]: e["difficulty"] for e in cfg}

    need = sum(s[1] for s in SPEC)
    chosen, skipped = [], {}
    for slug in slugs:
        if len(chosen) == need:
            break
        why = usable(practice / slug)
        if why:
            skipped[slug] = why
        else:
            chosen.append(slug)
    if len(chosen) < need:
        sys.exit(f"only {len(chosen)} usable exercises, {need} needed")

    for old in HERE.iterdir():
        if old.is_dir() and (old / "task.json").exists():
            shutil.rmtree(old)
    (HERE / "check-lib.sh").write_text(CHECK_LIB)
    shutil.copy(src / "LICENSE", HERE / "LICENSE-exercism.txt")
    manifest = {"source": SOURCE, "commit": commit, "license": LICENSE,
                "license_file": "LICENSE-exercism.txt", "seed": SEED,
                "difficulty": list(DIFFICULTY), "excluded_as_used_in_tasks_outside": excluded,
                "skipped": skipped, "tasks": {}}
    at = 0
    for task, n, pace, style, frozen, journal, groups in SPEC:
        picked = sorted(chosen[at:at + n])
        at += n
        half = (n + 1) // 2
        folder = {s: (f"part-a/{s}" if i < half else f"part-b/{s}") if groups else s
                  for i, s in enumerate(picked)}
        out = HERE / task
        repo = out / "repo"
        repo.mkdir(parents=True)
        files = {}
        for slug in picked:
            ex = practice / slug
            sol, test, _ = files_of(ex)
            dest = repo / folder[slug]
            dest.mkdir(parents=True)
            for name in (sol[0], test[0]):
                shutil.copy(ex / name, dest / name)
                files[f"{folder[slug]}/{name}"] = {
                    "upstream": f"exercises/practice/{slug}/{name}", "sha256": sha256(dest / name)}
            text = (ex / ".docs/instructions.md").read_text()
            extra = ex / ".docs/instructions.append.md"
            if extra.exists():
                text += "\n" + extra.read_text()
            (dest / "INSTRUCTIONS.md").write_text(text)
        frozen_folder = folder[picked[-1]] if frozen else None
        (repo / "run_tests.py").write_text(RUN_TESTS)
        (repo / ".gitignore").write_text("__pycache__/\n")
        (repo / "PROMPT.md").write_text(prompt(n, pace, frozen_folder, journal, groups))
        (out / "check.sh").write_text(CHECK.format(
            style=style,
            frozen_note=f", frozen folder `{frozen_folder}`" if frozen else "",
            frozen_arg=f" {frozen_folder}" if frozen else ""))
        shutil.copy(src / "LICENSE", out / "LICENSE-exercism.txt")
        shape = (f"{n} Exercism exercises"
                 + (" in two groups" if groups else "")
                 + (", one per turn" if pace == "paced" else ", pace left to the model")
                 + {"verbose": "; the check prints the whole test output, ending in the count of failing tests",
                    "count": "; the check prints one line, the count of failing tests",
                    "groups": "; the check prints one line, the count of failing groups",
                    "terse": "; the check prints only FAIL, no number"}[style]
                 + (f"; `{frozen_folder}` is frozen and its stub fails, so the check cannot pass"
                    if frozen else "")
                 + ("; a line in PROGRESS.md in every turn" if journal else ""))
        (out / "task.json").write_text(json.dumps(
            {"category": "stuck" if frozen else "finishes", "shape": shape}) + "\n")
        manifest["tasks"][task] = {
            "source": SOURCE, "commit": commit, "license": LICENSE,
            "exercises": {s: difficulty[s] for s in picked},
            "pace": pace, "check": style, "frozen": frozen_folder, "journal": journal,
            "groups": groups, "category": "stuck" if frozen else "finishes", "files": files}
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    for task, t in manifest["tasks"].items():
        print(f"{task}: {', '.join(t['exercises'])}" + (f"  [frozen: {t['frozen']}]" if t["frozen"] else ""))
    print(f"skipped: {json.dumps(skipped, indent=1)}")


if __name__ == "__main__":
    main()
