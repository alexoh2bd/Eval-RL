"""Task-level paired statistics (the Day-2 `analysis/statistics.py` plan; it did not
exist yet, so it lives here and can be re-exported from analysis/ later).

The unit of resampling is the task, never the attempt: attempts of one task are
correlated, so resampling them would understate the CI width.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class PairedResult:
    n_tasks: int
    mean_a: float
    mean_b: float
    diff: float  # mean over tasks of (b - a)
    ci_lo: float
    ci_hi: float
    a_ci: tuple[float, float]
    b_ci: tuple[float, float]


def task_means(df: pd.DataFrame, value: str, arm_col: str = "arm", task_col: str = "task") -> pd.DataFrame:
    """Mean of `value` per (task, arm) over attempts -> wide task x arm frame."""
    return df.groupby([task_col, arm_col])[value].mean().unstack(arm_col)


def paired_bootstrap(
    a: np.ndarray,
    b: np.ndarray,
    n_boot: int = 10_000,
    ci: float = 0.95,
    seed: int | None = 0,
) -> PairedResult:
    """Percentile bootstrap CI for mean(b - a), resampling tasks with replacement.

    `a` and `b` are per-task values (already averaged over attempts), aligned by task.
    """
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if a.shape != b.shape:
        raise ValueError("a and b must be aligned per task")
    n = len(a)
    nan = float("nan")
    if n == 0:
        return PairedResult(0, nan, nan, nan, nan, nan, (nan, nan), (nan, nan))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_boot, n))
    ba, bb = a[idx].mean(axis=1), b[idx].mean(axis=1)
    bd = bb - ba
    lo_q, hi_q = (1 - ci) / 2, 1 - (1 - ci) / 2

    def q(x):
        return (float(np.quantile(x, lo_q)), float(np.quantile(x, hi_q)))

    d_lo, d_hi = q(bd)
    return PairedResult(
        n_tasks=n,
        mean_a=float(a.mean()),
        mean_b=float(b.mean()),
        diff=float((b - a).mean()),
        ci_lo=d_lo,
        ci_hi=d_hi,
        a_ci=q(ba),
        b_ci=q(bb),
    )


def paired_by_task(
    df: pd.DataFrame,
    value: str,
    arm_a: str,
    arm_b: str,
    n_boot: int = 10_000,
    seed: int | None = 0,
    arm_col: str = "arm",
    task_col: str = "task",
) -> PairedResult:
    """Average attempts per task and arm, keep tasks present in both arms, bootstrap."""
    sub = df[df[arm_col].astype(str).isin([str(arm_a), str(arm_b)])].dropna(subset=[value])
    wide = task_means(sub.assign(**{arm_col: sub[arm_col].astype(str)}), value, arm_col, task_col)
    if str(arm_a) not in wide or str(arm_b) not in wide:
        return paired_bootstrap(np.array([]), np.array([]), n_boot=n_boot, seed=seed)
    wide = wide[[str(arm_a), str(arm_b)]].dropna()
    return paired_bootstrap(wide[str(arm_a)].to_numpy(), wide[str(arm_b)].to_numpy(), n_boot=n_boot, seed=seed)
