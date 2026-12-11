#!/usr/bin/env python3
"""Validate a build of the corpus against its JSON Schemas, and check what a
schema cannot say.

    python3 validate.py [DIR]            # DIR: the dataset directory (default: where this file is)
    python3 validate.py --events LOG...  # loop logs of your own, against schema/replay-event.schema.json

Standard library only. The schemas are JSON Schema (draft 2020-12); this file
implements the keywords they use and refuses a schema with any other keyword,
so a schema cannot ask for something that is silently not checked.

Beyond the schemas, per loop record: run_id unique in its file, `set` equal
to the file, events of the record carry its run_id, `seq` strictly
increasing, the first event is run.start, as many loop.iteration events as
`iterations`, per-iteration lists as long as `iterations`, one
workspace.state per iteration plus the baseline, and (outside the invalid
batch) one check.result per iteration. A record with `ended_by` agent_error
(a discarded loop of confirm2) must hold no events and is checked for nothing
else; any other record must hold events. Per file: the SHA-256 and the number
of lines in manifest.json.

Exit status 0 when everything holds, 1 otherwise.
"""
import hashlib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ANNOTATIONS = {"$schema", "$id", "title", "description", "$comment", "examples", "$defs"}
TYPES = {
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "string": lambda v: isinstance(v, str),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
}
KEYWORDS = {"type", "enum", "const", "pattern", "minLength", "minimum", "minItems", "items",
            "properties", "required", "additionalProperties", "allOf", "anyOf", "if", "then",
            "else", "$ref"}


class Schemas:
    """The schema files of one directory, with `$ref` between them."""

    def __init__(self, folder):
        self.folder = pathlib.Path(folder)
        self.docs = {}

    def doc(self, name):
        if name not in self.docs:
            self.docs[name] = json.loads((self.folder / name).read_text())
            self._known(self.docs[name], name)
        return self.docs[name]

    def _known(self, schema, where):
        if isinstance(schema, bool):
            return
        if not isinstance(schema, dict):
            raise ValueError(f"{where}: a schema must be an object or a boolean")
        for key, value in schema.items():
            if key in ANNOTATIONS:
                if key == "$defs":
                    for name, sub in value.items():
                        self._known(sub, f"{where}/$defs/{name}")
                continue
            if key not in KEYWORDS:
                raise ValueError(f"{where}: keyword {key!r} is not implemented by validate.py")
            if key in ("items", "additionalProperties", "if", "then", "else"):
                self._known(value, f"{where}/{key}")
            elif key == "properties":
                for name, sub in value.items():
                    self._known(sub, f"{where}/properties/{name}")
            elif key in ("allOf", "anyOf"):
                for n, sub in enumerate(value):
                    self._known(sub, f"{where}/{key}/{n}")

    def resolve(self, ref, base):
        name, _, pointer = ref.partition("#")
        name = name or base
        node = self.doc(name)
        for part in [p for p in pointer.split("/") if p]:
            node = node[part.replace("~1", "/").replace("~0", "~")]
        return node, name

    def errors(self, value, schema, base, path="$"):
        """Every way `value` breaks `schema`, as (path, message)."""
        if schema is True:
            return
        if schema is False:
            yield path, "not allowed here"
            return
        if "$ref" in schema:
            target, name = self.resolve(schema["$ref"], base)
            yield from self.errors(value, target, name, path)
        if "type" in schema:
            wanted = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
            if not any(TYPES[t](value) for t in wanted):
                yield path, f"is {type(value).__name__}, expected {' or '.join(wanted)}"
                return
        if "enum" in schema and not any(same(value, x) for x in schema["enum"]):
            yield path, f"{value!r} is not one of {schema['enum']}"
        if "const" in schema and not same(value, schema["const"]):
            yield path, f"{value!r} is not {schema['const']!r}"
        if isinstance(value, str):
            if "pattern" in schema and not re.search(schema["pattern"], value):
                yield path, f"{value[:40]!r} does not match {schema['pattern']}"
            if len(value) < schema.get("minLength", 0):
                yield path, "is too short"
        if TYPES["number"](value) and "minimum" in schema and value < schema["minimum"]:
            yield path, f"{value} is below {schema['minimum']}"
        if isinstance(value, list):
            if len(value) < schema.get("minItems", 0):
                yield path, "has too few items"
            if "items" in schema:
                for n, item in enumerate(value):
                    yield from self.errors(item, schema["items"], base, f"{path}[{n}]")
        if isinstance(value, dict):
            props = schema.get("properties", {})
            for key in schema.get("required", []):
                if key not in value:
                    yield path, f"lacks {key!r}"
            for key, item in value.items():
                if key in props:
                    yield from self.errors(item, props[key], base, f"{path}.{key}")
                elif "additionalProperties" in schema:
                    yield from self.errors(item, schema["additionalProperties"], base, f"{path}.{key}")
        for sub in schema.get("allOf", []):
            yield from self.errors(value, sub, base, path)
        if "anyOf" in schema and all(any(self.errors(value, sub, base, path)) for sub in schema["anyOf"]):
            yield path, "matches none of anyOf"
        if "if" in schema:
            branch = "else" if any(self.errors(value, schema["if"], base, path)) else "then"
            if branch in schema:
                yield from self.errors(value, schema[branch], base, path)

    def check(self, value, name):
        return list(self.errors(value, self.doc(name), name))


