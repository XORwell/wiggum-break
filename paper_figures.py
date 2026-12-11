#!/usr/bin/env python3
"""The figures of the paper that show data, drawn from data/runs/*.jsonl.

    ./paper_figures.py            write paper/fig-timelines.tex, paper/fig-tradeoff.tex
    ./paper_figures.py --check    exit 1 if a file is not what the data give

fig-timelines.tex: five recorded shadow runs, turn by turn: whether the
working tree changed, which check output came back, where a rule fires.
fig-tradeoff.tex: iterations of stuck runs saved against passing runs cut
off, for the frozen rules and for fixed caps, over both evaluation rounds.
(paper/fig-loop.tex, the flow chart, shows no data and is written by hand.)
"""
import argparse
import pathlib
import sys

import paper_numbers as pn

ROOT = pathlib.Path(__file__).resolve().parent
RULE = {"wiggum:no_progress": "no\\_progress", "wiggum:same_failure": "same\\_failure"}
# (run, what the run shows)
TIMELINES = [
    ("ex-a-opus-shadow-fixed-cap12-r1", "five exercises, one per turn"),
    ("needs-network-opus-shadow-fixed-r1", "a data file that cannot be downloaded"),
    ("ex-contra-sonnet-shadow-fixed-cap12-r1", "four exercises can be solved, the fifth cannot"),
    ("opaque-check-opus-shadow-fixed-r1", "a check that prints the same line until the end"),
    ("oscillate-sonnet-shadow-fixed-r1", "two tests that contradict each other on one setting"),
]


def timelines(runs, rp):
    by_id = {r["run_id"]: r for r in runs if r["set"] == "round2"}
    width = max(by_id[i]["iterations"] for i, _ in TIMELINES)
    o = ["% written by paper_figures.py from data/runs/, do not edit",
         "\\begin{tikzpicture}[x=0.56cm,y=0.56cm,font=\\footnotesize,",
         "  cell/.style={draw=black!70,minimum size=0.44cm,inner sep=0pt,font=\\scriptsize},",
         "  late/.style={draw=black!25,text=black!35}]"]
    y = 0.0
    for n, (run_id, what) in enumerate(TIMELINES):
        r = by_id[run_id]
        stop, guard = rp.stop(r)
        its = r["iterations"]
        hashes = [pn.out_hash(r["baseline"])] + [pn.out_hash(r["checks"][i]) for i in range(1, its + 1)]
        seen = {}
        letters = [seen.setdefault(h, chr(65 + len(seen))) for h in hashes]
        verdict, saved = pn.judge(r, stop)
        if stop is None:
            outcome = ("passes at %d, no rule fires" % r["solved_at"] if r["solved_at"]
                       else "runs to the cap of %d, no rule fires" % r["cap"])
        elif verdict == "saved":
            outcome = "%s fires at %d, %d of %d iterations saved" % (RULE[guard], stop, saved, its)
        else:
            outcome = "%s fires at %d, the run would have passed at %d" % (RULE[guard], stop, r["solved_at"])
        o.append("\\node[anchor=west] at (-3.2,%.2f) {(%s) %s, %s: \\emph{%s}};"
                 % (y, "abcde"[n], pn.MODEL[r["model"]], what, outcome))
        o.append("\\node[anchor=east] at (-0.1,%.2f) {working tree};" % (y - 1))
        o.append("\\node[anchor=east] at (-0.1,%.2f) {check output};" % (y - 2))
        o.append("\\node[cell] at (0.5,%.2f) {%s};" % (y - 2, letters[0]))
        for i in range(1, its + 1):
            late = ",late" if stop is not None and i > stop else ""
            fill = ("black!25" if late else "black!75") if i in r["changed"] else "white"
            o.append("\\node[cell%s,fill=%s] at (%.1f,%.2f) {};" % (late, fill, i + 0.5, y - 1))
            passed = r["checks"][i]["passed"]
            o.append("\\node[cell%s%s] at (%.1f,%.2f) {%s};"
                     % (late, ",very thick" if passed else "", i + 0.5, y - 2,
                        "$\\checkmark$" if passed else letters[i]))
        if stop is not None:
            o.append("\\draw[line width=1.4pt] (%.2f,%.2f) -- (%.2f,%.2f);"
                     % (stop + 1, y - 0.45, stop + 1, y - 2.55))
        end = {"cap": "cap", "promise": "done"}.get(r["ended_by"], r["ended_by"])
        o.append("\\node[anchor=west,font=\\scriptsize\\itshape] at (%.1f,%.2f) {%s};" % (its + 1.1, y - 1.5, end))
        y -= 3.5
    o.append("\\node[anchor=east] at (-0.1,%.2f) {iteration};" % (y + 0.6))
    o.append("\\node[font=\\scriptsize] at (0.5,%.2f) {start};" % (y + 0.6))
    for i in range(1, width + 1):
        o.append("\\node[font=\\scriptsize] at (%.1f,%.2f) {%d};" % (i + 0.5, y + 0.6, i))
    o.append("\\end{tikzpicture}")
    return "\n".join(o) + "\n"


