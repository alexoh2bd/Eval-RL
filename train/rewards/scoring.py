"""Context: Turn a Harbor verification result into the RL reward scalar.

`scoring.py` sits between `verifier.py` and the trajectory record. It does not
regrade evidence. Invalid grades stay unset so a missing Harbor result is not
trained as zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from train.rewards.verifier import VerificationResult


@dataclass(frozen=True)
class RewardResult:
    """RL reward for one attempt. `reward` is None when grading failed."""

    reward: float | None
    components: dict[str, float] = field(default_factory=dict)
    valid: bool = False
    reason: str | None = None
    verifier_version: str = ""


def score(result: VerificationResult) -> RewardResult:
    """Goals: Select the scalar RL reward for the requested Harbor grade.

    Args:
        result: Output of `verify()`. Invalid results produce no scalar.

    Returns:
        RewardResult with the training reward and diagnostic components.
        Gated rewards keep Harbor's −1 veto. Atomic and compound rewards
        are the judge means Harbor already wrote.
    """
    if not result.valid:
        return RewardResult(
            reward=None,
            valid=False,
            reason=result.reason,
            verifier_version=result.verifier_version,
        )
    reward = {
        "atomic": result.atomic,
        "compound": result.compound,
        "gated": result.gated,
    }[result.reward_type]
    if reward is None:
        return RewardResult(
            reward=None,
            valid=False,
            reason=f"{result.reward_type} reward is missing",
            verifier_version=result.verifier_version,
        )
    components = {"reward": reward}
    if result.atomic is not None:
        components["atomic"] = result.atomic
    if result.compound is not None:
        components["compound"] = result.compound
    if result.gated is not None:
        components["gated"] = result.gated
    if result.task_credit is not None:
        components["task_credit"] = result.task_credit
    if result.cost is not None:
        components["cost"] = result.cost
    if result.clean is not None:
        components["clean"] = float(result.clean)
    return RewardResult(
        reward=reward,
        components=components,
        valid=True,
        verifier_version=result.verifier_version,
    )
