"""Population-standardized rewards for one group of comparable rollouts."""

import math
from statistics import fmean, pstdev


def grpo_advantages(rewards: dict[str, float | None]) -> dict[str, float]:
    valid = {key: value for key, value in rewards.items() if value is not None}
    if len(valid) < 2 or not all(map(math.isfinite, valid.values())):
        raise ValueError("GRPO requires at least two finite grades")
    mean, std = fmean(valid.values()), pstdev(valid.values())
    return {key: (value - mean) / (std + 1e-8) for key, value in valid.items()}
