"""Step 3. Compute a leave-one-out advantage for each graded attempt.

Plan
    Implement rloo_advantages() as a pure function. Subtract the mean of
    the other valid rewards in the same group from each attempt's reward.

Dependencies
    Python arithmetic and validated group membership. No model required.

Inputs and outputs
    Accept rewards keyed by rollout ID within a single task, initial state
    and policy version. Return one advantage per ID. Require two or more.

Check
    Verify zero sum, equal rewards, mixed signs and invalid group rejection.
"""

from __future__ import annotations


def rloo_advantages(rewards: dict[str, float | None]) -> dict[str, float]:
    """Return leave-one-out advantages for the graded rollouts in one group.

    Missing grades stay out of the peer mean and receive no advantage.
    """
    valid = {
        rollout_id: reward
        for rollout_id, reward in rewards.items()
        if reward is not None
    }
    k = len(valid)
    if k < 2:
        raise ValueError("RLOO requires at least two graded rewards")

    total = sum(valid.values())
    return {
        rollout_id: reward - (total - reward) / (k - 1)
        for rollout_id, reward in valid.items()
    }
