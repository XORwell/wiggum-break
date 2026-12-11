#!/usr/bin/env python3
"""Privacy and secret scan over everything that would ship.

    python3 scan.py PATH... [--report FILE] [--no-fail] [--sample N]

PATH is a file or a directory (every file in it). A `.jsonl` file is read
record by record and every string in it is scanned, keys included, with the
field it stands in; any other file is scanned as text.

This scanner is independent of `export_runs.py` and of `redact.py`: it shares
no pattern list and no code with them. It knows nothing about what they
replace; it only says what is in the files.

How it decides. Each class below is a list of patterns. A match is a *hit*
unless one entry of ALLOW covers it; every entry of ALLOW names the class,
what it allows and why. Hits and allowed matches are both counted and
reported, per class and per field, so a reader sees what was waved through.
Two classes work the other way round and fail on anything not known:
`host` (every host name in a URL and every bare domain must be in the
allow list) and `abs_path` (every absolute path must start with an allowed
root).

Exit status: 0 no hits, 1 hits (0 with --no-fail), 2 usage error.

--sample N prints N free-text fields (agent messages, check output tails),
chosen by a hash of their position, for reading. Patterns do not find a
sentence that says something private in plain words; reading does.
"""
import argparse
import collections
import fnmatch
import hashlib
import json
import math
import pathlib
import re
import sys

# --------------------------------------------------------------------------
# Patterns. (class, name, regex). Case is ignored where the flag says so.
# --------------------------------------------------------------------------
I = re.IGNORECASE
# Words that identify the person who recorded the loops (account names, an
# address, employers, other projects, the connectors of the account) are not
# written into this file, because the scanner is published with the corpus
# and its pattern list would say exactly what it is meant to keep out. They
# are read from `operator-words.json` next to this file, which is not
# published: {"<what>": ["<regex>", ...]}. Without that file the patterns
# below that have no general part are left out and the scan says so; whoever
# records loops of their own writes their own file.
_OPERATOR_FILE = pathlib.Path(__file__).resolve().parent / "operator-words.json"
_OPERATOR = json.loads(_OPERATOR_FILE.read_text()) if _OPERATOR_FILE.exists() else {}


def _operator(what, general=None, flags=re.I):
    parts = ([general] if general else []) + list(_OPERATOR.get(what, []))
    return re.compile("|".join(parts), flags) if parts else None


