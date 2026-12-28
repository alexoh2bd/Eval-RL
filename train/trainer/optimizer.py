"""Step 8c. Configure and step an adapter-only optimizer.

Plan
    build_optimizer() selects trainable parameters for AdamW. Apply gradient
    clipping once after accumulation. Restore optimizer state on resume.

Dependencies
    TrainingConfig, PyTorch and the adapter model from ModelLoader.

Inputs and outputs
    Use the configured learning rate and norm bound. Expose the optimizer
    to PolicyTrainer and report the gradient norm for each update.

Check
    Verify frozen weights stay fixed and a zero gradient cannot move a
    freshly initialized adapter through an unintended optimizer step.
"""
