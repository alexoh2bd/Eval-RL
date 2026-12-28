"""Step 8 tests for BatchBuilder and actor_loss() with tiny PyTorch tensors.

Choose logits with known probabilities. Check the causal shift, prompt and
padding masks, positive and negative gradients, and a repeated prior turn.
Compare accumulated gradients with a direct full-batch calculation.
"""