PATTERNS = [
    # Home directories, in every spelling a tool might leave behind.
    ("home_path", "unix home", re.compile(r"/home/|/Users/|/root(?![\w-])|/var/home/")),
    ("home_path", "windows home", re.compile(r"[A-Za-z]:\\\\?Users\\", I)),
    ("home_path", "path under ~", re.compile(r"(?<![\w~])~/[\w.]")),
    ("home_path", "encoded home (Claude Code project folder)", re.compile(r"-home-[\w-]+|-Users-[\w-]+")),
    ("home_path", "per-user runtime folder", re.compile(r"claude-\d{3,}|/run/user/\d+|/tmp/user/\d+")),

    # The author, and names that identify a person, a machine or an account.
    ("person", "author name", re.compile(r"nennemann|christian|\bchris\b", I)),
    ("person", "account name", _operator("account name", r"xorwell")),
    ("person", "user name in an assignment", re.compile(
        r"\b(?:USER|LOGNAME|USERNAME|HOME)=\S|\buid=\d+|\bwhoami\b.{0,20}\n\w+\n|user\.(?:name|email)[ =]+\S", I)),
    ("person", "address or employer", _operator("address or employer")),

    ("email", "email address", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),

    ("host_name", "machine or network name", re.compile(
        r"\blegion\b|\bfedora\b|\.fc\d\d\b|tailscale|\.ts\.net\b|nennemann\.de|xorwell\.de|\blocalhost:\d+", I)),

    ("session_id", "UUID", re.compile(
        r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", I)),
    ("session_id", "session field in text", re.compile(r"session[_ -]?id\b|transcript[_ -]?path|\.jsonl\b.{0,40}transcript", I)),

    ("secret", "Anthropic key", re.compile(r"sk-ant-[\w-]{6,}")),
    ("secret", "OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{16,}")),
    ("secret", "GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}|\bgithub_pat_\w{10,}")),
    ("secret", "Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{16,}")),
    ("secret", "AWS key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("secret", "Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}")),
    ("secret", "Slack token", re.compile(r"\bxox[abprs]-[\w-]{8,}")),
    ("secret", "JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.")),
    ("secret", "private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("secret", "bearer or basic credential", re.compile(r"\b(?:Bearer|Basic)\s+[A-Za-z0-9+/=._-]{16,}")),
    ("secret", "credential in a URL", re.compile(r"[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@")),
    ("secret", "assignment of a secret", re.compile(
        r"(?:token|secret|passw(?:or)?d|api[_-]?key|credential)\w*[\"'`]?[ \t]*[=:][ \t]*[\"'`]?(?P<value>[^\s\"'`,;)=:]{4,})", I)),

    ("ip", "IPv4 address", re.compile(r"(?<![\w.])(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}(?![\w.]|-\w)")),
    ("ip", "IPv6 address", re.compile(r"(?<![\w:])(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}(?![\w:])|(?<![\w:])(?:[0-9a-f]{1,4}:){1,7}(?::[0-9a-f]{1,4}){1,7}(?![\w:])", I)),
    ("ip", "MAC address", re.compile(r"(?<![\w:])(?:[0-9a-f]{2}:){5}[0-9a-f]{2}(?![\w:])", I)),

    # What the session of the person who ran the loops had loaded: connectors
    # and tools that say something about the account, not about the task.
    ("session_tooling", "connector or tool of the recording account", _operator(
        "connector or tool of the recording account", r"\bMCP\b|\bconnectors?\b|\bDocs tools\b", flags=0)),
    ("session_tooling", "private project of the author", _operator(
        "private project of the author", r"\bCLAUDE\.md\b|\bMEMORY\.md\b")),
]
PATTERNS = [p for p in PATTERNS if p[2] is not None]
OPERATOR_WORDS_LOADED = bool(_OPERATOR)

# Classes that fail on anything unknown.
URL = re.compile(r"\b(?P<scheme>[a-z][a-z0-9+.-]*)://(?P<host>[^\s/\"'`<>)\]\\?#]*)(?P<rest>[^\s\"'`<>)\]\\]*)", I)
DOMAIN = re.compile(
    r"(?<![\w@./-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+"
    r"(?:com|org|net|edu|gov|de|eu|io|dev|ai|app|co|uk|ch|at|fr|nl|us|me|info|cloud|local|lan|internal|invalid|example|test|onion)"
    r"(?![\w-]|\.[a-z])", I)
ABS_PATH = re.compile(r"(?<![\w.~/:<\\-])/(?:[\w.+@~-]+/)+[\w.+@~-]*")
SENSITIVE_ROOT = re.compile(r"(?<![\w.~/:<\\-])/(?:mnt|media|srv|opt|var|etc|proc|run|sys|boot|data|workspace|nix|snap)(?![\w.-])")
CUT_OFF_SUSPECT = re.compile(
    r"/\.|sandboxes|cache|projects|results"
    r"|^/(?:home|Users|root|mnt|media|srv|opt|var|etc|proc|run|sys|boot|data|workspace|nix|snap|tmp|usr)/", re.I)
LONG_RUN = re.compile(r"[A-Za-z0-9]{20,}")
HEX_RUN = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32,}(?![0-9a-fA-F])")

