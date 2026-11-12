import numpy as np
import pandas as pd
import pytest

from metrics.compare import compare, condition_on_use, main as compare_main
from metrics.stats import paired_bootstrap, paired_by_task


def test_paired_bootstrap_constant_diff():
    a = np.array([0.0, 0.5, 1.0, 0.2])
    r = paired_bootstrap(a, a + 0.25, n_boot=500, seed=1)
    assert r.diff == pytest.approx(0.25)
    assert r.ci_lo == pytest.approx(0.25) and r.ci_hi == pytest.approx(0.25)


def test_paired_bootstrap_deterministic_and_covers():
    rng = np.random.default_rng(0)
    a = rng.random(20)
    b = a + rng.normal(0.1, 0.2, 20)
    r1 = paired_bootstrap(a, b, n_boot=2000, seed=7)
    r2 = paired_bootstrap(a, b, n_boot=2000, seed=7)
    assert r1 == r2
    assert r1.ci_lo < r1.diff < r1.ci_hi


def _df(n_tasks=6, attempts=3, seed=0, used_b=None):
    rng = np.random.default_rng(seed)
    rows = []
    for t in range(n_tasks):
        base = rng.random()
        for k in range(attempts):
            rows.append(dict(task=f"t{t}", arm="A0", attempt=k + 1, passed=rng.random() < base,
                             used_retrieval=False, total_cost_usd=1.0, agent_exec_s=100.0))
            used = True if used_b is None else used_b(t, k)
            rows.append(dict(task=f"t{t}", arm="A3", attempt=k + 1, passed=rng.random() < base + 0.2,
                             used_retrieval=used, total_cost_usd=1.5, agent_exec_s=80.0))
    return pd.DataFrame(rows)


def test_resamples_tasks_not_attempts():
    # Duplicating attempts must not narrow the CI: the unit is the task.
    df = _df(attempts=2)
    dup = pd.concat([df, df.assign(attempt=df.attempt + 2)], ignore_index=True)
    r1 = paired_by_task(df, "passed", "A0", "A3", n_boot=3000, seed=3)
    r2 = paired_by_task(dup, "passed", "A0", "A3", n_boot=3000, seed=3)
    assert r1.n_tasks == r2.n_tasks == 6
    assert (r1.ci_lo, r1.ci_hi) == pytest.approx((r2.ci_lo, r2.ci_hi))


def test_condition_on_use_keeps_toolless_arm():
    df = _df(used_b=lambda t, k: k == 0)
    c = condition_on_use(df)
    assert (c.arm == "A0").sum() == (df.arm == "A0").sum()
    assert (c.arm == "A3").sum() == 6 and c[c.arm == "A3"].used_retrieval.all()


def test_compare_table():
    df = _df(used_b=lambda t, k: t < 3)
    out = compare(df, "A0", "A3", n_boot=500).set_index("metric")
    assert out.loc["total $/trial", "_diff"] == pytest.approx(0.5)
    assert out.loc["agent wall-clock s", "_diff"] == pytest.approx(-20.0)
    assert out.loc["pass rate | used tool", "n_tasks"] == 3
    assert out.loc["pass rate (ITT)", "n_tasks"] == 6
    assert out.loc["tool uptake", "A3"] == "0.500"


def test_compare_cli(tmp_path, capsys):
    p = tmp_path / "x.csv"
    _df().assign(reward_missing=False, cost_complete=True).to_csv(p, index=False)
    assert compare_main([str(p), "--a", "A0", "--b", "A3", "--n-boot", "200"]) == 0
    out = capsys.readouterr().out
    assert "pass rate (ITT)" in out and "paired tasks: 6" in out
    with pytest.raises(SystemExit):
        compare_main([str(p), "--a", "A0", "--b", "nope"])
