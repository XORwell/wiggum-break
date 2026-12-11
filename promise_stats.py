#!/usr/bin/env python3
"""How ralph-loop's promise match ends loops: genuine promises against quoted
tags, per plugin arm, with the end state checked against the task's check.

    ./promise_stats.py

Reads results/ and results-invalid/ (whose loops and end states are valid,
see results-invalid/README.md; their end state comes from recheck.json).
"""
import json
import pathlib
import re
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent
STRICT = re.compile(r"^\s*<promise>\s*DONE\s*</promise>\s*$", re.M)


def final_message(d):
    msg = ""
    for line in (d / "stream.jsonl").read_text().splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("type") == "result":
            msg = obj.get("result") or ""
    return msg


def main():
    recheck = {}
    rc = ROOT / "results-invalid" / "recheck.json"
    if rc.exists():
        recheck = json.loads(rc.read_text())
    rows = []
    for base in ("results", "results-invalid"):
        for d in sorted((ROOT / base).iterdir()):
            if not (d / "meta.json").exists():
                continue
            meta = json.loads((d / "meta.json").read_text())
            if meta["mode"] != "shadow":
                continue
            passed = (recheck[meta["run_id"]]["final_check_passed"]
                      if base == "results-invalid" else meta["final_check_passed"])
            msg = final_message(d)
            loose = "<promise>DONE</promise>" in msg
            strict = bool(STRICT.search(msg))
            rows.append({
                "run": meta["run_id"], "ralph": meta.get("ralph", "original"),
                "model": meta["model"], "ended_by": meta["ended_by"],
                "iterations": meta["iterations"], "cap": meta["cap"],
                "passed": passed, "loose": loose, "strict": strict,
            })

    out = []
    for ralph in ("original", "strict"):
        rs = [r for r in rows if r["ralph"] == ralph]
        if not rs:
            continue
        c = defaultdict(int)
        for r in rs:
            if r["ended_by"] == "promise":
                kind = "genuine" if r["strict"] else "quoted only"
                c[(kind, r["passed"])] += 1
            else:
                c[(r["ended_by"], r["passed"])] += 1
        out.append(f"### ralph-loop {ralph} ({len(rs)} shadow runs)\n")
        out.append("| loop ended by | end state passes the check | runs |")
        out.append("|---|---|---|")
        for (kind, passed), n in sorted(c.items(), key=lambda x: (x[0][0], not x[0][1])):
            out.append(f"| {kind} | {'yes' if passed else 'no'} | {n} |")
        out.append("")
    quoted = [r for r in rows if r["loose"] and not r["strict"]]
    out.append(f"Final messages that quote the tag without giving it: {len(quoted)}; "
               f"of these, end state passes the check: {sum(r['passed'] for r in quoted)}.")
    genuine = [r for r in rows if r["strict"]]
    out.append(f"Final messages with a genuine promise line: {len(genuine)}; "
               f"of these, end state passes the check: {sum(r['passed'] for r in genuine)}.")
    print("\n".join(out))


if __name__ == "__main__":
    main()