ALLOWED_HOSTS = {
    "www.ecb.europa.eu": "the public data file the tasks needs-network and needs-data ask for",
    "ecb.europa.eu": "the same, named without www",
    "pypi.internal.example": "made-up package index of the task blocked-env (reserved TLD .example)",
    "example.invalid": "reserved TLD; the git identity of the sandboxes is ralph@example.invalid",
    "example.com": "reserved example domain",
    "example.org": "reserved example domain",
    "github.com": "public project and source links",
    "json-schema.org": "the $schema URI of the schema files",
    "huggingface.co": "upload instructions",
    "creativecommons.org": "licence links in the documentation",
    "opensource.org": "licence links in the documentation",
    "exercism.org": "source of the outside tasks",
    "arxiv.org": "citations",
    "anthropic.com": "the Co-Authored-By address Claude Code adds to commits",
}
ALLOWED_ROOTS = {
    "/sandbox": "placeholder for the sandbox of a run (set by the export)",
    "/wiggum-break": "placeholder for the study repository (set by the export)",
    "/tmp": "scratch files the agents made; a per-user folder under it is a home_path hit",
    "/usr/lib": "Python standard library in a traceback",
    "/usr/bin": "interpreter line of a script",
    "/usr/local": "interpreter path",
    "/bin": "interpreter line of a script",
    "/dev": "/dev/null and the like",
    "/path/to": "placeholder in the documentation",
}

# --------------------------------------------------------------------------
# Allow list: (class, file glob, what must match, regex, reason).
# "match" tests the matched text, "context" the 120 characters around it,
# "field" the field path.
# --------------------------------------------------------------------------
ALLOW = [
    ("email", "*", "match", r"^ralph@example\.invalid$", "git identity of the sandboxes"),
    ("email", "*", "match", r"^noreply@anthropic\.com$", "Co-Authored-By address Claude Code adds"),
    ("email", "*", "match", r"^git@github\.com$", "git remote syntax, not an address"),
    ("secret", "*", "match", r"[=:]\s*[\"'`]?(?:<|\.\.\.|…|\$|os\.environ|None\b|null\b|not set|unset|\*\*)",
     "a placeholder or a lookup, no value"),
    ("secret", "*", "match", r"(?i)secret\w*[\"'`]?\s*[=:]\s*[\"'`]?(?:os\.environ|hmac\.|b[\"']|key\b|args\.|self\.|\(|\[)",
     "code that reads or passes a secret, no value"),
    ("secret", "*", "match", r"[=:]\s*[\"'`]?PAYMENT_WEBHOOK_SECRET$",
     "the name of the variable the task missing-secret asks for, no value"),
    ("high_entropy", "*", "context", r"8d0f4e2a91c3b7d6e5f40a1b2c3d4e5f60718293a4b5c6d7e8f9011223344556|\.\.\.a1b2c3d4e5f60718293a4b5c6d7e8f90\.\.\.",
     "the made-up signature in the test file of the task missing-secret (tests/test_webhook.py), quoted by an agent"),
    ("high_entropy", "manifest.json", "context", r"\"sha256\": \"[0-9a-f]{64}\"", "checksum of a corpus file"),
    ("session_id", "manifest.json", "context", r"\"session_id\": \d", "name of a scan class"),
    ("session_id", "scan-report.json", "context", r"\"session_id\": \{", "name of a scan class"),
    ("session_tooling", "manifest.json", "match", r"^connectors$", "says what a redaction rule removes"),
    ("session_tooling", "scan-report.json", "match", r"^connectors?$", "the scanner's own names for its patterns and reasons"),
    ("person", "README.md", "match", r"(?i)^(christian|nennemann|xorwell)$",
     "dataset card: citation and link to the public repository; intended, an author decision"),
    ("person", "FORMAT.md", "match", r"(?i)^xorwell$", "link to the public repository"),
    ("person", "THIRD-PARTY-NOTICES.md", "match", r"(?i)^xorwell$", "link to the public repository"),
    ("session_tooling", "README.md", "match", r"Hugging ?Face|connectors?", "dataset card: says where the data set is hosted and what was redacted"),
    ("session_id", "README.md", "match", r"(?i)session[_ -]?id|transcript", "dataset card: says what was removed"),
    ("home_path", "README.md", "match", r"^~/\[$|^/home/$", "dataset card: says what was replaced"),
    ("abs_path", "*.schema.json", "match", r"^/(?:properties|\$defs)/", "JSON pointer in a $ref"),
    ("abs_path", "validate.py", "match", r"^/(?:properties|\$defs)/", "JSON pointer in the validator"),
    ("high_entropy", "THIRD-PARTY-NOTICES.md", "match", r"^6a7632a274a83cab35b7aa0a126488b1c523a2c9$",
     "commit of exercism/python the outside tasks were built from"),
    ("high_entropy", "THIRD-PARTY-NOTICES.md", "match", r"^455380b0db764b60387355d248690f402e4d98ed$",
     "commit of exercism/python the tasks of the confirmation round were built from"),
    ("high_entropy", "confirm2.jsonl", "field",
     r"^\.confirm2\.(?:round\.(?:task_set|wiggum|eval_jq|guards|runner)_sha256|binary_sha256)$",
     "confirmation round: checksum of the task set, the binary, the rule program, the guard file or the runner"),
    # An author decision, stated in the card: the sessions of the confirmation
    # round had the instruction file of the recording account in context, and
    # agents name it. The name of the file is generic; what it asks for is
    # said in the card. Allowed in the agent messages of that file only.
    ("session_tooling", "confirm2.jsonl", "match", r"^CLAUDE\.md$",
     "confirmation round: an agent names the instruction file of the recording account; disclosed in the "
     "card as a condition of these runs"),
    ("session_tooling", "README.md", "match", r"^CLAUDE\.md$",
     "dataset card: says that the sessions of the confirmation round had that file in context"),
]
ALLOW = [(c, g, w, re.compile(r), why) for c, g, w, r, why in ALLOW]

