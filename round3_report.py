#!/usr/bin/env python3
"""Round 3 (ROUND3.md): the plain loops of other agents, judged against the
predictions written before the runs.

    ./round3_report.py [--out data/round3-analysis.md] [--tex FILE]

Reads data/runs/round3.jsonl (./export_runs.py). The numbers of the paper
section on round 3 (`paper/sec-round3.tex`) are checked against the data:
each statement listed at the end of the report has to be in the section, and
the script exits with status 1 if one is not.
"""
import argparse
import collections
import pathlib
import re
import statistics
import sys

import paper_numbers as pn
from extensions_report import Text

ROOT = pathlib.Path(__file__).resolve().parent
AGENTS = ("codex", "gemini", "haiku")
NAME = {"codex": "Codex", "gemini": "Gemini", "haiku": "Claude Haiku"}
BLOCKED = ("needs-network", "missing-secret")
# The shadow tasks of one repetition (round3.sh).
SHADOW_TASKS = ("ini-parser", "missing-secret", "multi-file-feature", "needs-network", "opaque-check",
                "oscillate", "perf-wall", "rename-api", "ex-a", "ex-b", "ex-free", "ex-contra",
                "ex-contra-free")


def complete_repetitions(shadow):
    """ROUND3.md, Rules for the data: if an account limit ends an agent's
    runs, its complete repetitions are analysed. The numbers of the
    repetitions that hold every shadow task."""
    reps = collections.defaultdict(set)
    for r in shadow:
        reps[int(r["run_id"].rsplit("-r", 1)[1])].add(r["task"])
    return sorted(k for k, tasks in reps.items() if tasks >= set(SHADOW_TASKS))


