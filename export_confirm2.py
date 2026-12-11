#!/usr/bin/env python3
"""Export the raw runs of the confirmation round "confirm2" to a data set that
can be published: data/runs/confirm2.jsonl.

    ./export_confirm2.py [--results results-confirm2] [--size minimal]
                         [--out data/runs/confirm2.jsonl]

One line per run directory, in the format of ./export_runs.py (the run's meta
data and the event log of the loop, session ids and commands dropped), with
the same replacement of sandbox, repository and home paths and the same stop
when a home path, an email address or the author's name is left in a record.
Both are imported from export_runs.py, which is not changed.

Two things the earlier export let through are removed here as well, with the
rules of corpus/redact.py: paths under the home directory written with `~`
(`~/projects/...`) and mentions of the connectors loaded in the session of
the person who ran the loops. The export stops when one of those patterns
still matches after the replacement.

Under the key `confirm2` a record also holds what ./confirm2_report.py needs
to apply the rules for the data without the raw runs (`--export`): the class
of the task by construction and its switches, `round.json`, the hash of the
binary of the round, and what the search of rule 4 found in the session
outputs (file and kind of path, not the text). Runs that ended in an agent
error and run directories without a result are kept as records without
events, so that the inventory of the report is the same from either source.

No model is called. The raw runs stay local.
"""
import argparse
import json
import pathlib
import sys

import export_runs
import confirm2_report as cr
from corpus import redact as corpus_redact

ROOT = pathlib.Path(__file__).resolve().parent


def leftovers(text):
    """What must not be in a record: the strings export_runs.py stops on, and
    anything the rules of corpus/redact.py would still replace."""
    bad = [m.group(0) for m in export_runs.FORBIDDEN.finditer(text)
           if not export_runs.EMAIL_OK.fullmatch(m.group(0))]
    for _, pattern, _, _ in corpus_redact.RULES:
        bad += [m.group(0) for m in pattern.finditer(text)]
    return sorted(set(bad))


def records(results, size):
    """(records as JSON text, number of replacements per rule of redact.py)."""
    manifest = cr.load_manifest()
    runs, info = cr.load_raw(results, cr.plan(size, list(manifest)))
    out, replaced = [], {}
    for run_id, r in sorted(runs.items()):
        extra = {"round": info["round"], "binary_sha256": info["binary_sha256"],
                 "outside_help": [{"file": h["file"], "what": h["what"]} for h in r.hits]}
        meta = r.meta or {}
        if r.meta is None:
            rec = {"set": "confirm2", "run_id": run_id, "events": []}
            extra["no_result"] = True
        else:
            rec = {"set": "confirm2", **{k: meta[k] for k in export_runs.META if k in meta}}
            rec["loop"] = meta.get("loop", "plain")
            rec["ralph"] = rec["action"] = rec["handoff_at"] = None
            rec["task_set"] = "confirm2"
            rec["trial"] = run_id.endswith("-r0")
            # a failed session: the loop was discarded; kept for the inventory, without its log
            rec["events"] = [] if meta.get("ended_by") == "agent_error" else r.events
            task = manifest.get(meta.get("task"))
            if task:
                extra.update(class_by_construction=task["category"], check_style=task["check"],
                             pace=task["pace"], journal=task["journal"], frozen=bool(task["frozen"]))
        rec["confirm2"] = extra
        rec = export_runs.cleaner(meta)(rec)
        rec = corpus_redact.redact(rec, replaced)
        text = json.dumps(rec, ensure_ascii=False)
        bad = leftovers(text)
        if bad:
            sys.exit(f"{run_id}: left in the record: {bad[:5]}")
        out.append(text)
    return out, replaced


def export(results, out, size="minimal"):
    recs, replaced = records(results, size)
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(recs) + "\n")
    return len(recs), replaced


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", default=str(ROOT / "results-confirm2"))
    ap.add_argument("--size", choices=sorted(cr.SIZES), default="minimal")
    ap.add_argument("--out", default=str(ROOT / "data" / "runs" / "confirm2.jsonl"))
    a = ap.parse_args()
    if not pathlib.Path(a.results).is_dir():
        sys.exit(f"raw runs missing: {a.results} (they are not in the repository)")
    n, replaced = export(a.results, a.out, a.size)
    print(f"confirm2: {n} runs, {pathlib.Path(a.out).stat().st_size // 1024} KiB; replaced by the rules of "
          f"corpus/redact.py: {replaced or 'nothing'}")


if __name__ == "__main__":
    main()
