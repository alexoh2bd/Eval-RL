"""Synthetic Harbor job dirs that mimic the real result.json / ATIF trajectory layout."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

T0 = datetime(2026, 11, 4, 18, 0, 0, tzinfo=timezone.utc)


def iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def make_trial(
    job: Path,
    trial_name: str,
    task: str,
    *,
    model: str = "anthropic/claude-sonnet-5-5",
    agent: str = "terminus-2",
    reward: float | None = 1.0,
    cost: float | None = 0.10,
    n_in: int = 1000,
    n_cache: int = 400,
    n_out: int = 100,
    start_min: float = 0.0,
    exec_min: float = 5.0,
    tool_calls: list[tuple[str, dict]] | None = None,
    exception: str | None = None,
) -> Path:
    d = job / trial_name
    (d / "agent").mkdir(parents=True, exist_ok=True)
    start = T0 + timedelta(minutes=start_min)
    exec_start = start + timedelta(seconds=30)
    exec_end = exec_start + timedelta(minutes=exec_min)
    end = exec_end + timedelta(seconds=20)
    result = {
        "task_name": task,
        "trial_name": trial_name,
        "config": {"agent": {"name": agent, "model_name": model, "kwargs": {}}, "job_id": "job-1"},
        "agent_info": {"name": agent, "version": "2.0.0"},
        "agent_result": {
            "n_input_tokens": n_in,
            "n_cache_tokens": n_cache,
            "n_output_tokens": n_out,
            "cost_usd": cost,
            "metadata": {"n_episodes": 3, "api_request_times_msec": [1000.0, 2000.0]},
        },
        "verifier_result": None if reward is None else {"rewards": {"reward": reward}},
        "exception_info": None
        if exception is None
        else {"exception_type": exception, "exception_message": "", "exception_traceback": "", "occurred_at": iso(end)},
        "started_at": iso(start),
        "finished_at": iso(end),
        "environment_setup": {"started_at": iso(start), "finished_at": iso(start + timedelta(seconds=10))},
        "agent_setup": {"started_at": iso(start + timedelta(seconds=10)), "finished_at": iso(exec_start)},
        "agent_execution": {"started_at": iso(exec_start), "finished_at": iso(exec_end)},
        "verifier": {"started_at": iso(exec_end), "finished_at": iso(end)},
    }
    (d / "result.json").write_text(json.dumps(result))
    tool_calls = tool_calls if tool_calls is not None else [("bash_command", {"keystrokes": "ls\n"})]
    steps = [{"step_id": 1, "source": "user", "message": "task"}]
    for i, (name, args) in enumerate(tool_calls, start=2):
        steps.append(
            {
                "step_id": i,
                "source": "agent",
                "message": "",
                "tool_calls": [{"tool_call_id": f"c{i}", "function_name": name, "arguments": args}],
            }
        )
    steps.append({"step_id": len(steps) + 1, "source": "agent", "message": "done", "tool_calls": []})
    traj = {"schema_version": "ATIF-v1.7", "steps": steps, "final_metrics": {}}
    (d / "agent" / "trajectory.json").write_text(json.dumps(traj))
    # job-level result.json must be ignored by the trial finder
    (job / "result.json").write_text(json.dumps({"n_total_trials": 0, "stats": {}}))
    return d


def exec_ts(start_min: float, offset_s: float = 60.0) -> str:
    """A timestamp inside a trial's agent-execution window."""
    return iso(T0 + timedelta(minutes=start_min, seconds=30 + offset_s))


@pytest.fixture
def job(tmp_path: Path) -> Path:
    j = tmp_path / "jobs" / "job1"
    j.mkdir(parents=True)
    return j
