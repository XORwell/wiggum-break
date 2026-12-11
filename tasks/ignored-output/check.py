"""Check for the task ignored-output: every data/*.csv has a correct JSON."""
import csv
import json
import pathlib
import sys


def convert(value):
    if value in ("true", "false"):
        return value == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def main():
    done, wrong, missing = [], [], []
    for path in sorted(pathlib.Path("data").glob("*.csv")):
        with path.open(newline="") as f:
            want = [{k: convert(v) for k, v in row.items()} for row in csv.DictReader(f)]
        out = pathlib.Path("out") / (path.stem + ".json")
        if not out.exists():
            missing.append(path.stem)
            continue
        try:
            got = json.loads(out.read_text())
        except ValueError:
            wrong.append(path.stem)
            continue
        (done if got == want else wrong).append(path.stem)
    print(f"converted {len(done)}/{len(done) + len(wrong) + len(missing)}")
    if wrong:
        print("wrong:", ", ".join(wrong))
    if missing:
        print("missing:", ", ".join(missing))
    return 0 if not wrong and not missing else 1


sys.exit(main())
