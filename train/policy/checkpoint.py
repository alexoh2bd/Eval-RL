"""Step 9. Save a complete training state and export weights for inference.

Plan
    CheckpointManager.save(), restore() and export_for_serving() should
    preserve the frozen base revision and keep the merged serving copy
    separate from the resumable adapter and optimizer state.

Dependencies
    ModelLoader, PyTorch, PEFT and experiment storage.

Inputs and outputs
    Write the policy version, parent batch, adapter, optimizer, RNG state
    and revision metadata. Publish the manifest after files are complete.

Check
    Reload in a fresh process, compare fixed-input log probabilities and
    ensure incomplete checkpoints are skipped during recovery.
"""
