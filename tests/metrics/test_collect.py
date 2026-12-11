import json
import math
from pathlib import Path

import pandas as pd
import pytest

from metrics.collect import collect, flatten_usage, main as collect_main
from tests.metrics.conftest import exec_ts, make_trial

REPO = Path(__file__).resolve().parents[2]


def write_pricing(path: Path, **models) -> Path:
    import yaml

    data = {
        "models": models,
        "backends": {
            "nexus": {"input_per_mtok": 1.0, "output_per_mtok": 4.0, "verified": False},
            "pinecone": {"read_unit_usd": 0.00002, "verified": False},
        },
    }
    path.write_text(yaml.safe_dump(data))
    return path


def test_basic_fields_attempts_and_itt(job):
    make_trial(job, "t1__a", "t1", reward=1.0, start_min=0)
    make_trial(job, "t1__b", "t1", reward=0.0, start_min=10)
    make_trial(job, "t2__a", "t2", reward=None, exception="AgentTimeoutError", start_min=5)
    df = collect([job.parent], arm="A0", verbose=False)
    assert len(df) == 3  # job-level result.json is skipped
    t1 = df[df.task == "t1"].sort_values("started_at")
    assert list(t1.attempt) == [1, 2]
    assert list(t1.passed) == [True, False]
    t2 = df[df.task == "t2"].iloc[0]
    assert t2.reward_missing and not t2.passed and t2.exception_type == "AgentTimeoutError"
    row = df.iloc[0]
    assert row.agent_cost_source == "harbor" and row.agent_cost_usd == pytest.approx(0.10)
    assert row.n_uncached_input_tokens == 600
    assert row.agent_exec_s == pytest.approx(300)
    assert row.trial_duration_s == pytest.approx(350)
    assert row.llm_api_time_s == pytest.approx(3.0)
    assert row.n_turns == 2 and row.n_tool_calls == 1 and row.tool__bash_command == 1


def test_arm_map_and_default_label(job):
    make_trial(job, "t1__a", "t1", model="openai/gpt-6-luna")
    make_trial(job, "t1__b", "t1", model="anthropic/claude-sonnet-5-5")
    df = collect([job], arm_map={"terminus-2__gpt-6-luna": "A3"}, verbose=False)
    assert set(df.arm) == {"A3", "terminus-2__claude-sonnet-5-5"}


def test_pricing_fallback(job, tmp_path):
    make_trial(job, "t1__a", "t1", cost=None, n_in=2_000_000, n_cache=1_000_000, n_out=1_000_000)
    make_trial(job, "t2__a", "t2", cost=None, model="openai/unknown")
    pricing = write_pricing(
        tmp_path / "p.yaml",
        **{"anthropic/claude-sonnet-5-5": {"input_per_mtok": 3.0, "cached_input_per_mtok": 0.3,
                                           "output_per_mtok": 15.0, "verified": False}},
    )
    df = collect([job], arm="A0", pricing_path=pricing, verbose=False).set_index("task")
    assert df.loc["t1", "agent_cost_usd"] == pytest.approx(3.0 + 0.3 + 15.0)
    assert df.loc["t1", "agent_cost_source"] == "pricing_table"
    assert df.loc["t1", "agent_pricing_verified"] == False  # noqa: E712
    assert math.isnan(df.loc["t2", "agent_cost_usd"]) and df.loc["t2", "agent_cost_source"] == "missing"
    assert not df.loc["t2", "cost_complete"]


def test_flatten_usage_variants():
    assert flatten_usage({"backend": "nexus", "usage": {"input_tokens": 10, "output_tokens": 2}}) == {
        "backend": "nexus", "input_tokens": 10, "output_tokens": 2}
    assert flatten_usage({"prompt_tokens": 5, "completion_tokens": 1}) == {"input_tokens": 5, "output_tokens": 1}
    assert flatten_usage({"readUnits": 3}) == {"read_units": 3}
    assert flatten_usage(None) == {}


def _rec(ts, arm="A3", tool="query_context", query="q", **kw):
    r = {"ts": ts, "arm": arm, "tool": tool, "query": query, "k": 5, "latency_ms": 1000,
         "n_results": 5, "result_ids": ["a"], "backend_usage": {}}
    r.update(kw)
    return r


def test_retrieval_join_and_backend_cost(job, tmp_path):
    mcp = "mcp__nexus__query_context"
    # two overlapping (concurrent) trials + one isolated trial
    make_trial(job, "t1__a", "t1", start_min=0, tool_calls=[(mcp, {"query": "alpha docs"})])
    make_trial(job, "t2__a", "t2", start_min=1, tool_calls=[(mcp, {"query": "beta docs"})])
    make_trial(job, "t3__a", "t3", start_min=30, tool_calls=[("bash_command", {"keystrokes": "ls"})])
    nexus = {"backend": "nexus", "usage": {"input_tokens": 1_000_000, "output_tokens": 0}}
    recs = [
        _rec(exec_ts(0, 90), query="alpha docs", backend_usage=nexus),  # overlap -> query match t1
        _rec(exec_ts(0, 95), query="beta docs", backend_usage=nexus),   # overlap -> query match t2
        _rec(exec_ts(0, 96), query="gamma"),                            # overlap, no match -> ambiguous
        _rec(exec_ts(30, 10), query="x", backend_usage={"cost_usd": 0.5}),  # single window -> t3
        _rec(exec_ts(100), query="late"),                               # no window -> unmatched
        _rec("2020-01-01T00:00:00Z", query="keyed", trial_name="t3__a",
             backend_usage={"backend": "pinecone", "read_units": 10}),  # explicit key
    ]
    log = tmp_path / "nexus.jsonl"
    log.write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    # trial-local log file is attributed directly
    (job / "t1__a" / "agent" / "retrieval.jsonl").write_text(
        json.dumps(_rec(exec_ts(0), query="local", backend_usage=nexus)) + "\n")
    pricing = write_pricing(tmp_path / "p.yaml")
    df = collect([job], arm="A3", retrieval_logs=[log], pricing_path=pricing, verbose=False)
    js = df.attrs["join_stats"]
    assert js == {"n_records": 7, "by_trial_file": 1, "by_trial_key": 1, "by_window": 1,
                  "by_query_match": 2, "ambiguous": 1, "unmatched": 1}
    d = df.set_index("task")
    assert d.loc["t1", "n_retrieval_calls_log"] == 2
    assert d.loc["t1", "backend_cost_usd"] == pytest.approx(2.0)  # 2 x 1M tok x $1
    assert d.loc["t1", "retrieval_latency_ms_total"] == 2000
    assert d.loc["t3", "n_retrieval_calls_log"] == 2
    assert d.loc["t3", "backend_cost_usd"] == pytest.approx(0.5 + 10 * 0.00002)
    assert d.loc["t3", "backend_read_units"] == 10
    assert d.loc["t1", "total_cost_usd"] == pytest.approx(0.10 + 2.0)
    assert d["used_retrieval"].all()


