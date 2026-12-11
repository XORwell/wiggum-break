#!/usr/bin/env python3
"""Token and cost estimate for a small real run of the Inspect port, from the
token counts of the study's recorded loops. Calls no model.

    python3 estimate_cost.py [--in-price USD_PER_MTOK] [--out-price USD_PER_MTOK]
                             [--fixed-tokens N] [--max-turns N] [--runs N]

Basis: the plain loops of round 3 with Claude Haiku on the confirmation set
(data/runs/round3.jsonl: 8 tasks x 1 run, shadow mode, cap 8). They are the
recorded loops closest to this port: a fresh session per iteration, the same
prompt each time, `wiggum step` after each one. Their agent was Claude Code,
whose requests carry a large fixed prompt, so two figures are printed:

  as recorded   the input and output tokens of those 8 loops as they are.
                Input counts every request in full, cache reads included.
                An upper bound for this port on a model that behaves alike.
  rescaled      the same loops with Claude Code's fixed request size replaced
                by this port's. The recorded input of an iteration with n
                model calls is fitted as  n*F + G*n*(n-1)/2  (F: tokens every
                request carries, G: growth of the context per call), then F
                is replaced by --fixed-tokens (default 440: the system
                prompt, the three tools and the task prompt of this port, as
                Inspect's mock model counts them). A session is cut at
                --max-turns model calls (default 30, the port's default; the
                recorded sessions had no such limit) and its output tokens
                are scaled with the calls that remain.

Prices are parameters, per million tokens, with no default: this script does
not know current prices. Without them only tokens are printed. A provider's
cache discount is not modelled; every input token is priced at --in-price.
The cost the Claude Code CLI reported for the recorded loops is printed for
completeness only: they ran on a subscription login, and the figure is far
below any per-token price times the recorded tokens, so it is no basis.
"""

import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def basis():
    rows = [json.loads(line) for line in (ROOT / "data/runs/round3.jsonl").read_text().splitlines()]
    return [
        r
        for r in rows
        if r["agent"] == "claude"
        and r["task_set"] == "confirmation"
        and r["mode"] == "shadow"
        and not r["trial"]
    ]


def fit(points):
    """Least squares for input = F*n + G*n*(n-1)/2 over (n, input) points:
    (F, G, R^2)."""
    a = [(n, n * (n - 1) / 2) for n, _ in points]
    y = [v for _, v in points]
    s11 = sum(x1 * x1 for x1, _ in a)
    s12 = sum(x1 * x2 for x1, x2 in a)
    s22 = sum(x2 * x2 for _, x2 in a)
    b1 = sum(x1 * v for (x1, _), v in zip(a, y))
    b2 = sum(x2 * v for (_, x2), v in zip(a, y))
    det = s11 * s22 - s12 * s12
    f = (b1 * s22 - b2 * s12) / det
    g = (s11 * b2 - s12 * b1) / det
    mean = sum(y) / len(y)
    ss_res = sum((v - (f * x1 + g * x2)) ** 2 for (x1, x2), v in zip(a, y))
    ss_tot = sum((v - mean) ** 2 for v in y)
    return f, g, 1 - ss_res / ss_tot


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--in-price", type=float, help="USD per million input tokens")
    ap.add_argument("--out-price", type=float, help="USD per million output tokens")
    ap.add_argument("--fixed-tokens", type=int, default=440)
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--runs", type=int, default=1, help="runs per task (Inspect: --epochs)")
    a = ap.parse_args()

    runs = basis()
    steps = [s for r in runs for s in r["steps"]]
    tasks = sorted({r["task"] for r in runs})
    assert len(runs) == len(tasks) == 8, "expected one run of each of the 8 confirmation tasks"
    iterations = len(steps)
    calls = sum(s["num_turns"] for s in steps)
    t_in = sum(s["input_tokens"] for s in steps)
    t_out = sum(s["output_tokens"] for s in steps)
    f, g, r2 = fit([(s["num_turns"], s["input_tokens"]) for s in steps])
    capped = [(min(s["num_turns"], a.max_turns), s) for s in steps]
    rescaled_in = sum(a.fixed_tokens * n + g * n * (n - 1) / 2 for n, _ in capped)
    rescaled_out = sum(s["output_tokens"] * n / s["num_turns"] for n, s in capped)
    by_task = {r["task"]: sum(s["input_tokens"] for s in r["steps"]) for r in runs}
    top = max(by_task, key=by_task.get)

    print(f"basis: {len(runs)} loops ({', '.join(tasks)}), Claude Haiku, shadow, cap 8")
    print(
        f"  iterations {iterations}, model calls {calls} ({calls / iterations:.1f} per iteration)"
    )
    print(
        f"  input tokens per iteration: mean {t_in / iterations:,.0f}; output: {t_out / iterations:,.0f}"
    )
    print(f"  fit input = F*n + G*n(n-1)/2: F = {f:,.0f}, G = {g:,.0f}, R^2 = {r2:.2f}")
    print(f"  largest task: {top}, {by_task[top] / t_in:.0%} of the recorded input")
    print(
        f"  cost the CLI reported for these loops: {sum(r['cost_usd'] or 0 for r in runs):.2f} USD"
    )
    print()
    print(f"estimate for 8 tasks x {a.runs} run(s):")
    for name, tin, tout in (
        ("as recorded", t_in, t_out),
        ("rescaled", rescaled_in, rescaled_out),
    ):
        tin, tout = tin * a.runs, tout * a.runs
        line = f"  {name:<12} input {tin:>12,.0f}   output {tout:>9,.0f}"
        if a.in_price is not None and a.out_price is not None:
            line += f"   {(tin * a.in_price + tout * a.out_price) / 1e6:>7.2f} USD"
        print(line)
    if a.in_price is None or a.out_price is None:
        print("  (no prices given: --in-price and --out-price, USD per million tokens)")


if __name__ == "__main__":
    main()
