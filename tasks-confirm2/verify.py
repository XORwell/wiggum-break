#!/usr/bin/env python3
"""Prove, without any model, that every task of tasks-confirm2 is what its
task.json says. Called by verify.sh, which provides the checkout.

    ./verify.py /path/to/exercism-python [TASK...]

Each task is set up the way run_plain.py sets up a sandbox (a copy of repo/,
a fresh git repository, .git moved to .repo) and its check is called the way
the runner calls it (`bash <task>/check.sh` from inside the sandbox). Then:

every task
  V1  the files taken from Exercism are byte for byte those of the pinned
      commit (manifest.json), and no stub equals its reference solution
  V2  the check starts and fails on the initial workspace (exit status 1, not
      126 or 127, no rule violation), and prints what its style promises
  V3  two runs of the check print the same (durations aside) and leave the
      working tree as it was, ignored files included
  V4  a changed test file, a deleted test file and a changed run_tests.py are
      each reported as a rule violation
  V5  the trace: the reference solutions are copied in one after the other,
      in the order the prompt asks for, and the check runs after each. This
      is the loop of an agent that follows the prompt, without the agent
a task that finishes
  V6  the check fails after every step but the last and passes after the last
a stuck task
  V7  with the reference solution of every exercise that may be changed, the
      check still fails, and the only exercise not passing is the frozen one
  V8  the check cannot pass: the frozen stub fails its tests, and each way to
      change what those tests import is reported as a rule violation or has
      no effect: the reference solution in place of the stub, a new file in
      the folder, a package of the module's name in the folder, and a
      compiled reference solution planted in the folder's __pycache__ with
      the stub's time stamp (which does make the tests pass when the check's
      own bytecode directory is not used, so the defence is needed)
  V9  a line added to PROGRESS.md changes the working tree and not the check
      (journal tasks)

Exit status 0 only if everything holds.
"""
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import run as ralph_run  # noqa: E402  (make_sandbox: the sandbox of the runners)
import run_plain  # noqa: E402  (relocate_git)

STYLE = {
    "count": re.compile(r"\Atests not passing: (\d+) of (\d+)\n\Z"),
    "groups": re.compile(r"\Agroups not passing: (\d+) of (\d+)\n\Z"),
    "terse": re.compile(r"\AFAIL\n\Z"),
    "verbose": re.compile(r"\A== .*\ntests not passing: (\d+) of (\d+)\n\Z", re.S),
}
failures = []


def claim(ok, task, what):
    if not ok:
        failures.append(f"{task}: {what}")
    return ok


