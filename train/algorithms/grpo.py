"""After step 10. Compare GRPO with the tested RLOO baseline.

Plan
    Implement grpo_advantages() to center and scale within one group.
    Add a clipped surrogate using per-token policy ratios in loss.py.

Dependencies
    Validated group rewards, behavior log probabilities and PyTorch for
    the differentiable loss. Keep advantage math independently testable.

Inputs and outputs
    Map valid rollout IDs to normalized advantages. Set constant groups
    to zero and report how many groups contribute to each update.

Check
    Verify finite results for equal rewards and unit ratios before training.
"""
