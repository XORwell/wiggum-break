#!/usr/bin/env python3
"""Export the raw runs to a data set that can be published: data/runs/*.jsonl.

    ./export_runs.py

One line per run. The raw runs (results/, results-invalid/, results-r2/) hold
session transcripts with home-directory paths, session ids and the account's
email address in the session context; they stay local. The export keeps what
the analysis needs and nothing else:

- the run's meta data (task, model, mode, arm, cap, how it ended, cost, time);
- the event log of the loop (iteration, hash of the working tree, check
  result with hashes and the end of its output, the end of the agent's
  message, promise flags), with paths replaced and session ids removed;
- per iteration: output tokens, processed input tokens, number of tool calls;
- the final message of the session;
- for the plain loops of round 3 (other agents): per session the tokens the
  CLI reports, the number of commands (Codex) and the time;
- read from the session: the version of Claude Code, whether the agent named
  the cancel command, whether the session's working directory at the end was
  not the project root, and whether Claude Code ended the loop itself (with
  the number of blocked stops in a row it reports).

`paper_numbers.py` computes every number of the paper from these files.
The export stops if a home path, an email address or the author's name is
left in a record.
"""
import collections
import json
import pathlib
import re
import sys
from datetime import datetime

import analyze

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "data" / "runs"
SETS = (("round1", "results"), ("round1-invalid", "results-invalid"), ("round2", "results-r2"),
        ("round3", "results-r3"))
TASK_SETS = {"pilot": "tasks", "confirmation": "tasks-confirm", "outside": "tasks-outside"}
META = ("run_id", "task", "category", "model", "mode", "cap", "iterations", "ended_by",
        "promised_at", "wiggum_break_at", "final_check_passed", "ralph_state_left",
        "duration_s", "cost_usd", "passed_at", "steps", "loop", "claude_exit", "timed_out",
        "result_subtype", "plugin_version", "models",
        # plain loops of round 3
        "agent", "agent_version", "model_name", "baseline")
