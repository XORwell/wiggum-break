#!/usr/bin/env python3
"""A scripted, offline stand-in for a model service, to test the Freehand
integration without spending anything.

Freehand can talk to any OpenAI-compatible Chat Completions endpoint
(`--provider openai-chat --api-base ...`). Its reader accepts a service that
ignores `stream` and answers with one finished JSON response, which is what
this serves. So a real, unmodified Freehand runs a real agent loop against a
model whose every move we wrote down.

    fake-model.py --port 8731 --script spin,spin,spin,spin,reply

Actions, one per model turn, in order:
    spin      run a bash command that changes nothing (`echo ...`)
    touch     run a bash command that changes the working tree
    reply     answer with text and no tool call, which ends the loop
Past the end of the script the answer is always `reply`.

--on-refusal reply   (default) once a tool result mentions Wiggum Break, reply
--on-refusal ignore  keep to the script, to see what an uncooperative model costs

The turn is derived from the request itself (how many assistant messages
already carry a tool call), so the server keeps no state and the same request
always gets the same answer.
"""
import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ARGS = None


def action_for(messages):
    done = sum(1 for m in messages if m.get("role") == "assistant" and m.get("tool_calls"))
    if ARGS.on_refusal == "reply":
        for m in reversed(messages):
            if m.get("role") == "tool" and "Wiggum Break" in str(m.get("content") or ""):
                return "reply", done
    script = ARGS.script.split(",") if ARGS.script else []
    return (script[done].strip() if done < len(script) else "reply"), done


def answer(messages):
    act, turn = action_for(messages)
    if act == "spin":
        command = f"echo spinning on turn {turn}"
    elif act == "touch":
        command = f"printf '%s\\n' {turn} >> progress.txt"
    else:
        return {"role": "assistant", "content": f"Stopping after turn {turn}."}, "stop"
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{
            "id": f"call_{turn}",
            "type": "function",
            "function": {"name": "bash", "arguments": json.dumps({"command": command})},
        }],
    }, "tool_calls"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, {"object": "list", "data": [{"id": "fake", "object": "model"}]})

    def do_POST(self):
        try:
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            req = json.loads(raw or b"{}")
        except (ValueError, TypeError) as exc:
            self._send(400, {"error": {"message": f"bad request: {exc}"}})
            return
        message, finish = answer(req.get("messages") or [])
        if ARGS.trace:
            print(json.dumps({"turn_finish": finish, "message": message}), file=sys.stderr, flush=True)
        self._send(200, {
            "id": "fake-1", "object": "chat.completion", "model": req.get("model") or "fake",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 110},
        })


def main():
    global ARGS
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--script", default="spin,spin,spin,spin,spin,spin,reply")
    p.add_argument("--on-refusal", choices=("reply", "ignore"), default="reply")
    p.add_argument("--trace", action="store_true", help="every answer on stderr")
    p.add_argument("--port-file", help="write the port to this file once listening")
    ARGS = p.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", ARGS.port), Handler)
    port = srv.server_address[1]
    if ARGS.port_file:
        with open(ARGS.port_file, "w") as fh:
            fh.write(str(port))
    print(f"listening on http://127.0.0.1:{port}", file=sys.stderr, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