def test_unpriced_backend_makes_total_nan(job, tmp_path):
    make_trial(job, "t1__a", "t1")
    (job / "t1__a" / "retrieval.jsonl").write_text(
        json.dumps(_rec(exec_ts(0), tool="mystery", arm="A9", backend_usage={"input_tokens": 5})) + "\n")
    df = collect([job], arm="A3", pricing_path=write_pricing(tmp_path / "p.yaml"), verbose=False)
    assert df.backend_unpriced_calls.iloc[0] == 1
    assert math.isnan(df.total_cost_usd.iloc[0]) and not df.cost_complete.iloc[0]


def test_trajectory_fallback_and_bash_retrieval(job):
    make_trial(job, "t1__a", "t1", tool_calls=[("mcp__rag__search", {"query": "q"}), ("bash_command", {"keystrokes": "ls"})])
    make_trial(job, "t2__a", "t2", tool_calls=[("bash_command", {"keystrokes": "grep -r foo /corpus\n"})])
    make_trial(job, "t3__a", "t3", tool_calls=[("bash_command", {"keystrokes": "make\n"})])
    df = collect([job], arm="A1", bash_retrieval_regex=r"/corpus", verbose=False).set_index("task")
    assert d_eq(df, "n_retrieval_calls", {"t1": 1, "t2": 0, "t3": 0})
    assert d_eq(df, "used_retrieval", {"t1": True, "t2": True, "t3": False})


def d_eq(df, col, expected):
    return all(df.loc[k, col] == v for k, v in expected.items())


def test_amortization(job, tmp_path):
    for i, n in enumerate([3, 1, 0]):
        d = make_trial(job, f"t{i}__a", f"t{i}", start_min=i * 20)
        if n:
            (d / "retrieval.jsonl").write_text(
                "\n".join(json.dumps(_rec(exec_ts(i * 20), tool="grep", backend_usage={})) for _ in range(n)) + "\n")
    p = write_pricing(tmp_path / "p.yaml")
    import yaml
    data = yaml.safe_load(p.read_text())
    data["backends"]["grep"] = {"read_unit_usd": 0.0, "verified": True}
    p.write_text(yaml.safe_dump(data))

    df = collect([job], arm="A3", pricing_path=p, build_costs={"A3": 8.0}, verbose=False).set_index("task")
    assert df.amortized_build_cost_usd.to_dict() == pytest.approx({"t0": 6.0, "t1": 2.0, "t2": 0.0})
    assert df.amortized_build_cost_usd.sum() == pytest.approx(8.0)

    df = collect([job], arm="A3", pricing_path=p, build_costs={"A3": 8.0},
                 lifetime_queries={"A3": 400}, verbose=False).set_index("task")
    assert df.loc["t0", "amortized_build_cost_usd"] == pytest.approx(3 * 8.0 / 400)

    df = collect([job], arm="A3", pricing_path=p, build_costs={"A3": 9.0},
                 amortize_mode="trials", verbose=False)
    assert (df.amortized_build_cost_usd == 3.0).all()


def test_cli_writes_csv_and_parquet(job, tmp_path, capsys):
    make_trial(job, "t1__a", "t1")
    for ext in ("csv", "parquet"):
        out = tmp_path / f"o.{ext}"
        assert collect_main([str(job), "--arm", "A0", "-o", str(out)]) == 0
        back = pd.read_csv(out) if ext == "csv" else pd.read_parquet(out)
        assert len(back) == 1 and back.arm.iloc[0] == "A0"
    assert "pass_rate" in capsys.readouterr().out


REAL_JOB = REPO / "jobs" / "tb16" / "2026-11-04__14-56-22"


@pytest.mark.skipif(not REAL_JOB.exists(), reason="real Harbor job dir not present")
def test_smoke_real_job():
    df = collect([REAL_JOB], arm="A0", verbose=False)
    assert len(df) == 48 and df.task.nunique() == 16
    assert set(df.attempt) == {1, 2, 3}
    # Harbor's own job-level mean reward for this job is 0.4583 (22/48)
    assert df.passed.mean() == pytest.approx(22 / 48)
    assert (df.agent_cost_source == "harbor").all()
    harbor = json.loads((REAL_JOB / "result.json").read_text())["stats"]
    assert df.agent_cost_usd.sum() == pytest.approx(harbor["cost_usd"])
    assert df.n_input_tokens.sum() == harbor["n_input_tokens"]
    assert (df.n_turns > 0).all() and (df.agent_exec_s > 0).all()