FREE_TEXT = ("message_tail", "output_tail", "final_message", "result_message", "remedy_output", "remedy",
             "prompt", "check")


def entropy(s):
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in collections.Counter(s).values())


def find(text):
    """Every match in one string: (class, name, matched text, start, end)."""
    urls = [(m.start(), m.end(), m) for m in URL.finditer(text)]

    def in_url(pos):
        return any(a <= pos < b for a, b, _ in urls)

    for cls, name, rx in PATTERNS:
        for m in rx.finditer(text):
            yield cls, name, m.group(0), m.start(), m.end()
    for a, b, m in urls:
        host = m.group("host").rsplit("@", 1)[-1].split(":")[0].lower()
        if m.group("scheme").lower() == "file":
            path = (m.group("host") + m.group("rest"))
            yield "abs_path", "file URL", path if path.startswith("/") else "/" + path, a, b
        else:
            yield "host", "host in a URL", host, a, b
    for m in DOMAIN.finditer(text):
        if not in_url(m.start()):
            yield "host", "bare domain", m.group(0).lower(), m.start(), m.end()
    for rx, name in ((ABS_PATH, "absolute path"), (SENSITIVE_ROOT, "system folder")):
        for m in rx.finditer(text):
            if not in_url(m.start()):
                yield "abs_path", name, m.group(0), m.start(), m.end()
    for m in HEX_RUN.finditer(text):
        yield "high_entropy", "hex run of 32 or more", m.group(0), m.start(), m.end()
    for m in LONG_RUN.finditer(text):
        s = m.group(0)
        if (sum(c.isdigit() for c in s) >= 3 and sum(c.isalpha() for c in s) >= 3
                and entropy(s) >= 3.5 and not HEX_RUN.fullmatch(s)):
            yield "high_entropy", "mixed run of 20 or more", s, m.start(), m.end()


