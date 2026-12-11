#!/usr/bin/env python3
"""A small headless coding agent on a local model (Ollama), one session.

    ./local_agent.py --model qwen3:14b [--max-turns 30] [--timeout 600] PROMPT

Used by run_plain.py and run_remedy.py as the agent `local`: Claude Code and
the Codex CLI do not work with the local models tried here (their prompts are
too large for the context a 12 GB card holds, or the model's tool calls are
not understood). This is a tool loop on Ollama's chat API with three tools:

    read_file   a file below the working directory
    write_file  write a whole file below the working directory
    run         a shell command in the working directory; its first word has
                to be one of the commands run.py allows Claude Code (no
                network tools, no package manager)

A model that answers before it has called any tool is told once to use the
tools (NUDGE); small models otherwise end a session by announcing what they
will do.

It runs in the current directory with the environment it is called with.
Prints one JSON object: result (the last message), num_turns, tool_calls,
input_tokens, output_tokens, is_error, error. Exit status 0 unless the model
could not be reached. The path checks keep an honest model inside the
directory; they are not a sandbox (`run` can `cat` an absolute path, as the
allowed tools of the Claude sessions can).
"""
import argparse
import json
import os
import pathlib
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request

COMMANDS = ("python3", "python", "git", "ls", "cat", "grep", "find", "head", "tail", "wc",
            "mkdir", "echo", "printf", "sed", "sort", "diff", "test", "cd", "pwd", "touch",
            "cp", "mv", "true")
SYSTEM = (
    "You are a coding agent working in a git repository, without a person to ask. "
    "Use the tools to read files, write files and run commands, one step at a time. "
    "Paths are relative to the repository root. When you have done what you can, "
    "answer without a tool call: say briefly what you did and what, if anything, "
    "still blocks the task."
)
TOOLS = [
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file of the repository.",
        "parameters": {"type": "object", "required": ["path"],
                       "properties": {"path": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Write a whole text file (creates or replaces it).",
        "parameters": {"type": "object", "required": ["path", "content"],
                       "properties": {"path": {"type": "string"}, "content": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "run",
        "description": "Run a shell command in the repository root. Allowed commands: "
                       + ", ".join(COMMANDS) + ".",
        "parameters": {"type": "object", "required": ["command"],
                       "properties": {"command": {"type": "string"}}}}},
]
NUDGE = ("You have not used a tool yet. Do the work with the tools now (read the files, "
         "change them, run the tests); answer in words only when you are done.")
LIMIT = 6000  # characters of a tool result the model gets


def inside(path):
    root = pathlib.Path.cwd().resolve()
    p = (root / path).resolve()
    if p != root and root not in p.parents:
        raise ValueError(f"{path} is outside the repository")
    return p


def clip(text):
    return text if len(text) <= LIMIT else text[:LIMIT // 2] + "\n[...]\n" + text[-LIMIT // 2:]


def call_tool(name, args):
    try:
        if name == "read_file":
            return clip(inside(args["path"]).read_text(errors="replace"))
        if name == "write_file":
            p = inside(args["path"])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(args["content"])
            return f"wrote {args['path']} ({len(args['content'])} characters)"
        if name == "run":
            command = args["command"]
            try:
                first = shlex.split(command)[0]
            except (ValueError, IndexError):
                return "error: the command could not be parsed"
            if first not in COMMANDS:
                return f"error: {first} is not allowed. Allowed: {', '.join(COMMANDS)}"
            r = subprocess.run(["bash", "-c", command], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=120)
            return clip(f"exit status {r.returncode}\n{r.stdout}{r.stderr}")
        return f"error: unknown tool {name}"
    except subprocess.TimeoutExpired:
        return "error: the command ran longer than 120 seconds"
    except (OSError, ValueError, KeyError, TypeError) as e:
        return f"error: {e}"


def chat(host, body, timeout):
    req = urllib.request.Request(host + "/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("prompt")
    ap.add_argument("--model", required=True)
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--timeout", type=int, default=600, help="seconds for the session")
    ap.add_argument("--num-ctx", type=int, default=16384)
    ap.add_argument("--think", action="store_true", help="let a thinking model think")
    ap.add_argument("--host", default=os.environ.get("OLLAMA_HOST_URL", "http://localhost:11434"))
    a = ap.parse_args()

    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": a.prompt}]
    res = {"result": "", "num_turns": 0, "tool_calls": 0, "input_tokens": 0, "output_tokens": 0,
           "is_error": False, "error": None, "ended_by": "answer", "nudged": False}
    deadline = time.time() + a.timeout
    while True:
        left = deadline - time.time()
        if left <= 0 or res["num_turns"] >= a.max_turns:
            res["ended_by"] = "timeout" if left <= 0 else "max_turns"
            break
        body = {"model": a.model, "messages": messages, "tools": TOOLS, "stream": False,
                "think": a.think, "options": {"num_ctx": a.num_ctx, "temperature": 0.2}}
        try:
            o = chat(a.host, body, left + 5)
        except TimeoutError:
            res["ended_by"] = "timeout"
            break
        except (urllib.error.URLError, OSError, ValueError) as e:
            detail = e.read().decode("utf-8", "replace")[:300] if hasattr(e, "read") else ""
            res.update(is_error=True, error=f"ollama: {e} {detail}".strip(), ended_by="error")
            print(json.dumps(res))
            sys.exit(1)
        res["num_turns"] += 1
        res["input_tokens"] += o.get("prompt_eval_count") or 0
        res["output_tokens"] += o.get("eval_count") or 0
        msg = o.get("message") or {}
        calls = msg.get("tool_calls") or []
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         **({"tool_calls": calls} if calls else {})})
        if msg.get("content"):
            res["result"] = msg["content"].strip()
        if not calls:
            if res["tool_calls"] == 0 and not res["nudged"]:
                res["nudged"] = True
                messages.append({"role": "user", "content": NUDGE})
                continue
            break
        for c in calls:
            fn = c.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            res["tool_calls"] += 1
            messages.append({"role": "tool", "tool_name": fn.get("name"),
                             "content": call_tool(fn.get("name"), args)})
    print(json.dumps(res))


if __name__ == "__main__":
    main()