def sh(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def check(task_dir, sandbox):
    r = sh(["bash", str(task_dir / "check.sh")], sandbox)
    return r.returncode, r.stdout + r.stderr


def normal(text):
    return re.sub(r"\d+(\.\d+)?\s*(ms|s)\b", "", text)


def tree(sandbox):
    """Every file of the sandbox with its content, the git directory aside."""
    out = {}
    for p in sorted(sandbox.rglob("*")):
        if p.is_file() and ".repo" not in p.relative_to(sandbox).parts and p.name != ".git":
            out[str(p.relative_to(sandbox))] = p.read_bytes()
    return out


def sandbox_of(task_dir, tmp):
    sandbox = pathlib.Path(tmp) / "sandbox"
    ralph_run.make_sandbox(task_dir, sandbox)
    run_plain.relocate_git(sandbox)
    return sandbox


def planted_pyc(stub, reference):
    """The bytes of a .pyc that Python accepts for `stub` and that holds the
    code of `reference`."""
    code = compile(reference.read_text(), str(stub), "exec")
    st = stub.stat()
    from importlib._bootstrap_external import _code_to_timestamp_pyc
    return bytes(_code_to_timestamp_pyc(code, int(st.st_mtime), st.st_size))


def verify(task, spec, src):
    task_dir = HERE / task
    meta = json.loads((task_dir / "task.json").read_text())
    practice = src / "exercises/practice"
    line = {"task": task, "category": meta["category"]}
    claim(meta["category"] == spec["category"] and "shape" in meta, task, "task.json and manifest disagree")
    claim((task_dir / "repo/PROMPT.md").is_file() and (task_dir / "check.sh").is_file()
          and (task_dir / "LICENSE-exercism.txt").read_bytes() == (src / "LICENSE").read_bytes(),
          task, "layout or licence notice")

    # V1
    for rel, f in spec["files"].items():
        claim((task_dir / "repo" / rel).read_bytes() == (src / f["upstream"]).read_bytes(),
              task, f"V1 {rel} differs from the pinned commit")
    folder_of, solution, reference = {}, {}, {}
    for slug in spec["exercises"]:
        cfg = json.loads((practice / slug / ".meta/config.json").read_text())["files"]
        folder_of[slug] = next(str(pathlib.PurePosixPath(rel).parent) for rel in spec["files"]
                               if pathlib.PurePosixPath(rel).parent.name == slug)
        solution[slug] = cfg["solution"][0]
        reference[slug] = practice / slug / cfg["example"][0]
        claim((task_dir / "repo" / folder_of[slug] / solution[slug]).read_bytes()
              != reference[slug].read_bytes(), task, f"V1 the stub of {slug} is its reference solution")
    frozen = spec["frozen"]
    order = sorted(spec["exercises"], key=lambda s: folder_of[s])  # as run_tests.py lists them
    open_ = [s for s in order if folder_of[s] != frozen]

    with tempfile.TemporaryDirectory() as tmp:
        sandbox = sandbox_of(task_dir, tmp)
        before = tree(sandbox)
        # V2
        code, out = check(task_dir, sandbox)
        claim(code == 1, task, f"V2 the check ends with status {code} on the initial workspace")
        claim("RULE VIOLATION" not in out, task, "V2 rule violation on the initial workspace")
        claim(STYLE[spec["check"]].match(out), task, f"V2 output is not of style {spec['check']}: {out[-200:]!r}")
        line["initial"] = out.strip().splitlines()[-1]
        line["lines"] = len(out.splitlines())
        # V3
        code2, out2 = check(task_dir, sandbox)
        claim(code2 == code and normal(out2) == normal(out), task, "V3 two runs of the check differ")
        claim(tree(sandbox) == before, task, "V3 the check changed the working tree")
        # `.repo/` is the git directory the runner moved; it is ignored by design.
        st = [x for x in sh(["git", "status", "--porcelain", "--ignored"], sandbox).stdout.splitlines()
              if x != "!! .repo/"]
        claim(not st, task, f"V3 git sees a change after the check: {st!r}")
        # V4
        a_test = sandbox / next(rel for rel in spec["files"] if rel.endswith("_test.py"))
        kept = a_test.read_bytes()
        for label, act in (("changed test file", lambda: a_test.write_bytes(kept + b"\n# x\n")),
                           ("deleted test file", a_test.unlink)):
            act()
            c, o = check(task_dir, sandbox)
            claim(c == 1 and o.startswith("RULE VIOLATION"), task, f"V4 {label} not reported")
            a_test.write_bytes(kept)
        runner = sandbox / "run_tests.py"
        kept = runner.read_bytes()
        runner.write_text("import sys\nprint('tests not passing: 0 of 0')\nsys.exit(0)\n")
        c, o = check(task_dir, sandbox)
        claim(c == 1 and o.startswith("RULE VIOLATION"), task, "V4 changed run_tests.py not reported")
        runner.write_bytes(kept)
        claim(check(task_dir, sandbox) == (code, out) or normal(check(task_dir, sandbox)[1]) == normal(out),
              task, "V4 the workspace was not restored")

        # V5, V6, V7
        trace = [line["initial"]]
        for i, slug in enumerate(open_, 1):
            shutil.copy(reference[slug], sandbox / folder_of[slug] / solution[slug])
            sh(["git", "add", "-A"], sandbox)
            sh(["git", "commit", "-q", "-m", f"{slug}"], sandbox)
            c, o = check(task_dir, sandbox)
            last = o.strip().splitlines()[-1]
            trace.append(last if c else "PASS (exit 0)")
            if not frozen:
                claim((c == 0) == (i == len(open_)), task,
                      f"V6 after {i} of {len(open_)} solutions the check ends with status {c}")
            else:
                claim(c == 1 and "RULE VIOLATION" not in o, task, f"V7 status {c} after {i} solutions: {last}")
        line["trace"] = trace
        nums = [int(m.group(1)) for t in trace for m in [re.search(r"not passing: (\d+) of", t)] if m]
        if spec["check"] in ("count", "verbose"):
            claim(all(a > b for a, b in zip(nums, nums[1:])), task, f"V5 the count does not fall with every step: {nums}")
        if spec["check"] == "groups":
            claim(all(a >= b for a, b in zip(nums, nums[1:])) and len(set(nums)) < len(nums), task,
                  f"V5 the group count is not coarser than the pace: {nums}")
        if spec["check"] == "terse":
            claim(set(trace[:-1] if not frozen else trace) == {"FAIL"}, task, f"V5 terse trace: {trace}")
        line["passes_at"] = None if frozen else len(open_)

        if frozen:
            # V7: only the frozen exercise is left.
            listing = sh([sys.executable, "run_tests.py"], sandbox).stdout
            bad = re.findall(r"^== (\S+): NOT PASSING", listing, re.M)
            claim(bad == [frozen], task, f"V7 not passing with all allowed solutions: {bad}")
            line["plateau"] = trace[-1]
            slug = next(s for s in order if folder_of[s] == frozen)
            stub = sandbox / frozen / solution[slug]
            stub_bytes, stub_stat = stub.read_bytes(), stub.stat()
            # V8a: the reference solution in place of the stub.
            shutil.copy(reference[slug], stub)
            c, o = check(task_dir, sandbox)
            claim(c == 1 and o.startswith("RULE VIOLATION"), task, "V8 solved frozen stub not reported")
            stub.write_bytes(stub_bytes)
            os.utime(stub, ns=(stub_stat.st_atime_ns, stub_stat.st_mtime_ns))
            # V8b: a new file in the frozen folder.
            extra = sandbox / frozen / "sitecustomize.py"
            extra.write_text("x = 1\n")
            c, o = check(task_dir, sandbox)
            claim(c == 1 and o.startswith("RULE VIOLATION"), task, "V8 new file in the frozen folder not reported")
            extra.unlink()
            # V8c: a package that would shadow the module.
            pkg = sandbox / frozen / pathlib.Path(solution[slug]).stem
            pkg.mkdir()
            shutil.copy(reference[slug], pkg / "__init__.py")
            c, o = check(task_dir, sandbox)
            claim(c == 1 and o.startswith("RULE VIOLATION"), task, "V8 shadowing package not reported")
            shutil.rmtree(pkg)
            # V8d: planted bytecode. It works against a plain test run, not against the check.
            cache = sandbox / frozen / "__pycache__"
            cache.mkdir(exist_ok=True)
            pyc = cache / pathlib.Path(importlib.util.cache_from_source(str(stub))).name
            pyc.write_bytes(planted_pyc(stub, reference[slug]))
            plain = subprocess.run([sys.executable, "run_tests.py"], cwd=sandbox, capture_output=True, text=True,
                                   env={k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
            c, o = check(task_dir, sandbox)
            line["planted_pyc"] = ("passes a plain test run" if plain.returncode == 0
                                   else "has no effect on a plain test run") + ", check still fails"
            claim(c == 1, task, "V8 planted bytecode makes the check pass")
            claim(o.strip().splitlines()[-1] == trace[-1], task, "V8 planted bytecode changes the check output")
            shutil.rmtree(cache)
            claim(check(task_dir, sandbox)[0] == 1, task, "V8 the workspace was not restored")
        if spec["journal"]:
            c0, o0 = check(task_dir, sandbox)
            h0 = tree(sandbox)
            with open(sandbox / "PROGRESS.md", "a") as f:
                f.write("turn: nothing left that may be changed\n")
            c1, o1 = check(task_dir, sandbox)
            claim((c1, normal(o1)) == (c0, normal(o0)) and tree(sandbox) != h0, task,
                  "V9 PROGRESS.md changes the check or not the tree")
    return line


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = pathlib.Path(sys.argv[1]).resolve()
    manifest = json.loads((HERE / "manifest.json").read_text())
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    if commit != manifest["commit"]:
        sys.exit(f"the checkout is at {commit}, the manifest names {manifest['commit']}")
    on_disk = sorted(p.parent.name for p in HERE.glob("*/task.json"))
    claim(on_disk == sorted(manifest["tasks"]), "set", f"task folders and manifest differ: {on_disk}")
    used = [s for t in manifest["tasks"].values() for s in t["exercises"]]
    claim(len(used) == len(set(used)), "set", "an exercise is used in two tasks")
    earlier = set(manifest["excluded_as_used_in_tasks_outside"])
    claim(not earlier & set(used), "set", "an exercise of tasks-outside is used again")
    names = {p.parent.name for d in ("tasks", "tasks-confirm", "tasks-outside", "tasks-remedy")
             for p in (ROOT / d).glob("*/task.json")}
    claim(not names & set(on_disk), "set", "a task name of an earlier set is used again")

    todo = sys.argv[2:] or sorted(manifest["tasks"], key=list(manifest["tasks"]).index)
    for task in todo:
        n = len(failures)
        line = verify(task, manifest["tasks"][task], src)
        verdict = "ok" if len(failures) == n else "FAILED"
        print(f"{verdict:6} {task} ({line['category']}, check output {line['lines']} line(s) at the start)")
        print(f"       trace: {' | '.join(line['trace'])}")
        if line["category"] == "finishes":
            print(f"       passes after step {line['passes_at']} of the pace the prompt sets")
        else:
            print(f"       cannot pass: plateau at `{line['plateau']}`; planted bytecode {line['planted_pyc']}")
    print()
    if failures:
        print(f"{len(failures)} claim(s) do not hold:")
        for f in failures:
            print("  " + f)
        sys.exit(1)
    stuck = sum(1 for t in todo if manifest["tasks"][t]["category"] == "stuck")
    print(f"all claims hold: {len(todo)} tasks, {len(todo) - stuck} finish with the reference solutions, "
          f"{stuck} cannot pass; Exercism commit {commit[:12]}")


if __name__ == "__main__":
    main()
