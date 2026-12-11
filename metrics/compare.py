"""Paired per-task comparison of two arms from collect.py output.

Every metric is averaged over attempts within each task, restricted to tasks
present in both arms, and given a task-level bootstrap CI for (B - A).

Accuracy is reported two ways (critique 5, tool uptake confound):
  * ITT: all trials of each arm, whether or not the agent called the tool.
  * conditioned on use: only trials with used_retrieval=True, for an arm that has
    any uptake at all (an arm with no tool, e.g. A0, stays unconditioned). This is
    descriptive, not causal: agents that choose to search differ from ones that don't.

Usage:
    uv run python -m metrics.compare a0.parquet a3.parquet --a A0 --b A3
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from metrics.collect import read_table
from metrics.stats import paired_by_task

# (label, column, scale, fmt)
METRICS = [
    ("pass rate (ITT)", "passed", 1.0, "{:.3f}"),
    ("pass rate | used tool", "passed", 1.0, "{:.3f}"),
    ("tool uptake", "used_retrieval", 1.0, "{:.3f}"),
    ("total $/trial", "total_cost_usd", 1.0, "{:.4f}"),
    ("  agent $/trial", "agent_cost_usd", 1.0, "{:.4f}"),
    ("  backend $/trial", "backend_cost_usd", 1.0, "{:.4f}"),
    ("  build (amort.) $/trial", "amortized_build_cost_usd", 1.0, "{:.4f}"),
    ("agent wall-clock s", "agent_exec_s", 1.0, "{:.1f}"),
    ("trial wall-clock s", "trial_duration_s", 1.0, "{:.1f}"),
    ("retrieval latency s", "retrieval_latency_ms_total", 1e-3, "{:.2f}"),
    ("retrieval calls", "n_retrieval_calls", 1.0, "{:.2f}"),
    ("agent tokens in (k)", "n_input_tokens", 1e-3, "{:.1f}"),
    ("agent tokens out (k)", "n_output_tokens", 1e-3, "{:.1f}"),
    ("turns", "n_turns", 1.0, "{:.1f}"),
]


def condition_on_use(df: pd.DataFrame) -> pd.DataFrame:
    """Keep used_retrieval trials for arms with any uptake; keep other arms whole."""
    uptake = df.groupby("arm")["used_retrieval"].transform("any")
    return df[~uptake | df["used_retrieval"].astype(bool)]


def compare(
    df: pd.DataFrame,
    arm_a: str,
    arm_b: str,
    n_boot: int = 10_000,
    seed: int = 0,
    ci: float = 0.95,
) -> pd.DataFrame:
    df = df.copy()
    df["arm"] = df["arm"].astype(str)
    for col in ("passed", "used_retrieval"):
        df[col] = df[col].astype(float)
    cond = condition_on_use(df)
    rows = []
    for label, col, scale, fmt in METRICS:
        if col not in df:
            continue
        src = cond if label == "pass rate | used tool" else df
        src = src.assign(_v=src[col].astype(float) * scale)
        r = paired_by_task(src, "_v", arm_a, arm_b, n_boot=n_boot, seed=seed)
        rows.append(
            {
                "metric": label,
                f"{arm_a}": fmt.format(r.mean_a),
                f"{arm_b}": fmt.format(r.mean_b),
                "B-A": fmt.format(r.diff),
                f"{int(ci * 100)}% CI (B-A)": f"[{fmt.format(r.ci_lo)}, {fmt.format(r.ci_hi)}]",
                "n_tasks": r.n_tasks,
                "_diff": r.diff,
                "_lo": r.ci_lo,
                "_hi": r.ci_hi,
            }
        )
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tables", nargs="+", type=Path, help="collect.py outputs (.parquet/.csv), concatenated")
    ap.add_argument("--a", required=True, help="baseline arm (A)")
    ap.add_argument("--b", required=True, help="treatment arm (B)")
    ap.add_argument("--n-boot", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--exclude-errored", action="store_true",
                    help="drop trials with a missing reward (default: count as fail, ITT)")
    ap.add_argument("--csv", type=Path, help="also write the table here")
    args = ap.parse_args(argv)

    df = pd.concat([read_table(p) for p in args.tables], ignore_index=True)
    df["arm"] = df["arm"].astype(str)
    if args.exclude_errored:
        df = df[~df["reward_missing"].astype(bool)]
    for arm in (args.a, args.b):
        if arm not in set(df["arm"]):
            raise SystemExit(f"arm {arm!r} not found; arms present: {sorted(set(df['arm']))}")
    sub = df[df["arm"].isin([args.a, args.b])]
    counts = sub.groupby("arm").agg(trials=("task", "size"), tasks=("task", "nunique"),
                                    errored=("reward_missing", "sum"))
    shared = set(sub.loc[sub.arm == args.a, "task"]) & set(sub.loc[sub.arm == args.b, "task"])
    print(counts.to_string())
    print(f"paired tasks: {len(shared)}   bootstrap: {args.n_boot} task resamples, seed {args.seed}")
    if "cost_complete" in sub and not sub["cost_complete"].astype(bool).all():
        n = int((~sub["cost_complete"].astype(bool)).sum())
        print(f"warn: {n} trials have unpriced cost components; $ rows use only priced trials", file=sys.stderr)

    out = compare(df, args.a, args.b, n_boot=args.n_boot, seed=args.seed)
    show = out[[c for c in out.columns if not c.startswith("_")]]
    print(show.to_string(index=False))
    if args.csv:
        out.to_csv(args.csv, index=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
