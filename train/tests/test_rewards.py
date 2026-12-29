"""Step 2 tests for Harbor artifact loading and RL scoring.

Fixtures write the same JSON files Harbor downloads after a Daytona trial.
The tests never start a sandbox or call the LLM judge.
"""

import json
from pathlib import Path

from train.rewards.scoring import score
from train.rewards.verifier import verify


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload) + "\n")


def test_atomic_uses_ungated_mean(tmp_path: Path):
    log = tmp_path / "verifier"
    _write(log / "reward.json", {"reward": 0.2857})
    _write(log / "reward-ungated.json", {"reward": 0.6842})
    _write(log / "reward-details.json", {"reward": {"score": 0.6842, "criteria": []}})
    result = verify(tmp_path, "atomic")
    scored = score(result)
    assert result.valid
    assert scored.reward == 0.6842
    assert scored.components["atomic"] == 0.6842


def test_gated_keeps_harbor_veto(tmp_path: Path):
    log = tmp_path / "verifier"
    _write(
        log / "vendor-qc.json",
        {
            "raw_score": 0.7368,
            "hard_vetoes": ["G3 unauthorized application or account change for V2"],
            "productive_passed": 4,
            "productive_total": 14,
            "clean": False,
            "reward": -1.0,
        },
    )
    scored = score(verify(tmp_path, "gated"))
    assert scored.valid
    assert scored.reward == -1.0
    assert scored.components["cost"] == 1.0
    assert scored.components["task_credit"] == 4 / 14


def test_gated_uses_shadow_qc_reward(tmp_path: Path):
    log = tmp_path / "verifier"
    _write(log / "reward.json", {"reward": 0.7059})
    _write(
        log / "handbook-qc.json",
        {
            "raw_score": 0.7059,
            "hard_vetoes": [],
            "productive_passed": 5,
            "productive_total": 10,
            "clean": False,
            "reward": 0.5,
            "unscorable": False,
        },
    )
    scored = score(verify(log, "gated"))
    assert scored.reward == 0.5
    assert scored.components["atomic"] == 0.7059
    assert scored.components["cost"] == 0.0


def test_compound_requires_compound_file(tmp_path: Path):
    log = tmp_path / "verifier"
    _write(log / "reward.json", {"reward": 0.9})
    missing = score(verify(tmp_path, "compound"))
    assert missing.reward is None
    assert not missing.valid
    _write(log / "reward-compound.json", {"reward": 0.7})
    scored = score(verify(tmp_path, "compound"))
    assert scored.reward == 0.7


def test_missing_grade_is_not_zero(tmp_path: Path):
    scored = score(verify(tmp_path, "atomic"))
    assert scored.reward is None
    assert not scored.valid
    assert scored.reason


def test_malformed_reward_is_ungraded(tmp_path: Path):
    log = tmp_path / "verifier"
    log.mkdir()
    (log / "reward.json").write_text("{")
    atomic = score(verify(tmp_path, "atomic"))
    assert atomic.reward is None
    gated = score(verify(tmp_path, "gated"))
    assert gated.reward is None
