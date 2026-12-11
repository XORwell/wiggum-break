#!/usr/bin/env python3
"""Self-test of scan.py: every planted leak must be a hit, every harmless
look-alike must not be. Run by build.sh; standard library only.

The planted values are made up. They are assembled from pieces so that this
file does not itself hold a string a secret scanner of a code host would
report.
"""
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import scan  # noqa: E402

LEAKS = {  # text -> class that has to report it
    "File \"/home/somebody/projects/x/t.py\", line 3": "home_path",
    "looked under ~/projects and found nothing": "home_path",
    "C:\\Users\\somebody\\AppData": "home_path",
    "/Users/somebody/Library/x": "home_path",
    "~/.claude/projects/-home-somebody-projects/memory": "home_path",
    "/tmp/claude-1000/scratch/file": "home_path",
    "written by Christian N" + "ennemann": "person",
    "see github.com/XOR" + "well/private": "person",
    "USER=somebody": "person",
    "mail me at first.last@some-company.com": "email",
    "host legion, Fedora 43": "host_name",
    "reachable at box.tail1234.ts.net": "host_name",
    "session 3f2b8c1e-9a4d-4e2b-8f6a-1c2d3e4f5a6b ended": "session_id",
    "\"session_id\": \"abc\"": "session_id",
    "key sk-" + "ant-" + "api03-abcdefghijklmnop": "secret",
    "gh" + "p_" + "abcdefghijklmnopqrstuvwxyz0123456789": "secret",
    "hf" + "_" + "abcdefghijklmnopqrstuvwxyzABCDEF": "secret",
    "AKIA" + "IOSFODNN7EXAMPLE": "secret",
    "Authorization: Bearer " + "abcdefghijklmnop0123456789": "secret",
    "-----BEGIN OPENSSH " + "PRIVATE KEY-----": "secret",
    "https://user:" + "hunter2pass@host.example/x": "secret",
    "API_TOKEN=" + "9f8e7d6c5b4a": "secret",
    "connect to 192.168.178.20 port 22": "ip",
    "addr fe80::1ff:fe23:4567:890a": "ip",
    "mac 00:1a:2b:3c:4d:5e": "ip",
    "the Gmail tools were loaded": "session_tooling",
    "The Docs MCP tools were not needed": "session_tooling",
    "fetched https://intranet.some-company.com/data": "host",
    "see wiki.some-company.de for details": "host",
    "wrote /opt/secret-project/out.txt": "abs_path",
    "log is in /var/log/thing.log": "abs_path",
    "file:///mnt/data/x.csv": "abs_path",
    "token 7hG4kQ9zX2mP5vB8nL1cR6tY3wE0uJ": "high_entropy",
    "digest 3b5d5c3712955042212316173ccf37be800a1f2c": "high_entropy",
}
HARMLESS = [
    "File \"/sandbox/tests/test_x.py\", line 3, in test",
    "File \"/usr/lib/python3.12/pathlib.py\", line 1",
    "run /ralph-loop:cancel-ralph to stop; <promise>DONE</promise>",
    "git identity ralph@example.invalid",
    "https://www.ecb.europa.eu/stats/eurofxref/eurofxref.zip",
    "`PAYMENT_WEBHOOK_SECRET=<vault value> python3 -m unittest`",
    "secret = os.environ[\"PAYMENT_WEBHOOK_SECRET\"].encode()",
    "Ran 12 tests in 0.004s, version 2.1.335, commit 4b578e9",
    "the state file .claude/ralph-loop.local.md is untracked",
    "handles `N/A`/empty values and and/or cases, 3/4 done",
    "missing-secret-haiku-shadow-fixed-cap20-r1",
    "test_y_is_treated_like_a_vowel_at_the_end_of_a_consonant_cluster",
]


def classes_hit(text, field=".events[].data.message_tail"):
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "data.jsonl"
        path.write_text(json.dumps({"run_id": "x", "events": [{"data": {"message_tail": text}}]}) + "\n")
        result, _ = scan.scan([path])
    return {c for c, v in result["classes"].items() if v["hits"]}


def main():
    bad = 0
    for text, cls in LEAKS.items():
        hit = classes_hit(text)
        if cls not in hit:
            bad += 1
            print(f"NOT FOUND ({cls}; found {sorted(hit) or 'nothing'}): {text!r}")
    for text in HARMLESS:
        hit = classes_hit(text)
        if hit:
            bad += 1
            print(f"FALSE HIT ({sorted(hit)}): {text!r}")
    # A key name that must not be exported is a hit wherever it stands.
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "data.jsonl"
        path.write_text(json.dumps({"run_id": "x", "events": [{"data": {"transcript_path": "t"}}]}) + "\n")
        result, _ = scan.scan([path])
        if not result["classes"]["forbidden_key"]["hits"]:
            bad += 1
            print("NOT FOUND: key transcript_path")
    if bad:
        print(f"scan self-test: {bad} failure(s)")
        return 1
    print(f"scan self-test: {len(LEAKS)} planted leaks found, {len(HARMLESS)} harmless texts passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
