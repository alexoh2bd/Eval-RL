"""Step 0. Load a YAML experiment into Pydantic settings before allocating a GPU.

The future CLI passes these sections to the collector, trainer and checkpoint
writer. Keep service credentials and runtime clients outside the config.
"""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, field_validator


class _Settings(BaseModel):
    """Fail early on misspelled keys, nonfinite numbers and incorrect YAML types."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class ExperimentConfig(_Settings):
    """Identify the run and seed its random generators."""

    name: str = Field(min_length=1)
    seed: int = Field(ge=0)


class ModelConfig(_Settings):
    """Share the model and context budget between inference and training."""

    name: str = Field(min_length=1)
    dtype: Literal["bfloat16", "float16", "float32"]
    max_context_length: PositiveInt


class RolloutConfig(_Settings):
    """Group independent attempts and bound sampling and sandbox costs."""

    tasks_per_batch: PositiveInt
    attempts_per_task: int = Field(ge=2)
    concurrency: PositiveInt
    temperature: float = Field(gt=0)
    top_p: float = Field(gt=0, le=1)
    top_k: int
    max_new_tokens_per_turn: PositiveInt
    max_turns: PositiveInt

    @field_validator("top_k")
    @classmethod
    def check_top_k(cls, value: int) -> int:
        if value != -1 and value < 1:
            raise ValueError("top_k must be -1 (disabled) or a positive integer")
        return value


class TrainingConfig(_Settings):
    """Define how to optimize each collected batch."""

    algorithm: Literal["rloo", "grpo"]
    num_batches: PositiveInt
    learning_rate: float = Field(gt=0)
    micro_batch_size: PositiveInt
    optimizer_steps_per_batch: PositiveInt
    max_grad_norm: float = Field(gt=0)
    gradient_checkpointing: bool


class LoRAConfig(_Settings):
    """Control adapter size, scaling and regularization."""

    rank: PositiveInt
    alpha: PositiveInt
    dropout: float = Field(ge=0, lt=1)


class CheckpointConfig(_Settings):
    """Choose whether to persist each intermediate policy."""

    save_every_batch: bool


class TrainConfig(_Settings):
    """Full experiment configuration read by the future loop."""

    experiment: ExperimentConfig
    model: ModelConfig
    rollout: RolloutConfig
    training: TrainingConfig
    lora: LoRAConfig
    checkpoint: CheckpointConfig

    @property
    def rollouts_per_batch(self) -> int:
        """Count all planned attempts, regardless of worker concurrency."""
        return self.rollout.tasks_per_batch * self.rollout.attempts_per_task


def load_config(path: str | Path) -> TrainConfig:
    """Read one YAML file and report invalid settings with their field paths."""
    with Path(path).open(encoding="utf-8") as source:
        return TrainConfig.model_validate(yaml.safe_load(source))
