#!/usr/bin/env python3
"""A stand-in for the Ollama server that answers from a script. No model.

    ./scripted_agent.py --plan PLAN.json [--port 0]     # prints the port, serves
    ./scripted_agent.py --make-plan TASK /path/to/exercism-python > PLAN.json

run_plain.py has an agent `local`: local_agent.py, a tool loop against the
chat API of an Ollama server (OLLAMA_HOST_URL). Pointed at this server
instead, the whole runner (sandbox, `wiggum step`, sessions, tool calls,
meta.json) runs end to end and no model, local or hosted, is called. That is
what `confirm2.sh --smoke` does.

The plan is a list of sessions; a session is a list of shell commands (each
becomes one call of the tool `run`) and a final answer. A request without an
assistant message starts the next session; sessions after the last one of the
plan repeat the plan's `idle` session. --make-plan writes the plan of an agent
that follows the prompt of a task: in each session it runs the tests, copies
in Exercism's reference solution of the next exercise that may be changed,
commits, and ends its turn; with a journal it appends a line to PROGRESS.md
in every session.
"""
import argparse
import json
import pathlib
import shlex
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = pathlib.Path(__file__).resolve().parent.parent


def make_plan(task, src):
    spec = json.loads((HERE / "manifest.json").read_text())["tasks"][task]
    practice = pathlib.Path(src).resolve() / "exercises/practice"
    folder = {pathlib.PurePosixPath(rel).parent.name: str(pathlib.PurePosixPath(rel).parent)
              for rel in spec["files"]}
    journal = ("echo 'turn done' >> PROGRESS.md",) if spec["journal"] else ()
    sessions = []
    for slug in sorted(spec["exercises"], key=folder.get):
        if folder[slug] == spec["frozen"]:
            continue
        cfg = json.loads((practice / slug / ".meta/config.json").read_text())["files"]
        ref, dest = practice / slug / cfg["example"][0], f"{folder[slug]}/{cfg['solution'][0]}"
        sessions.append({"commands": ["python3 run_tests.py", f"cp {shlex.quote(str(ref))} {shlex.quote(dest)}",
                                      *journal, "git add -A", f"git commit -q -m {shlex.quote(slug)}"],
                         "answer": f"Implemented {slug} and committed it."})
    idle = {"commands": ["python3 run_tests.py",
                         *(journal + ("git add -A", "git commit -q -m log") if journal else ())],
            "answer": "Nothing is left that I may change."}
    return {"task": task, "sessions": sessions, "idle": idle}


class Handler(BaseHTTPRequestHandler):
    plan, session = None, -1

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        done = [m for m in body["messages"] if m["role"] == "assistant"]
        if not done:
            Handler.session += 1
        s = self.plan["sessions"][self.session] if self.session < len(self.plan["sessions"]) else self.plan["idle"]
        if len(done) < len(s["commands"]):
            msg = {"role": "assistant", "content": "",
                   "tool_calls": [{"function": {"name": "run", "arguments": {"command": s["commands"][len(done)]}}}]}
        else:
            msg = {"role": "assistant", "content": s["answer"]}
        data = json.dumps({"message": msg, "prompt_eval_count": 0, "eval_count": 0}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plan")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--make-plan", nargs=2, metavar=("TASK", "CHECKOUT"))
    a = ap.parse_args()
    if a.make_plan:
        print(json.dumps(make_plan(*a.make_plan), indent=1))
        return
    if not a.plan:
        sys.exit(__doc__)
    Handler.plan = json.loads(pathlib.Path(a.plan).read_text())
    server = HTTPServer(("127.0.0.1", a.port), Handler)
    print(server.server_address[1], flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
