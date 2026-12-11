#!/usr/bin/env python3
"""Two checks of a built corpus with third-party libraries (run by
check-extra.sh, not by the build):

1. every record against its schema with the `jsonschema` package (draft
   2020-12), to see that validate.py, which implements only the keywords the
   schemas use, does not pass something the reference implementation rejects;
2. every data file loads with `datasets.load_dataset("json", ...)`, as the
   dataset card says and as the Hugging Face viewer would read it.
"""
import json
import pathlib
import sys

import jsonschema
from datasets import load_dataset
from referencing import Registry, Resource

dist = pathlib.Path(sys.argv[1])
manifest = json.loads((dist / "manifest.json").read_text())
schemas = {p.name: json.loads(p.read_text()) for p in (dist / "schema").glob("*.json")}
registry = Registry().with_resources((name, Resource.from_contents(s)) for name, s in schemas.items())
bad = 0
for name, schema in schemas.items():
    jsonschema.Draft202012Validator.check_schema(schema)
for name, info in manifest["files"].items():
    if "schema" not in info:
        continue
    validator = jsonschema.Draft202012Validator(schemas[info["schema"]], registry=registry)
    n = 0
    for line in (dist / name).read_text().splitlines():
        n += 1
        for err in validator.iter_errors(json.loads(line)):
            bad += 1
            if bad <= 10:
                print(f"{name}:{n}: {err.json_path} {err.message[:120]}")
    print(f"jsonschema: {name}: {n} records")
    ds = load_dataset("json", data_files=str(dist / name), split="train")
    if len(ds) != info["records"]:
        bad += 1
        print(f"datasets: {name}: {len(ds)} rows, manifest says {info['records']}")
    else:
        print(f"datasets: {name}: {len(ds)} rows, {len(ds.column_names)} columns")
sys.exit(1 if bad else 0)
