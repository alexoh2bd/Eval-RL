"""Step 8a. Compute the actor loss for sampled assistant tokens.

Plan
    Implement actor_loss() to gather causal next-token log probabilities,
    mask prompt and padding positions, then weight the completion sum by
    the trajectory advantage. Average over trajectories across the batch.

Dependencies
    PyTorch and the aligned tensors prepared by trainer.batch.

Inputs and outputs
    Take logits, token IDs, completion masks and advantages. Return a
    differentiable scalar. Preserve the behavior log probabilities for
    replay diagnostics and the later GRPO ratio.

Check
    Verify the first completion token's alignment and zero masked gradients.
"""