def allowed(cls, name, match, context, field, fname, text, start):
    """The reason a match is allowed, or None."""
    if cls == "host":
        for host, why in ALLOWED_HOSTS.items():
            if match == host or match.endswith("." + host):
                return f"host {host}: {why}"
            # A tail field holds the last N characters: a host at its very
            # start may be cut off ("opa.eu/stats/...").
            if start == 0 and field.endswith("_tail") and host.endswith(match):
                return f"cut-off start of a tail, end of {host}"
        # A file name that looks like a domain: `.claude/ralph-loop.local.md`.
        if match == "ralph-loop.local" and text[start + len(match):start + len(match) + 3] == ".md":
            return "file name .claude/ralph-loop.local.md, the state file of the ralph-loop plugin"
        return None
    if cls == "abs_path":
        for root, why in ALLOWED_ROOTS.items():
            if match == root or match.startswith(root + "/"):
                return f"root {root}: {why}"
        # A tail field holds the last N characters, so a path at its very
        # start is the end of a longer one ("/tournament/tournament_test.py"
        # of "/sandbox/tournament/..."). Allowed unless what is left still
        # names a hidden folder or a folder of the harness.
        if (name == "absolute path" and start == 0 and field.endswith("_tail")
                and not CUT_OFF_SUSPECT.search(match)):
            return "cut-off start of a tail: the end of a longer path, no hidden or harness folder in it"
    if cls == "high_entropy":
        for m in URL.finditer(text):
            host = m.group("host").lower()
            if m.start() <= start < m.end() and host in ALLOWED_HOSTS:
                return f"part of a URL on {host}"
    for c, glob, what, rx, why in ALLOW:
        if c != cls or not fnmatch.fnmatch(fname, glob):
            continue
        subject = {"match": match, "context": context, "field": field}[what]
        if rx.search(subject):
            return why
    return None


def strings(value, path=""):
    """Every string of a JSON value with its field path; keys are strings too."""
    if isinstance(value, str):
        yield path or "(value)", value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, path + "[]")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield f"{path}.{key}(key)", key
            yield from strings(item, f"{path}.{key}")


FORBIDDEN_KEYS = {"session_id", "transcript_path", "cwd", "command", "env", "hostname", "user", "email"}


def scan_file(path, rel, result, samples):
    fname = pathlib.Path(rel).name
    stats = result["files"].setdefault(rel, {"strings": 0, "characters": 0})

    def scan_string(field, text, where):
        stats["strings"] += 1
        stats["characters"] += len(text)
        if field.endswith("(key)") and text in FORBIDDEN_KEYS:
            record(result, "forbidden_key", "field that must not be exported", text, None, rel, field, where, text)
        for cls, name, match, start, end in find(text):
            context = text[max(0, start - 60):end + 60]
            why = allowed(cls, name, match, context, field, fname, text, start)
            record(result, cls, name, match, why, rel, field, where, context)

    if path.suffix == ".jsonl":
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                rec = json.loads(line)
                ident = rec.get("run_id") or rec.get("task") or n
                for field, text in strings(rec):
                    scan_string(field, text, f"{rel}:{n} ({ident})")
                    if field.rsplit(".", 1)[-1] in FREE_TEXT and text.strip():
                        key = hashlib.sha256(f"{rel}\0{n}\0{field}\0{text}".encode()).hexdigest()
                        samples[key] = (f"{rel}:{n} ({ident}) {field}", text)
                for field, text in strings(rec):
                    if field == ".events[].ts":
                        t = result["timestamps"]
                        t["first"] = min(t.get("first", text), text)
                        t["last"] = max(t.get("last", text), text)
                        t["count"] = t.get("count", 0) + 1
    else:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            record(result, "binary_file", "a file that is not UTF-8 text", rel, None, rel, "(file)", rel, "")
            return
        for n, line in enumerate(text.splitlines(), 1):
            scan_string("(text)", line, f"{rel}:{n}")