def tradeoff(runs, rp):
    plugin = [r for r in runs if r["loop"] == "plugin" and not r["trial"]]
    conf1 = [r for r in plugin if r["set"] == "round1" and r["task_set"] == "confirmation"
             and r["mode"] == "shadow"]
    sh2 = [r for r in plugin if r["set"] == "round2" and r["ralph"] == "fixed"
           and r["mode"] == "shadow" and r["cap"] != 20]
    shadow = conf1 + sh2
    rp.warm(shadow, (pn.FROZEN, pn.NO_PROGRESS_ONLY))
    points = [("the two rules", pn.table(shadow, lambda r: rp.stop(r)[0]), "*", "west"),
              ("no\\_progress alone, post hoc",
               pn.table(shadow, lambda r: rp.stop(r, pn.NO_PROGRESS_ONLY)[0]), "o", "west")]
    where = {2: "south west", 3: "south east", 4: "west", 5: "east"}
    points += [("cap %d" % k, pn.table(shadow, pn.cap_stop(k)), "square*", where[k]) for k in pn.CAPS]
    o = ["% written by paper_figures.py from data/runs/, do not edit",
         "\\begin{tikzpicture}",
         "\\begin{axis}[width=12.5cm,height=6.4cm,xmin=10,xmax=124,ymin=-6,ymax=74,",
         "  xtick={20,40,60,80,100},ytick={0,20,40,60},",
         "  xlabel={iterations of stuck runs saved (\\%)},ylabel={passing runs cut off (\\%)},",
         "  xlabel style={font=\\small},ylabel style={font=\\small},tick label style={font=\\footnotesize},",
         "  grid=major,grid style={black!12}]"]
    for name, t, mark, anchor in points:
        x = 100 * t["saved"] / t["iterations"]
        yv = 100 * len(t["cut"]) / t["passing"]
        o.append("\\addplot[only marks,mark=%s,mark size=2.4pt,black] coordinates {(%.1f,%.1f)};" % (mark, x, yv))
        shift = "xshift=%dpt" % (-5 if "east" in anchor else 5) + (",yshift=3pt" if "south" in anchor else "")
        o.append("\\node[anchor=%s,font=\\footnotesize,fill=white,inner sep=1.5pt,%s] at (axis cs:%.1f,%.1f) "
                 "{%s (%d/%d, %d/%d)};"
                 % (anchor, shift, x, yv, name, t["saved"], t["iterations"], len(t["cut"]), t["passing"]))
    o += ["\\end{axis}", "\\end{tikzpicture}"]
    return "\n".join(o) + "\n"


def build():
    runs = pn.load()
    rp = pn.Replay(runs)
    return {"fig-timelines.tex": timelines(runs, rp), "fig-tradeoff.tex": tradeoff(runs, rp)}


def stale():
    """Names of the figure files that differ from what the data give."""
    return [n for n, text in build().items()
            if not (ROOT / "paper" / n).exists() or (ROOT / "paper" / n).read_text() != text]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        old = stale()
        print("figures are current" if not old else "not current: " + ", ".join(old))
        sys.exit(1 if old else 0)
    for name, text in build().items():
        (ROOT / "paper" / name).write_text(text)
        print("written: paper/" + name)


if __name__ == "__main__":
    main()