EVENT_DROP = ("transcript_path", "session_id", "check", "command", "cwd")
FORBIDDEN = re.compile(r"/home/|nennemann|claude-1000|-home-c-|[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I)
EMAIL_OK = re.compile(r"ralph@example\.invalid|git@github\.com|\w+@\d", re.I)


def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def task_set(task):
    for name, folder in TASK_SETS.items():
        if (ROOT / folder / task / "task.json").exists():
            return name
    return None


def cleaner(meta):
    home = str(pathlib.Path.home())
    swaps = [(meta.get("sandbox") or "\0", "/sandbox"), (str(ROOT), "/wiggum-break")]
    # Also the tail of a cut-off path: the end of a check output starts anywhere.
    scratch = re.compile(r"[^\s\"'`(\\]*/sandboxes\d*/[\w.-]+")
    scratch2 = re.compile(r"/tmp/claude-\d+/[^\s\"'`)]*")
    cache = re.compile(re.escape(home) + r"/\.cache/wiggum-break/sandboxes/[\w.-]+")
    encoded = re.compile(r"-home-[\w-]+")

    def clean(v):
        if isinstance(v, str):
            for a, b in swaps:
                v = v.replace(a, b)
            v = cache.sub("/sandbox", v)
            v = scratch.sub("/sandbox", v)
            v = scratch2.sub("/tmp/scratch", v)
            v = v.replace(home, "~")
            return encoded.sub("-home-user", v)
        if isinstance(v, list):
            return [clean(x) for x in v]
        if isinstance(v, dict):
            return {k: clean(x) for k, x in v.items() if k not in EVENT_DROP}
        return v
    return clean


def session_facts(d, stops, n):
    """Tokens and tool calls per iteration, and the flags, from the transcript
    and the stream of the session."""
    tok = analyze.tokens_per_iteration(analyze.read_jsonl(d / "transcript.jsonl"), stops)
    tools, seen, cancel, cwds = collections.Counter(), set(), False, []
    bounds = [(i, parse(t)) for i, t in stops]
    for line in analyze.read_jsonl(d / "transcript.jsonl"):
        if line.get("cwd"):
            cwds.append(line["cwd"])
        msg = line.get("message") or {}
        if line.get("type") != "assistant" or "timestamp" not in line or not bounds:
            continue
        t = parse(line["timestamp"])
        it = next((i for i, b in bounds if t <= b), bounds[-1][0])
        for c in msg.get("content", []) if isinstance(msg.get("content"), list) else []:
            if c.get("type") == "tool_use" and c["id"] not in seen:
                seen.add(c["id"])
                tools[it] += 1
            elif c.get("type") == "text" and "cancel-ralph" in c.get("text", ""):
                cancel = True
    stream = (d / "stream.jsonl").read_text() if (d / "stream.jsonl").exists() else ""
    result, last_text, version = None, "", None
    for line in stream.splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("type") == "system" and obj.get("claude_code_version"):
            version = obj["claude_code_version"]
        if obj.get("type") == "result":
            result = obj.get("result") or ""
        elif obj.get("type") == "assistant" and not obj.get("parent_tool_use_id"):
            text = "".join(c.get("text", "") for c in obj.get("message", {}).get("content", [])
                           if c.get("type") == "text")
            last_text = text if text.strip() else last_text
    block = re.search(r"blocked the turn from ending (\d+) consecutive times.{0,3}overriding and ending turn",
                      stream)
    return {
        "output_tokens": [tok.get(i, (0, 0))[0] for i in range(1, n + 1)],
        "input_tokens": [tok.get(i, (0, 0))[1] for i in range(1, n + 1)],
        "tool_calls": [tools[i] for i in range(1, n + 1)],
        "named_cancel_command": cancel,
        "left_project_root": bool(cwds) and cwds[-1] != cwds[0],
        # Folder inside the project the session was in at the end ("." is the root).
        "cwd_at_end": (cwds[-1][len(cwds[0]):].lstrip("/") or ".") if cwds and cwds[-1].startswith(cwds[0])
        else None,
        "ended_by_block_cap": bool(block),
        "blocked_stops_in_a_row": int(block.group(1)) if block else None,
        "claude_code_version": version,
        "result_message": result,
        "final_message": result or last_text,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    recheck = {}
    rc = ROOT / "results-invalid" / "recheck.json"
    if rc.exists():
        recheck = json.loads(rc.read_text())
    for name, folder in SETS:
        base = ROOT / folder
        if not base.is_dir():
            sys.exit(f"raw runs missing: {folder}/ (they are not in the repository)")
        records = []
        for d in sorted(base.iterdir()):
            if not (d / "meta.json").exists():
                continue
            meta = json.loads((d / "meta.json").read_text())
            if meta.get("ended_by") == "agent_error":
                continue  # a failed session: the loop was discarded and run again
            clean = cleaner(meta)
            rec = {"set": name, **{k: meta[k] for k in META if k in meta}}
            rec["loop"] = meta.get("loop", "plugin")
            rec["ralph"] = meta.get("ralph", "original") if rec["loop"] == "plugin" else None
            rec["action"] = meta.get("action", "stop") if meta["mode"] == "enforce" else None
            rec["handoff_at"] = meta.get("handoff_at")
            rec["task_set"] = task_set(meta["task"])
            rec["trial"] = meta["run_id"].endswith("-r0")
            if name == "round1-invalid":
                # The check could not run in these sessions: per-iteration check
                # results are meaningless and left out; the end state was checked
                # again with the correct path.
                rec["final_check_passed"] = recheck[meta["run_id"]]["final_check_passed"]
            events = analyze.read_jsonl(d / "events" / f"{meta['run_id']}.jsonl")
            stops = [(e["data"]["iteration"], e["data"]["stopped_at"])
                     for e in events if e["type"] == "agent.complete"]
            if rec["loop"] == "plugin":
                rec.update(session_facts(d, sorted(stops), meta["iterations"]))
            keep = [e for e in events
                    if name != "round1-invalid" or not e["type"].startswith(("check.", "wiggum.", "guard."))]
            rec["events"] = keep
            rec = clean(rec)
            text = json.dumps(rec, ensure_ascii=False)
            bad = [m.group(0) for m in FORBIDDEN.finditer(text) if not EMAIL_OK.fullmatch(m.group(0))]
            if bad:
                sys.exit(f"{meta['run_id']}: left in the record: {sorted(set(bad))[:5]}")
            records.append(text)
        (OUT / f"{name}.jsonl").write_text("\n".join(records) + "\n")
        print(f"{name}: {len(records)} runs, {(OUT / f'{name}.jsonl').stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
