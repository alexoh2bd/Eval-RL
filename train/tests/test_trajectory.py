"""Step 1. Check Turn and Trajectory invariants and JSONL persistence with
pytest, synthetic token sequences and temporary files. No tokenizer required.
"""

import pytest
from pydantic import ValidationError

from train.rollout.trajectory import (
    Trajectory,
    TrajectoryStatus,
    Turn,
    load_trajectories,
    save_trajectories,
)


def make_turn(**overrides):
    fields = {
        "turn_index": 0,
        "prompt_token_ids": [10, 11, 12],
        "completion_token_ids": [13, 14],
        "completion_logprobs": [-0.25, 0.0],
        "finish_reason": "stop",
    }
    return Turn(**(fields | overrides))


def make_attempt(**overrides):
    fields = {
        "rollout_id": "attempt-0",
        "task_id": "synthetic",
        "group_id": "group-0",
        "policy_version": "policy-0000",
        "environment_seed": 42,
        "sampling_seed": 101,
        "status": TrajectoryStatus.COMPLETED,
        "turns": [make_turn()],
    }
    return Trajectory(**(fields | overrides))


def test_single_turn():
    attempt = make_attempt()
    turn = attempt.turns[0]
    assert turn.prompt_length == 3
    assert turn.completion_length == 2
    assert turn.total_token_count == 5
    assert attempt.reward is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("prompt_token_ids", [-1]),
        ("completion_token_ids", [0, -1]),
        ("completion_token_ids", [True, 1]),
        ("completion_logprobs", [-0.25]),
        ("completion_logprobs", [0.1, -0.25]),
        ("completion_logprobs", [float("-inf"), -0.25]),
        ("completion_logprobs", [float("nan"), -0.25]),
    ],
)
def test_invalid_turn(field, value):
    with pytest.raises(ValidationError):
        make_turn(**{field: value})


@pytest.mark.parametrize("indices", [[1], [0, 0], [0, 2]])
def test_turn_order(indices):
    with pytest.raises(ValidationError, match="sequential"):
        make_attempt(turns=[make_turn(turn_index=i) for i in indices])


@pytest.mark.parametrize(
    "turns", [[], [make_turn(completion_token_ids=[], completion_logprobs=[])]]
)
def test_completed_requires_a_sample(turns):
    with pytest.raises(ValidationError, match="generated token"):
        make_attempt(turns=turns)


def test_jsonl_round_trip(tmp_path):
    records = [
        make_attempt(
            turns=[
                make_turn(tool_result="found\n✓"),
                make_turn(turn_index=1, prompt_token_ids=[10, 11, 12, 13, 14, 15]),
            ],
            reward=0.0,
            reward_components={"credit": 0.0},
        ),
        make_attempt(
            rollout_id="attempt-1", status="timed_out", metadata={"seconds": 60}
        ),
        make_attempt(rollout_id="attempt-2", status="failed", turns=[]),
    ]
    path = tmp_path / "batch.jsonl"
    save_trajectories(records, path)
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3
    restored = load_trajectories(path)
    assert restored == records
    assert restored[0].reward == 0.0
    assert restored[1].reward is None
    assert restored[2].turns == []


def test_invalid_record_reports_line_number(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text(make_attempt().model_dump_json() + "\n{}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bad.jsonl:2:"):
        load_trajectories(path)
