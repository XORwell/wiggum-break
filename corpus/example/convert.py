#!/usr/bin/env python3
"""Turn the log of a made-up agent runner ("patchbot") into the loop-log
format of ../FORMAT.md.

    python3 convert.py logs/stuck.log > stuck.jsonl

patchbot is not a Ralph loop and knows nothing about Wiggum Break. It tries
a change, runs a check, and writes a plain text log:

    == attempt N          N = 0 is the state before the first attempt
    say TEXT              what the agent said at the end of the attempt
    tree ID               an id of the working tree after the attempt
    check exit CODE       exit status of the check
    > LINE                a line the check printed

The converter writes, per attempt: loop.iteration, agent.complete,
workspace.state, check.result (check.initial for attempt 0), in that order:
the workspace state of an attempt has to come before its check.

Standard library only. Adapt parse() to your own log; emit() can stay.
"""
import hashlib
import json
import re
import sys

# What differs between two runs of the same failing check and must not make
# them look different: durations. The same replacement the plugin makes.
DURATION = re.compile(r"[0-9]+(\.[0-9]+)? ?(ms|s|sec|secs|seconds)\b")


def parse(lines):
    """The attempts of one patchbot log, in order."""
    attempts, cur = [], None
    for line in lines:
        line = line.rstrip("\n")
        if line.startswith("== attempt "):
            cur = {"n": int(line.split()[2]), "say": "", "tree": None, "exit": None, "output": []}
            attempts.append(cur)
        elif cur is None:
            continue  # the header line
        elif line.startswith("say "):
            cur["say"] = line[4:]
        elif line.startswith("tree "):
            cur["tree"] = line[5:].strip()
        elif line.startswith("check exit "):
            cur["exit"] = int(line.split()[2])
        elif line.startswith("> "):
            cur["output"].append(line[2:])
    return attempts


def output_hash(code, output):
    """Hash of the exit status and the output with durations replaced."""
    text = DURATION.sub("<T>", output)
    return hashlib.sha256(f"{code}\0{text}".encode()).hexdigest()[:16]


def emit(attempts):
    """The events of one loop."""
    for a in attempts:
        n, output = a["n"], "\n".join(a["output"])
        if n > 0:
            yield "loop.iteration", {"iteration": n}
            yield "agent.complete", {"iteration": n, "message_tail": a["say"][-600:]}
        yield "workspace.state", {"iteration": n, "hash": a["tree"]}
        yield ("check.result" if n > 0 else "check.initial"), {
            "iteration": n, "passed": a["exit"] == 0, "code": a["exit"],
            "output_hash": output_hash(a["exit"], output), "output_tail": output[-2000:]}


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: convert.py PATCHBOT_LOG > LOOP.jsonl")
    with open(sys.argv[1], encoding="utf-8") as f:
        attempts = parse(f)
    if not attempts:
        sys.exit(f"{sys.argv[1]}: no attempt found")
    for kind, data in emit(attempts):
        print(json.dumps({"type": kind, "data": data}))


if __name__ == "__main__":
    main()