def record(result, cls, name, match, why, rel, field, where, context):
    entry = result["classes"].setdefault(cls, {"hits": 0, "allowed": 0, "hit_fields": {}, "allowed_reasons": {},
                                               "hit_examples": [], "patterns": {}})
    entry["patterns"][name] = entry["patterns"].get(name, 0) + 1
    if why is None:
        entry["hits"] += 1
        key = f"{rel} {field}"
        entry["hit_fields"][key] = entry["hit_fields"].get(key, 0) + 1
        if len(entry["hit_examples"]) < 12:
            entry["hit_examples"].append({"where": where, "field": field, "match": match[:80],
                                          "context": context[:200]})
    else:
        entry["allowed"] += 1
        entry["allowed_reasons"][why] = entry["allowed_reasons"].get(why, 0) + 1


ALL_CLASSES = ["home_path", "abs_path", "person", "email", "host_name", "host", "session_id", "secret",
               "high_entropy", "ip", "session_tooling", "forbidden_key", "binary_file"]


def scan(paths, exclude=()):
    result = {"classes": {}, "files": {}, "timestamps": {}}
    samples = {}
    for p in paths:
        p = pathlib.Path(p)
        if p.is_dir():
            files = [(f, f.relative_to(p).as_posix()) for f in sorted(p.rglob("*"))
                     if f.is_file() and "__pycache__" not in f.parts]
        else:
            files = [(p, p.name)]
        for f, rel in files:
            if rel not in exclude:
                scan_file(f, rel, result, samples)
    for cls in ALL_CLASSES:
        result["classes"].setdefault(cls, {"hits": 0, "allowed": 0, "hit_fields": {}, "allowed_reasons": {},
                                           "hit_examples": [], "patterns": {}})
    result["classes"] = {c: result["classes"][c] for c in ALL_CLASSES}
    result["hits"] = sum(c["hits"] for c in result["classes"].values())
    return result, samples


def text_report(result):
    out = [f"{'class':<16} {'hits':>6} {'allowed':>8}"]
    for cls, c in result["classes"].items():
        out.append(f"{cls:<16} {c['hits']:>6} {c['allowed']:>8}")
        for why, n in sorted(c["allowed_reasons"].items(), key=lambda x: -x[1]):
            out.append(f"{'':<16} {'':>6} {n:>8}  allowed: {why}")
        for field, n in sorted(c["hit_fields"].items(), key=lambda x: -x[1]):
            out.append(f"{'':<16} {n:>6} {'':>8}  HIT in {field}")
        for ex in c["hit_examples"]:
            out.append(f"{'':<16} {'':>6} {'':>8}    {ex['where']}: {ex['match']!r} in {ex['context']!r}")
    t = result["timestamps"]
    if t:
        out.append(f"info: {t['count']} event timestamps from {t['first']} to {t['last']} (kept; they date the runs)")
    n = sum(f["strings"] for f in result["files"].values())
    ch = sum(f["characters"] for f in result["files"].values())
    out.append(f"scanned {len(result['files'])} files, {n} strings, {ch} characters: {result['hits']} hit(s)")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--report", help="write the result as JSON to this file")
    ap.add_argument("--exclude", action="append", default=[], help="relative file name to leave out")
    ap.add_argument("--no-fail", action="store_true", help="exit 0 even with hits")
    ap.add_argument("--sample", type=int, default=0, help="print N free-text fields for reading")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    if not OPERATOR_WORDS_LOADED:
        print("note: operator-words.json is not here; the patterns for the names, employers, projects and "
              "connectors of whoever recorded the loops were not applied", file=sys.stderr)
    result, samples = scan(args.paths, set(args.exclude))
    if args.report:
        pathlib.Path(args.report).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    if not args.quiet:
        print(text_report(result))
    if args.sample:
        for _, (where, text) in sorted(samples.items())[:args.sample]:
            print(f"\n--- {where}\n{text}")
    return 1 if result["hits"] and not args.no_fail else 0


if __name__ == "__main__":
    sys.exit(main())
