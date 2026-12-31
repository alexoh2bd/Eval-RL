"""Harbor artifact grading for the training loop.

`verify()` loads atomic, compound, or gated files from a finished trial.
`score()` turns that result into the RL reward. Neither module reruns the judge.
"""

from train.rewards.scoring import RewardResult, score
from train.rewards.verifier import RewardType, VerificationResult, verify

__all__ = [
    "RewardResult",
    "RewardType",
    "VerificationResult",
    "score",
    "verify",
]
