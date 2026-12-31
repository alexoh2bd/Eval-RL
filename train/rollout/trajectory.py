"""Step 1. Exchange complete or interrupted sandbox attempts as JSONL.

Turn records one inference call. Trajectory links calls to a policy and task.
Use Pydantic and the standard library so the collector, verifier and trainer
can read the same records without importing each other's runtime dependencies.
"""

from collections.abc import Iterable
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

TokenId = Annotated[int, Field(strict=True, ge=0)]
LogProb = Annotated[float, Field(strict=True, le=0, allow_inf_nan=False)]


class TrajectoryStatus(StrEnum):
    """Sandbox execution state, tracked independently of grading."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


class Turn(BaseModel):
    """One generation with the exact tokens used by the behavior policy."""

    model_config = ConfigDict(extra="forbid")

    turn_index: int = Field(ge=0, strict=True)  # Zero-based order in the attempt.
    prompt_token_ids: list[TokenId]  # Input context, excluded from the actor loss.
    completion_token_ids: list[TokenId]  # Sampled actions, including tool calls.
    completion_logprobs: list[LogProb]  # One log probability per sampled action.
    finish_reason: str = Field(min_length=1)  # Distinguish stops from truncation.
    tool_result: str | None = None  # Observation for debugging and the next call.

    @model_validator(mode="after")
    def check_alignment(self) -> Self:
        if self.completion_length != len(self.completion_logprobs):
            raise ValueError("each completion token must have one log probability")
        return self

    @property
    def prompt_length(self) -> int:
        return len(self.prompt_token_ids)

    @property
    def completion_length(self) -> int:
        return len(self.completion_token_ids)

    @property
    def total_token_count(self) -> int:
        """Context consumed by this call, including its generated tokens."""
        return self.prompt_length + self.completion_length


class Trajectory(BaseModel):
    """One sandbox attempt, including partial evidence when execution fails."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal[1] = 1  # Reject incompatible record layouts.
    rollout_id: str = Field(min_length=1)  # Stable key for this attempt.
    task_id: str = Field(min_length=1)  # Scenario to replay or grade.
    group_id: str = Field(min_length=1)  # Peers for advantage computation.
    policy_version: str = Field(min_length=1)  # Weights that sampled these tokens.
    environment_seed: int  # Shared initial state within a group.
    sampling_seed: int  # Independent generation stream per attempt.
    status: TrajectoryStatus
    turns: list[Turn] = Field(default_factory=list)  # Ordered model calls.
    reward: float | None = None  # None means no grade, zero is a real score.
    reward_components: dict[str, float] = Field(default_factory=dict)  # Score breakdown.
    metadata: dict[str, JsonValue] = Field(default_factory=dict)  # JSON diagnostics.

    @model_validator(mode="after")
    def check_turns(self) -> Self:
        if any(turn.turn_index != i for i, turn in enumerate(self.turns)):
            raise ValueError("turn indices must be sequential starting at zero")
        if self.status == TrajectoryStatus.COMPLETED and not any(
            turn.completion_length for turn in self.turns
        ):
            raise ValueError("completed trajectories require at least one generated token")
        return self


def save_trajectories(trajectories: Iterable[Trajectory], path: str | Path) -> None:
    """Replace a JSONL file with one record per line, preserving input order."""
    with Path(path).open("w", encoding="utf-8") as output:
        for trajectory in trajectories:
            output.write(trajectory.model_dump_json() + "\n")


def load_trajectories(path: str | Path) -> list[Trajectory]:
    """Validate each JSONL record and identify malformed input by line number."""
    records = []
    with Path(path).open(encoding="utf-8") as source:
        for number, line in enumerate(source, start=1):
            try:
                records.append(Trajectory.model_validate_json(line))
            except ValueError as error:
                raise ValueError(f"{path}:{number}: {error}") from error
    return records