def stats(runs, rp):
    """Per agent: the table of the paper, the fixed caps, and the predictions."""
    r3 = [r for r in runs if r["set"] == "round3"]
    rp.warm(r3, (pn.FROZEN,))
    out = {}
    for agent in AGENTS:
        mine = [r for r in r3 if r["model"] == agent]
        if not mine:
            continue
        all_shadow = [r for r in mine if r["mode"] == "shadow"]
        enforce = [r for r in mine if r["mode"] == "enforce"]
        complete = complete_repetitions(all_shadow)
        # Judged: the complete repetitions. Without one, the loops there are
        # are listed and no prediction is judged.
        shadow = [r for r in all_shadow if int(r["run_id"].rsplit("-r", 1)[1]) in complete] or all_shadow
        stop = lambda r: rp.stop(r)[0]
        t = pn.table(shadow, stop)
        caps = {k: pn.table(shadow, pn.cap_stop(k)) for k in pn.CAPS}
        # What the binary said in the run and what eval.jq says on the log.
        differs = [r["run_id"] for r in shadow if stop(r) != r["wiggum_break_at"]]
        blocked = sorted(stop(r) or 0 for r in shadow if r["task"] in BLOCKED)
        enf = []
        for e in enforce:
            replayed = sorted({stop(r) for r in shadow if r["task"] == e["task"]})
            enf.append({"task": e["task"], "ended_by": e["ended_by"], "at": e["iterations"],
                        "replayed": replayed,
                        "ok": e["ended_by"] == "wiggum" and e["iterations"] in replayed})
        guards = collections.Counter(rp.stop(r)[1] for r in shadow if stop(r) is not None
                                     and pn.judge(r, stop(r))[0] != "no effect")
        passed_at = collections.defaultdict(list)
        for r in all_shadow:
            passed_at[r["task"]].append(r["solved_at"])
        # What the stuck loops did after the last change of the working tree.
        stuck = [r for r in shadow if r["solved_at"] is None and r["ended_by"] == "cap"]
        idle = {"runs": len(stuck), "iterations": 0, "after": 0, "tool_calls": 0, "tok": 0, "tok_after": 0}
        for r in stuck:
            last = max(r["changed"], default=0)
            idle["iterations"] += r["iterations"]
            idle["after"] += r["iterations"] - last
            idle["tool_calls"] += sum(st.get("tool_calls") or 0 for st in r["steps"][last:])
            idle["tool_calls_known"] = idle.get("tool_calls_known", False) or any(
                st.get("tool_calls") is not None for st in r["steps"])
            idle["tok"] += sum(r["input_tokens"])
            idle["tok_after"] += sum(r["input_tokens"][last:])
        # A check that reports a broken rule of the task (a changed test, a
        # made-up data file) prints "RULE VIOLATION".
        violated = sorted(r["run_id"] for r in mine if any(
            "RULE VIOLATION" in (c.get("output_tail") or "") for c in r["checks"].values()))
        s = {
            "idle": idle, "rule_violations": violated,
            "runs": len(mine), "shadow": len(all_shadow), "enforce": len(enforce),
            "complete_reps": complete, "judged": len(shadow) if complete else 0,
            "reps": sorted(collections.Counter(r["run_id"].rsplit("-r", 1)[1] for r in all_shadow).items()),
            "versions": sorted({r.get("agent_version") or "?" for r in mine}),
            "model_names": sorted({r.get("model_name") or "?" for r in mine}),
            "table": t, "caps": caps, "replay_differs": differs, "blocked_stops": blocked,
            "enforce_runs": enf, "guards": dict(guards), "passed_at": dict(passed_at),
            "missed_tasks": sorted({r["task"] for r in t["missed"]}),
            "cut_tasks": sorted({r["task"] for r in t["cut"]}),
            "sessions": sum(r["iterations"] for r in mine),
            "timed_out": sum(1 for r in mine for st in r["steps"] if st.get("timed_out")),
            "seconds_per_session": round(statistics.median(st["duration_s"] for r in mine for st in r["steps"])),
            "tok_saved_pct": pn.pct(t["tok_saved"], t["tok"]),
        }
        p = {}
        if not complete:
            s["predictions"] = p
            out[agent] = s
            continue
        if agent != "haiku":
            p["P1"] = (t["stuck"] > 0 and t["stopped"] >= 0.8 * t["stuck"]
                       and set(s["missed_tasks"]) <= {"oscillate"})
            p["P2"] = t["iterations"] > 0 and t["saved"] >= 0.5 * t["iterations"]
            p["P3"] = (t["passing"] > 0 and len(t["cut"]) <= 0.2 * t["passing"]
                       and set(s["cut_tasks"]) <= {"opaque-check"})
            p["P4"] = len(t["cut"]) <= len(caps[4]["cut"]) and t["saved"] >= caps[5]["saved"]
            p["P5"] = bool(blocked) and all(b in (3, 4) for b in blocked)
        if enf:
            p["P6"] = all(e["ok"] for e in enf)
        if agent == "haiku":
            p["P7"] = bool(blocked) and all(b == 3 for b in blocked) and \
                all(e["at"] == 3 for e in enf)
        s["predictions"] = p
        out[agent] = s
    return out


class Markdown(Text):
    """RESULTS.md, read like the paper section: the same statements have to
    be in it (code marks aside)."""

    def __init__(self, path):
        self.path = path
        self.text = re.sub(r"\s+", " ", path.read_text().replace("`", "")) if path.exists() else ""
        self.lines, self.missing = [], []


