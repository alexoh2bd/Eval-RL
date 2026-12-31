"""Step 8d. Apply one on-policy update after the inference process exits.

Plan
    PolicyTrainer.train_one_step() compares replayed and recorded log
    probabilities, accumulates gradients over turns and steps once.
    Skip batches with no advantage signal and reject nonfinite gradients.

Dependencies
    ModelLoader, BatchBuilder, advantage estimator, actor_loss and optimizer.

Inputs and outputs
    Accept one policy and its fresh graded batch. Return updated adapter
    state and diagnostics for checkpointing and experiment metrics.

Check
    Confirm a nonzero learning signal changes only trainable parameters.
"""
