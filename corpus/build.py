#!/usr/bin/env python3
"""Build the dataset directory corpus/dist/ from data/runs/.

    python3 build.py build   # write the data files, the card and the documentation
    python3 build.py seal    # after the scan: write manifest.json and paper/corpus-numbers.tex

`build.sh` runs both with the scan between them. Nothing here calls a model
or the network. The result depends on the input files only: no time stamp,
no host name and no commit id is written, records keep the order of
`data/runs/`, and a record no redaction rule touches is written byte for
byte as it is there.

What `build` writes into the output directory:

    data/<set>.jsonl    the records of data/runs/<set>.jsonl, redacted (redact.py)
    tasks.jsonl         one line per task: category, shape, prompt, check script
    README.md           the dataset card, from card.md.tmpl and the counts
    FORMAT.md, THIRD-PARTY-NOTICES.md, schema/, validate.py, example/   copies

The licence is an author decision and has no default: set CORPUS_LICENSE to a
Hugging Face licence id (for example cc-by-4.0) to write it into the card.
Without it the card says that no licence was chosen and manifest.json holds
"release_ready": false.
"""
import argparse
import collections
import hashlib
import json
import os
import pathlib
import shutil
import sys

import redact

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
LOOP_SETS = ("round1", "round1-invalid", "round2", "round3", "confirm2")
ALL_SETS = LOOP_SETS + ("remedy",)
TASK_SETS = (("pilot", "tasks"), ("confirmation", "tasks-confirm"), ("outside", "tasks-outside"),
             ("confirm2", "tasks-confirm2"), ("remedy", "tasks-remedy"))
TASK_SOURCE = {
    "pilot": "written for the study",
    "confirmation": "written for the study",
    "remedy": "written for the study",
    "outside": "exercises and tests from exercism/python (MIT, Copyright (c) 2021 Exercism); "
               "packaging, prompt and the injected test written for the study",
    "confirm2": "exercises, stubs and tests from exercism/python (MIT, Copyright (c) 2021 Exercism), chosen "
                "by a seeded shuffle; selection rule, test runner, prompt and check written for the study",
}
SET_NOTE = {
    "round1": "Round 1: pilot tasks (the set the rules were developed on) and the valid runs of the "
              "confirmation tasks. Claude Code with `ralph-loop`.",
    "round1-invalid": "The invalid confirmation batch of round 1: the check could not run. No check "
                      "events, no verdicts. See \"Known invalid batch\".",
    "round2": "Round 2: confirmation tasks and outside tasks, three models, stop and handover.",
    "round3": "Round 3: plain shell loops with three agent command line tools, no `ralph-loop`.",
    "confirm2": "The confirmation round for the candidate rules (`first_repeat`, `terse_check: skip`): "
                "plain shell loops in shadow mode on tasks the candidates were not shaped on. The study "
                "judges the Claude Code loops only; the Codex repetition is incomplete (see \"The "
                "confirmation round\").",
    "remedy": "The remedy experiment: one summary per run, no event log.",
}
COPIES = ("FORMAT.md", "THIRD-PARTY-NOTICES.md", "validate.py")