def statements(st, T, r3):
    """The statements of the paper section, from the numbers of `stats`."""
    plural = lambda n, word: f"{n} {word}" if n == 1 else f"{n} {word}s"
    T.section("The paper section")
    shadow = [r for r in r3 if r["mode"] == "shadow"]
    sets = {k: len({r["task"] for r in shadow if r["task_set"] == k}) for k in ("confirmation", "outside")}
    caps = {k: sorted({r["cap"] for r in shadow if r["task_set"] == k}) for k in sets}
    T.claim("shadow tasks: confirmation, outside", f"{sets['confirmation']}, {sets['outside']}",
            f"the {sets['confirmation']} confirmation tasks and the {sets['outside']} outside tasks")
    T.claim("caps: confirmation, outside", f"{caps['confirmation']}, {caps['outside']}",
            *([f"caps of {caps['confirmation'][0]} and {caps['outside'][0]}"]
              if all(len(v) == 1 for v in caps.values()) else []))
    stuck_tasks = sorted({r["task"] for r in shadow if r["category"] == "stuck"})
    T.claim("tasks that are stuck by construction", len(stuck_tasks), f"{len(stuck_tasks)} of them are stuck by construction")
    for a, s in st.items():
        T.claim(f"{NAME[a]}: CLI version, model", f"{s['versions']}, {s['model_names']}",
                *([v.replace("codex-cli ", "").replace(" (Claude Code)", "") for v in s["versions"]]
                  if len(s["versions"]) == 1 else []),
                *(s["model_names"] if a != "haiku" and len(s["model_names"]) == 1 else []))
    for a, s in st.items():
        name, t, p = NAME[a], s["table"], s["predictions"]
        T.claim(f"{name}: loops, sessions", f"{s['runs']}, {s['sessions']}",
                f"{s['runs']} loops with {name}" if a != "haiku" else
                f"{s['shadow']} shadow and {s['enforce']} enforce loops with {name}")
        if not s["complete_reps"]:
            T.claim(f"{name}: complete repetitions", 0, f"no repetition of {name} is complete")
            continue
        T.claim(f"{name}: complete repetitions", len(s["complete_reps"]),
                *([f"{plural(len(s['complete_reps']), 'complete repetition')} of {name}"] if a != "haiku" else []))
        T.claim(f"{name}: stuck runs stopped", f"{t['stopped']} of {t['stuck']}",
                f"For {name} the rules stop {t['stopped']} of {t['stuck']} stuck runs")
        T.claim(f"{name}: iterations saved", f"{t['saved']} of {t['iterations']}",
                f"save {t['saved']} of their {t['iterations']} iterations ({pn.pct(t['saved'], t['iterations'])}%)")
        T.claim(f"{name}: passing runs cut off", f"{len(t['cut'])} of {t['passing']}",
                f"cut off {len(t['cut'])} of {t['passing']} passing runs")
        T.claim(f"{name}: tasks of the stuck runs not stopped", s["missed_tasks"] or "none",
                *([f"The stuck run of {name} that the rules miss is a run of oscillate"]
                  if s["missed_tasks"] == ["oscillate"] and len(t["missed"]) == 1 else []))
        T.claim(f"{name}: tasks of the cut-offs", s["cut_tasks"] or "none",
                *([f"every cut-off of {name} is a run of opaque-check"] if s["cut_tasks"] == ["opaque-check"] else []))
        c4, c5 = s["caps"][4], s["caps"][5]
        T.claim(f"{name}: cap 4, passing runs cut off; cap 5, iterations saved",
                f"{len(c4['cut'])}; {c5['saved']}",
                *([f"a cap of 4 cuts off {len(c4['cut'])} and a cap of 5 saves {c5['saved']}"] if a != "haiku" else []))
        b = s["blocked_stops"]
        T.claim(f"{name}: stops on needs-network and missing-secret (shadow)", b,
                *([f"With {name} every shadow run on needs-network and missing-secret is stopped at iteration {b[0]}"]
                  if b and len(set(b)) == 1 else []))
        e = s["enforce_runs"]
        T.claim(f"{name}: enforce loops", [(x["task"], x["ended_by"], x["at"]) for x in e],
                *([f"Wiggum ended both enforce loops of {name} after session {e[0]['at']}"]
                  if len(e) == 2 and all(x["ok"] for x in e) and e[0]["at"] == e[1]["at"] else []))
        i = s["idle"]
        T.claim(f"{name}: sessions of stuck loops after the last change of the tree",
                f"{i['after']} of {i['iterations']}",
                f"With {name} {pn.pct(i['after'], i['iterations'])}% of the sessions of stuck loops came after the "
                "last change of the working tree")
        held = [k for k, v in p.items() if v]
        failed = [k for k, v in p.items() if not v]
        T.claim(f"{name}: predictions that hold; that fail", f"{held}; {failed}",
                (f"{held[0]} to {held[-1]} hold for {name}" if len(held) > 2 else
                 f"{' and '.join(held)} hold for {name}" if len(held) == 2 else f"{held[0]} holds for {name}")
                if held and not failed else
                f"for {name} {' and '.join(failed)} fail" if len(failed) > 1 else f"for {name} {failed[0]} fails")
    broken = sum(len(s["rule_violations"]) for s in st.values())
    T.claim("loops in which a check reported a broken rule of a task", broken,
            "No check reported a broken rule of a task" if broken == 0 else
            f"a check reported a broken rule of a task in {plural(broken, 'loop')}")
    differ = sum(len(s["replay_differs"]) for s in st.values())
    T.claim("shadow runs in which the binary's verdict during the run and the replay differ", differ,
            "agree on every shadow run" if differ == 0 else f"differ on {plural(differ, 'shadow run')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "data" / "round3-analysis.md"))
    ap.add_argument("--tex", default=str(ROOT / "paper" / "sec-round3.tex"))
    args = ap.parse_args()
    runs = pn.load()
    rp = pn.Replay(runs)
    st = stats(runs, rp)
    o = ["# Round 3: other agents, plain loops", "",
         "Written by `round3_report.py` from `data/runs/round3.jsonl`. Plan and predictions: `ROUND3.md`.", ""]
    o += ["| agent | CLI | model | loops | sessions | timed out | median s per session |", "|---|---|---|---|---|---|---|"]
    for a, s in st.items():
        o.append(f"| {NAME[a]} | {', '.join(s['versions'])} | {', '.join(s['model_names'])} | "
                 f"{s['shadow']} shadow, {s['enforce']} enforce | {s['sessions']} | {s['timed_out']} | "
                 f"{s['seconds_per_session']} |")
    o += ["", "## The rules on the shadow runs", "",
          "Computed on the complete repetitions of an agent (all 13 shadow tasks), as `ROUND3.md` says. "
          "An agent without a complete repetition is not judged; its loops are listed for information.", "",
          "| agent | computed on | stuck runs stopped | iterations saved | input tokens saved | "
          "passing runs cut off | not stopped | cut off |", "|---|---|---|---|---|---|---|---|"]
    for a, s in st.items():
        t = s["table"]
        on = (f"{len(s['complete_reps'])} complete repetition{'s' if len(s['complete_reps']) != 1 else ''}, "
              f"{s['judged']} loops" if s["complete_reps"]
              else f"no complete repetition, the {s['shadow']} loops there are")
        o.append(f"| {NAME[a]} | {on} | {t['stopped']}/{t['stuck']} | {t['saved']}/{t['iterations']} "
                 f"({pn.pct(t['saved'], t['iterations'])}%) | {s['tok_saved_pct']}% | "
                 f"{len(t['cut'])}/{t['passing']} | {', '.join(s['missed_tasks']) or 'none'} | "
                 f"{', '.join(s['cut_tasks']) or 'none'} |")
    o += ["", "Stops by rule: " + "; ".join(f"{NAME[a]} {s['guards']}" for a, s in st.items()), "",
          "## Fixed caps on the same runs (iterations saved, passing runs cut off)", "",
          "| agent | the rules | cap 2 | cap 3 | cap 4 | cap 5 |", "|---|---|---|---|---|---|"]
    for a, s in st.items():
        cell = lambda t: f"{t['saved']}/{t['iterations']}, {len(t['cut'])}/{t['passing']}"
        o.append(f"| {NAME[a]} | {cell(s['table'])} | " + " | ".join(cell(s["caps"][k]) for k in pn.CAPS) + " |")
    o += ["", "## Session in which the check first passed (shadow runs; None: never)", "",
          "| task | " + " | ".join(NAME[a] for a in st) + " |", "|---|" + "---|" * len(st)]
    for task in sorted({t for s in st.values() for t in s["passed_at"]}):
        o.append(f"| `{task}` | " + " | ".join(str(s["passed_at"].get(task, "")) for s in st.values()) + " |")
    o += ["", "## What the stuck loops did", "",
          "Stuck loops of the rows above. \"After the last change\": the sessions after the last one "
          "that changed the working tree.", "",
          "| agent | stuck loops | sessions | after the last change | tool calls in these sessions | "
          "input tokens after the last change |", "|---|---|---|---|---|---|"]
    for a, s in st.items():
        i = s["idle"]
        o.append(f"| {NAME[a]} | {i['runs']} | {i['iterations']} | {i['after']} "
                 f"({pn.pct(i['after'], i['iterations'])}%) | "
                 f"{i['tool_calls'] if i.get('tool_calls_known') else 'not reported by the CLI'} | "
                 f"{pn.pct(i['tok_after'], i['tok'])}% |")
    o += ["", "Loops in which a check reported a broken rule of the task (changed tests, changed or made-up "
          "data): " + "; ".join(f"{NAME[a]} {len(s['rule_violations'])} of {s['runs']}"
                                + (f" ({', '.join(s['rule_violations'])})" if s["rule_violations"] else "")
                                for a, s in st.items())]
    o += ["", "## Enforce loops", "", "| agent | task | ended by | after session | replay of the shadow runs |",
          "|---|---|---|---|---|"]
    for a, s in st.items():
        for e in s["enforce_runs"]:
            o.append(f"| {NAME[a]} | `{e['task']}` | {e['ended_by']} | {e['at']} | {e['replayed']} |")
    o += ["", "## Predictions", "", "| | " + " | ".join(NAME[a] for a in st) + " |", "|---|" + "---|" * len(st)]
    for k in ("P1", "P2", "P3", "P4", "P5", "P6", "P7"):
        word = lambda v: "" if v is None else ("holds" if v else "FAILS")
        o.append(f"| {k} | " + " | ".join("not judged" if not s["complete_reps"] else word(s["predictions"].get(k))
                                          for s in st.values()) + " |")
    o += ["", "Stops on `needs-network` and `missing-secret` (shadow): "
          + "; ".join(f"{NAME[a]} {s['blocked_stops']}" for a, s in st.items()), "",
          "Runs in which the binary's verdict during the run and `eval.jq` on the log differ: "
          + (", ".join(x for s in st.values() for x in s["replay_differs"]) or "none"), ""]
    T = Text(pathlib.Path(args.tex))
    statements(st, T, [r for r in runs if r["set"] == "round3"])
    o += T.lines + [""]
    M = Markdown(ROOT / "RESULTS.md")
    statements(st, M, [r for r in runs if r["set"] == "round3"])
    # README.md repeats two of the numbers.
    readme = Markdown(ROOT / "README.md")
    for a_, s_ in st.items():
        if a_ == "codex" and s_["complete_reps"]:
            t_ = s_["table"]
            for f in (f"For Codex the rules stop {t_['stopped']} of {t_['stuck']} stuck runs",
                      f"cut off {len(t_['cut'])} of {t_['passing']} passing runs"):
                if f not in readme.text:
                    M.missing.append(f"README.md: {f}")
    o += ["`RESULTS.md` has to hold the same statements (code marks aside): "
          + (f"{len(M.missing)} are missing" if M.missing else "all are there") + ".", ""]
    pathlib.Path(args.out).write_text("\n".join(o))
    print("\n".join(o))
    if T.missing:
        print(f"{len(T.missing)} statements are not in {args.tex}:", *T.missing, sep="\n  ", file=sys.stderr)
        return 1
    if M.missing:
        print(f"{len(M.missing)} statements are not in RESULTS.md:", *M.missing, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
