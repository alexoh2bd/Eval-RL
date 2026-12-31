"""Step 0. Exercise TrainConfig through the same YAML loader as the future CLI.

Use pytest temporary files to check overrides without modifying smoke.yaml.
"""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from train.config import load_config

SMOKE = Path(__file__).resolve().parents[1] / "configs" / "smoke.yaml"


def test_smoke_config():
    config = load_config(SMOKE)
    assert config.model.name == "Qwen/Qwen3.5-9B"
    assert config.training.algorithm == "rloo"
    assert config.training.num_batches == 2
    assert config.rollouts_per_batch == 8
    assert config.rollout.concurrency == 4


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("rollout", "temperature", -1),
        ("rollout", "top_p", 0),
        ("rollout", "top_p", 1.1),
        ("rollout", "top_k", -2),
        ("rollout", "attempts_per_task", 1),
        ("rollout", "tasks_per_batch", 0),
        ("rollout", "concurrency", 0),
        ("rollout", "attempts_per_taks", 5),
        ("training", "algorithm", "unknown"),
        ("training", "micro_batch_size", 0),
        ("training", "learning_rate", float("nan")),
        ("lora", "dropout", 1),
    ],
)
def test_invalid_setting(tmp_path, section, key, value):
    settings = yaml.safe_load(SMOKE.read_text(encoding="utf-8"))
    settings[section][key] = value
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(settings), encoding="utf-8")

    with pytest.raises(ValidationError) as exc:
        load_config(path)
    assert exc.value.errors()[0]["loc"] == (section, key)