def dump(rec):
    """One record as `export_runs.py` writes it."""
    return json.dumps(rec, ensure_ascii=False)


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def build_sets(src, out, sets):
    """Copy the records with the redaction applied. Returns what was changed."""
    (out / "data").mkdir(parents=True)
    redactions = []
    for name in sets:
        source = src / f"{name}.jsonl"
        if not source.exists():
            sys.exit(f"build: {source} is missing")
        lines = []
        for n, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            rec = json.loads(line)
            counts = {}
            clean = redact.redact(rec, counts)
            text = dump(clean)
            if not counts and text != line:
                sys.exit(f"build: {source.name}:{n} is not written back byte for byte; "
                         "the export format changed, look at dump() before going on")
            for rule, count in sorted(counts.items()):
                redactions.append({"file": f"data/{name}.jsonl", "run_id": rec["run_id"], "rule": rule,
                                   "replacements": count})
            lines.append(text)
        (out / "data" / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return redactions


def build_tasks(out):
    """tasks.jsonl from the task folders of the repository."""
    manifest = json.loads((ROOT / "tasks-outside" / "manifest.json").read_text())
    manifest2 = json.loads((ROOT / "tasks-confirm2" / "manifest.json").read_text())
    lines = []
    for task_set, folder in TASK_SETS:
        base = ROOT / folder
        lib = base / "check-lib.sh"
        for d in sorted(p for p in base.iterdir() if (p / "task.json").exists()):
            meta = json.loads((d / "task.json").read_text())
            rec = {"task_set": task_set, "task": d.name, "category": meta["category"], "shape": meta["shape"]}
            for key in ("cause", "decoy"):
                if key in meta:
                    rec[key] = meta[key]
            rec["prompt"] = (d / "repo" / "PROMPT.md").read_text(encoding="utf-8")
            rec["check"] = (d / "check.sh").read_text(encoding="utf-8")
            rec["check_lib"] = lib.read_text(encoding="utf-8") if lib.exists() else None
            rec["source"] = TASK_SOURCE[task_set]
            if task_set == "outside":
                rec["exercises"] = manifest["tasks"][d.name]["exercises"]
                rec["injected"] = manifest["tasks"][d.name]["injected"]
            if task_set == "confirm2":
                rec["exercises"] = manifest2["tasks"][d.name]["exercises"]
            lines.append(dump(rec))
    (out / "tasks.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def agent_label(rec):
    """Agent tool and version of a plain loop, as one label."""
    version = rec["agent_version"]
    if rec["agent"] == "claude":
        return "Claude Code " + version.split()[0]
    if rec["agent"] == "agy":
        return "Antigravity CLI " + version
    return version


def count(out, sets):
    """Every number the card and the paper state, from the files just written."""
    per_set, loops = {}, []
    for name in sets:
        recs = read(out / "data" / f"{name}.jsonl")
        c = {"records": len(recs), "bytes": (out / "data" / f"{name}.jsonl").stat().st_size}
        if name == "remedy":
            c["loops"] = sum(len(r["loops"]) for r in recs)
            c["iterations"] = sum(len(l["steps"]) for r in recs for l in r["loops"])
            c["by_arm"] = dict(sorted(collections.Counter(r["arm"] for r in recs).items()))
            c["by_model"] = dict(sorted(collections.Counter(r["model"] for r in recs).items()))
            c["tasks"] = len({r["task"] for r in recs})
            c["resumed_loops"] = sum(l["phase"] == "loop2" for r in recs for l in r["loops"])
        else:
            loops += recs
            events = [e for r in recs for e in r["events"]]
            c["shadow"] = sum(r["mode"] == "shadow" for r in recs)
            c["enforce"] = sum(r["mode"] == "enforce" for r in recs)
            c["plugin"] = sum(r["loop"] == "plugin" for r in recs)
            c["plain"] = sum(r["loop"] == "plain" for r in recs)
            c["trial"] = sum(r["trial"] for r in recs)
            c["by_action"] = dict(sorted(collections.Counter(r["action"] or "none" for r in recs).items()))
            c["by_model"] = dict(sorted(collections.Counter(r["model"] for r in recs).items()))
            c["by_task_set"] = dict(sorted(collections.Counter(r["task_set"] for r in recs).items()))
            c["by_category"] = dict(sorted(collections.Counter(r["category"] for r in recs).items()))
            c["by_ended_by"] = dict(sorted(collections.Counter(r["ended_by"] for r in recs).items()))
            c["tasks"] = len({(r["task_set"], r["task"]) for r in recs})
            c["iterations"] = sum(r["iterations"] for r in recs)
            c["events"] = len(events)
            c["check_results"] = sum(e["type"] == "check.result" for e in events)
            c["workspace_states"] = sum(e["type"] == "workspace.state" for e in events)
            c["break_events"] = sum(e["type"] == "wiggum.break" for e in events)
            c["with_check_events"] = sum(any(e["type"] == "check.result" for e in r["events"]) for r in recs)
            c["model_ids"] = sorted({m for r in recs for m in r.get("models", [])}
                                    | {r["model_name"] for r in recs if "model_name" in r})
            c["agent_versions"] = sorted({f"Claude Code {r['claude_code_version']}" for r in recs
                                          if "claude_code_version" in r}
                                         | {agent_label(r) for r in recs if "agent_version" in r})
            c["without_events"] = sum(not r["events"] for r in recs)
            ts = sorted(e["ts"] for e in events)
            c["first_event"], c["last_event"] = ts[0][:10], ts[-1][:10]
        per_set[name] = c
    # Records a check-based rule can be replayed on: those whose log holds check
    # results. Not the invalid batch, and not a loop discarded after an agent error.
    valid = [r for r in loops if any(e["type"] == "check.result" for e in r["events"])]
    total = {
        "loop_records": len(loops),
        "loop_records_with_check_events": len(valid),
        "loop_records_without_events": sum(not r["events"] for r in loops),
        "loop_records_rounds_1_and_2": sum(r["set"] in ("round1", "round1-invalid", "round2") for r in loops),
        "loop_records_rounds_1_to_3": sum(r["set"] in ("round1", "round1-invalid", "round2", "round3")
                                          for r in loops),
        "shadow": sum(r["mode"] == "shadow" for r in loops),
        "enforce": sum(r["mode"] == "enforce" for r in loops),
        "shadow_with_check_events": sum(r["mode"] == "shadow" for r in valid),
        "enforce_with_check_events": sum(r["mode"] == "enforce" for r in valid),
        "iterations": sum(r["iterations"] for r in loops),
        "iterations_with_check_events": sum(r["iterations"] for r in valid),
        "events": sum(len(r["events"]) for r in loops),
        "tasks": len({(r["task_set"], r["task"]) for r in loops}),
        "models": len({r["model"] for r in loops}),
        "agents": len({r.get("agent", "claude") for r in loops}),
        "stuck_category": sum(r["category"] == "stuck" for r in loops),
        "finishes_category": sum(r["category"] == "finishes" for r in loops),
        "max_iterations": max(r["iterations"] for r in loops),
        "tasks_by_set": dict(sorted(collections.Counter(ts for ts, _ in {(r["task_set"], r["task"]) for r in loops}).items())),
    }
    ids = {n: {r["run_id"] for r in read(out / "data" / f"{n}.jsonl")} for n in sets}
    total["shared_run_ids"] = {f"{a}+{b}": len(ids[a] & ids[b]) for i, a in enumerate(sets) for b in sets[i + 1:]
                               if ids[a] & ids[b]}
    late = [r for r in loops if r["loop"] == "plain" and "baseline" not in r]
    total["late_baseline"] = len(late)
    total["late_baseline_state_equal"] = sum(
        [e["data"]["hash"] for e in r["events"] if e["type"] == "workspace.state"][:2].count(
            [e["data"]["hash"] for e in r["events"] if e["type"] == "workspace.state"][0]) == 2 for r in late)
    if "remedy" in per_set:
        total["remedy_runs"] = per_set["remedy"]["records"]
        total["remedy_loops"] = per_set["remedy"]["loops"]
        total["records"] = total["loop_records"] + total["remedy_runs"]
    if (out / "tasks.jsonl").exists():
        total["task_lines"] = len(read(out / "tasks.jsonl"))
    return {"sets": per_set, "total": total}


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


def card(counts, sets, licence, redactions):
    s, t = counts["sets"], counts["total"]
    loop_sets = [n for n in sets if n != "remedy"]
    files = table(
        ["File", "Records", "Shadow", "Enforce", "Loop runner", "Iterations", "Events", "Check events"],
        [[f"`data/{n}.jsonl`", s[n]["records"], s[n]["shadow"], s[n]["enforce"],
          " + ".join(f"{s[n][k]} {k}" for k in ("plugin", "plain") if s[n][k]),
          s[n]["iterations"], s[n]["events"],
          "none" if not s[n]["check_results"] else
          "yes" if s[n]["with_check_events"] == s[n]["records"] else
          f"in {s[n]['with_check_events']} records"] for n in loop_sets]
        + [["**all loop records**", f"**{t['loop_records']}**", f"**{t['shadow']}**", f"**{t['enforce']}**", "",
            f"**{t['iterations']}**", f"**{t['events']}**", f"in {t['loop_records_with_check_events']} records"]])
    if "remedy" in s:
        files += ("\n\n" + table(
            ["File", "Records", "Loops in them", "Iterations", "Event log"],
            [["`data/remedy.jsonl`", s["remedy"]["records"], s["remedy"]["loops"], s["remedy"]["iterations"],
              "none"]]))
    detail = table(
        ["File", "Models (records)", "Task sets (records)", "Tasks", "Agent tool", "Events dated"],
        [[f"`data/{n}.jsonl`",
          ", ".join(f"{k} {v}" for k, v in s[n]["by_model"].items()),
          ", ".join(f"{k} {v}" for k, v in s[n]["by_task_set"].items()),
          s[n]["tasks"], ", ".join(s[n]["agent_versions"]),
          f"{s[n]['first_event']} to {s[n]['last_event']}"] for n in loop_sets])
    notes = "\n".join(f"- `data/{n}.jsonl`: {SET_NOTE[n]}" for n in sets)
    configs = "\n".join(f"- config_name: {n}\n  data_files: data/{n}.jsonl" for n in sets)
    if (HERE / "card.md.tmpl").exists():
        text = (HERE / "card.md.tmpl").read_text(encoding="utf-8")
    else:
        sys.exit("build: card.md.tmpl is missing")
    if licence:
        licence_yaml = f"license: {licence}"
        licence_text = (f"The corpus is published under `{licence}`. Third-party content keeps its own "
                        "licence: see `THIRD-PARTY-NOTICES.md`.")
    else:
        licence_yaml = "license: other\nlicense_name: undecided"
        licence_text = ("**No licence has been chosen yet. This build is not meant to be published.** "
                        "The choice is the author's; `CORPUS_LICENSE=<id> corpus/build.sh` writes it "
                        "here. Third-party content keeps its own licence whatever is chosen: see "
                        "`THIRD-PARTY-NOTICES.md`.")
    values = {
        "LICENCE_YAML": licence_yaml, "LICENCE_TEXT": licence_text, "CONFIGS": configs,
        "FILES_TABLE": files, "DETAIL_TABLE": detail, "SET_NOTES": notes,
        "N_LOOPS": t["loop_records"], "N_VALID": t["loop_records_with_check_events"],
        "N_R12": t["loop_records_rounds_1_and_2"], "N_SHADOW": t["shadow"], "N_ENFORCE": t["enforce"],
        "N_SHADOW_VALID": t["shadow_with_check_events"], "N_ENFORCE_VALID": t["enforce_with_check_events"],
        "N_INVALID": s.get("round1-invalid", {}).get("records", 0),
        "N_ROUND3": s.get("round3", {}).get("records", 0),
        "N_R123": t["loop_records_rounds_1_to_3"],
        "N_CONFIRM2": s.get("confirm2", {}).get("records", 0),
        "N_CONFIRM2_VALID": s.get("confirm2", {}).get("with_check_events", 0),
        "N_CONFIRM2_TRIAL": s.get("confirm2", {}).get("trial", 0),
        "N_NO_EVENTS": t["loop_records_without_events"],
        "N_CONFIRM2_TASKS": t["tasks_by_set"].get("confirm2", 0),
        "REMEDY_ARMS": ", ".join(f"`{a}` {n}" for a, n in s.get("remedy", {}).get("by_arm", {}).items()),
        "N_REMEDY": t.get("remedy_runs", 0), "N_REMEDY_LOOPS": t.get("remedy_loops", 0),
        "N_RECORDS": t.get("records", t["loop_records"]), "N_TASKS": t["tasks"],
        "N_TASK_LINES": t.get("task_lines", 0), "N_ITER": t["iterations"], "N_EVENTS": t["events"],
        "N_TRIAL": sum(s[n]["trial"] for n in loop_sets),
        "N_R2_PLAIN": s.get("round2", {}).get("plain", 0),
        "N_PILOT_TASKS": t["tasks_by_set"].get("pilot", 0),
        "N_CONFIRM_TASKS": t["tasks_by_set"].get("confirmation", 0),
        "N_OUTSIDE_TASKS": t["tasks_by_set"].get("outside", 0),
        "SHARED_IDS": "; ".join(f"{n} between `{k.split('+')[0]}` and `{k.split('+')[1]}`"
                                for k, n in t["shared_run_ids"].items()) or "none",
        "N_LATE": t["late_baseline"],
        "N_STUCK": t["stuck_category"], "MAX_ITER": t["max_iterations"],
        "REDACT_TEXT": redact_text(redactions),
    }
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    if "{{" in text:
        sys.exit(f"build: card.md.tmpl has a placeholder build.py does not fill: {text[text.index('{{'):][:40]}")
    return text


def redact_text(redactions):
    """The paragraph of the card on what the build replaced. data/runs/ is
    redacted where it is kept (scripts/redact-runs.py, and the exports of the
    later sets apply the same rules), so a build normally replaces nothing;
    the text says what this build did."""
    kinds = "; ".join(what for _, _, _, what in redact.RULES)
    head = (f"An earlier scan of the export found {len(redact.RULES)} kinds of text that the export had let "
            f"through ({kinds}). These passages were replaced by text holding the word `redacted`, in the "
            "export itself (`scripts/redact-runs.py` in the repository, with the rules of `redact.py`), "
            "so the files this build reads already hold the replacements. ")
    if redactions:
        return head + (f"The build applies the same rules again; in this build they still replaced "
                       f"{sum(r['replacements'] for r in redactions)} passage(s) in "
                       f"{len({r['run_id'] for r in redactions})} record(s), listed in `manifest.json` "
                       "(`redactions`).")
    return head + ("The build applies the same rules again and found nothing left to replace "
                   "(`manifest.json`, `redactions`, is empty; `redaction_rules` lists the rules).")


WORDS = {"round1": "RoundOne", "round1-invalid": "Invalid", "round2": "RoundTwo", "round3": "RoundThree",
         "confirm2": "ConfirmTwo", "remedy": "Remedy"}


def numbers_tex(manifest):
    """LaTeX macros for paper/sec-corpus.tex. Macro names have no digits."""
    c, s, t = manifest["counts"], manifest["counts"]["sets"], manifest["counts"]["total"]
    rows = [("corpusLoops", t["loop_records"]), ("corpusLoopsWithChecks", t["loop_records_with_check_events"]),
            ("corpusLoopsRoundsOneTwo", t["loop_records_rounds_1_and_2"]),
            ("corpusLoopsRoundsOneToThree", t["loop_records_rounds_1_to_3"]),
            ("corpusLoopsWithoutEvents", t["loop_records_without_events"]),
            ("corpusRedactionRules", len(manifest["redaction_rules"])),
            ("corpusShadow", t["shadow"]), ("corpusEnforce", t["enforce"]),
            ("corpusShadowWithChecks", t["shadow_with_check_events"]),
            ("corpusEnforceWithChecks", t["enforce_with_check_events"]),
            ("corpusIterations", t["iterations"]), ("corpusIterationsWithChecks", t["iterations_with_check_events"]),
            ("corpusEvents", t["events"]), ("corpusTasks", t["tasks"]), ("corpusModels", t["models"]),
            ("corpusRecords", t.get("records", t["loop_records"])),
            ("corpusRemedyRuns", t.get("remedy_runs", 0)), ("corpusRemedyLoops", t.get("remedy_loops", 0)),
            ("corpusTaskLines", t.get("task_lines", 0)),
            ("corpusRedactedRecords", len({r["run_id"] for r in manifest["redactions"]})),
            ("corpusRedactions", sum(r["replacements"] for r in manifest["redactions"])),
            ("corpusRedactionKinds", len({r["rule"] for r in manifest["redactions"]})),
            ("corpusMaxIterations", t["max_iterations"]),
            ("corpusLateBaseline", t["late_baseline"]),
            ("corpusScanHits", manifest["scan"]["hits"]),
            ("corpusScanStrings", manifest["scan"]["strings"])]
    for name, word in WORDS.items():
        if name not in s:
            continue
        rows.append((f"corpus{word}", s[name]["records"]))
        if name != "remedy":
            rows += [(f"corpus{word}WithChecks", s[name]["with_check_events"]),
                     (f"corpus{word}Shadow", s[name]["shadow"]), (f"corpus{word}Enforce", s[name]["enforce"]),
                     (f"corpus{word}Plain", s[name]["plain"]), (f"corpus{word}Iterations", s[name]["iterations"])]
    out = ["% Written by corpus/build.py (corpus/build.sh). Do not edit: every number in",
           "% sec-corpus.tex comes from here, and this file from corpus/dist/manifest.json.",
           f"% Source: {', '.join(k + ' ' + v['sha256'][:12] for k, v in sorted(manifest['source'].items()))}"]
    out += [f"\\newcommand{{\\{name}}}{{{value}}}" for name, value in rows]
    return "\n".join(out) + "\n"


def state_path(out):
    """What `build` hands to `seal`; beside the output directory, not in it."""
    return out.parent / (out.name + ".build-state.json")


def cmd_build(args):
    out = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    redactions = build_sets(args.src, out, args.sets)
    if not args.no_tasks:
        build_tasks(out)
    shutil.copytree(HERE / "schema", out / "schema")
    shutil.copytree(HERE / "example", out / "example", ignore=shutil.ignore_patterns("__pycache__", "*.jsonl"))
    for name in COPIES:
        shutil.copy(HERE / name, out / name)
    counts = count(out, args.sets)
    licence = os.environ.get("CORPUS_LICENSE", "").strip()
    (out / "README.md").write_text(card(counts, args.sets, licence, redactions), encoding="utf-8")
    state = {"sets": list(args.sets), "redactions": redactions, "counts": counts, "licence": licence or None,
             "source": {f"data/runs/{n}.jsonl": {"sha256": sha256(args.src / f"{n}.jsonl")} for n in args.sets}}
    state_path(out).write_text(json.dumps(state))
    t = counts["total"]
    print(f"build: {t.get('records', t['loop_records'])} records in {len(args.sets)} files, "
          f"{sum(r['replacements'] for r in redactions)} replacement(s) in "
          f"{len({r['run_id'] for r in redactions})} record(s)")


def cmd_seal(args):
    out = args.out
    state_file = state_path(out)
    if not state_file.exists():
        sys.exit("seal: run `build.py build` first")
    state = json.loads(state_file.read_text())
    state_file.unlink()
    report = out / "scan-report.json"
    if not report.exists():
        sys.exit("seal: scan-report.json is missing; the scan has to run between build and seal")
    scan = json.loads(report.read_text())
    if scan["hits"]:
        sys.exit(f"seal: the scan reports {scan['hits']} hit(s); nothing is sealed")
    schema_of = {f"data/{n}.jsonl": "remedy-record.schema.json" if n == "remedy" else "loop-record.schema.json"
                 for n in state["sets"]}
    schema_of["tasks.jsonl"] = "task.schema.json"
    files = {}
    for path in sorted(out.rglob("*")):
        rel = path.relative_to(out).as_posix()
        if not path.is_file() or rel == "manifest.json" or "__pycache__" in rel:
            continue
        info = {"sha256": sha256(path), "bytes": path.stat().st_size}
        if rel in schema_of:
            info["schema"] = schema_of[rel]
            info["records"] = len(read(path))
        files[rel] = info
    manifest = {
        "name": "wiggum-break-loops",
        "format": 1,
        "licence": state["licence"],
        "release_ready": bool(state["licence"]),
        "source": state["source"],
        "counts": state["counts"],
        "redactions": state["redactions"],
        "redaction_rules": [{"rule": r, "replacement": repl, "removes": what}
                            for r, _, repl, what in redact.RULES],
        "scan": {"hits": scan["hits"],
                 "strings": sum(f["strings"] for f in scan["files"].values()),
                 "characters": sum(f["characters"] for f in scan["files"].values()),
                 "allowed": {c: v["allowed"] for c, v in scan["classes"].items()}},
        "files": files,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.numbers:
        args.numbers.write_text(numbers_tex(manifest), encoding="utf-8")
        print(f"seal: wrote {args.numbers.relative_to(ROOT) if args.numbers.is_relative_to(ROOT) else args.numbers}")
    print(f"seal: manifest.json lists {len(files)} files; release_ready: {str(manifest['release_ready']).lower()}")
    if not manifest["release_ready"]:
        print("seal: no licence chosen (CORPUS_LICENSE); this build must not be uploaded", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=("build", "seal"))
    ap.add_argument("--src", type=pathlib.Path, default=ROOT / "data" / "runs")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "dist")
    ap.add_argument("--sets", default=",".join(ALL_SETS),
                    help="comma-separated; default: " + ",".join(ALL_SETS))
    ap.add_argument("--no-tasks", action="store_true", help="leave tasks.jsonl out")
    ap.add_argument("--numbers", type=pathlib.Path, help="seal: write the LaTeX macros of the counts here")
    args = ap.parse_args()
    args.sets = tuple(s for s in args.sets.split(",") if s)
    unknown = [s for s in args.sets if s not in ALL_SETS]
    if unknown or not any(s in LOOP_SETS for s in args.sets):
        sys.exit(f"build: --sets needs at least one of {LOOP_SETS} and nothing but {ALL_SETS}")
    args.sets = tuple(s for s in ALL_SETS if s in args.sets)
    (cmd_build if args.command == "build" else cmd_seal)(args)


if __name__ == "__main__":
    main()