def same(a, b):
    """Equality as JSON has it: true is not 1."""
    return type(a) is type(b) and a == b


def lines(path):
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                yield n, json.loads(line)


def loop_invariants(rec, name):
    events = rec.get("events") or []
    its = sum(e.get("type") == "loop.iteration" for e in events)
    if rec.get("set") != name:
        yield f"set is {rec.get('set')!r} in {name}.jsonl"
    if rec.get("ended_by") == "agent_error":
        if events:
            yield "a discarded loop (ended_by agent_error) holds events"
        return
    if not events:
        yield "no events"
    if any(e.get("run_id") != rec.get("run_id") for e in events):
        yield "an event carries another run_id"
    seqs = [e.get("seq") for e in events]
    if any(not isinstance(s, int) for s in seqs) or any(b <= a for a, b in zip(seqs, seqs[1:])):
        yield "seq is not strictly increasing"
    if events and events[0].get("type") != "run.start":
        yield "the first event is not run.start"
    if its != rec.get("iterations"):
        yield f"{its} loop.iteration events, iterations is {rec.get('iterations')}"
    for key in ("output_tokens", "input_tokens", "tool_calls", "steps"):
        if key in rec and len(rec[key]) != rec.get("iterations"):
            yield f"{key} has {len(rec[key])} entries, iterations is {rec.get('iterations')}"
    states = sum(e.get("type") == "workspace.state" for e in events)
    if states != its + 1:
        yield f"{states} workspace.state events for {its} iterations"
    checks = [e.get("type") for e in events if str(e.get("type", "")).startswith("check.")]
    if name == "round1-invalid":
        if checks or any(str(e.get("type", "")).startswith(("wiggum.", "guard.")) for e in events):
            yield "a record of the invalid batch holds check or verdict events"
    elif checks.count("check.result") != its or checks.count("check.initial") != 1:
        yield f"{checks.count('check.result')} check.result and {checks.count('check.initial')} check.initial events for {its} iterations"


def validate_dir(folder):
    folder = pathlib.Path(folder)
    schemas = Schemas(folder / "schema")
    manifest = json.loads((folder / "manifest.json").read_text())
    problems, total = [], 0

    def report(where, message):
        problems.append(f"{where}: {message}")

    for name, info in manifest["files"].items():
        path = folder / name
        if not path.exists():
            report(name, "is in manifest.json and not in the directory")
            continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            report(name, "SHA-256 differs from manifest.json")
        schema = info.get("schema")
        if not schema:
            continue
        count, seen = 0, set()
        for n, rec in lines(path):
            count += 1
            total += 1
            where = f"{name}:{n} ({rec.get('run_id') or rec.get('task')})"
            for at, message in schemas.check(rec, schema):
                report(where, f"{at} {message}")
            if schema == "task.schema.json":
                continue
            if rec.get("run_id") in seen:
                report(where, "run_id occurs twice in the file")
            seen.add(rec.get("run_id"))
            if schema == "loop-record.schema.json":
                for message in loop_invariants(rec, path.stem):
                    report(where, message)
        if count != info["records"]:
            report(name, f"{count} records, manifest.json says {info['records']}")
    listed = set(manifest["files"]) | {"manifest.json"}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if path.is_file() and rel not in listed and "__pycache__" not in rel:
            report(rel, "is in the directory and not in manifest.json")
    return problems, total


def validate_events(paths):
    schemas = Schemas(HERE / "schema")
    problems = []
    for path in paths:
        for n, event in lines(path):
            for at, message in schemas.check(event, "replay-event.schema.json"):
                problems.append(f"{path}:{n}: {at} {message}")
    return problems


def main(argv):
    if argv[:1] == ["--events"]:
        if not argv[1:]:
            sys.exit("usage: validate.py --events LOG...")
        problems = validate_events(argv[1:])
        what = f"{len(argv) - 1} loop log(s)"
    else:
        problems, n = validate_dir(argv[0] if argv else HERE)
        what = f"{n} records"
    for p in problems[:50]:
        print(p, file=sys.stderr)
    if problems:
        print(f"validate: {len(problems)} problem(s) in {what}", file=sys.stderr)
        return 1
    print(f"validate: {what} valid")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
