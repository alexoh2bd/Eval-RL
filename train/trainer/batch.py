"""Step 8b. Prepare each recorded call for teacher-forced training.

Plan
    BatchBuilder validates grading and policy versions before packing
    each Turn. TrainingBatch keeps rollout IDs for advantage lookup.
    Include prior responses as context only when they appear in a prompt.

Dependencies
    Trajectory, Turn, TrainingConfig and PyTorch.

Inputs and outputs
    Convert grouped, graded trajectories into prompt-plus-completion IDs,
    attention and completion masks, and aligned behavior log probabilities.

Check
    Verify padding and tool results contribute no actor loss, and no
    assistant action contributes twice when prior turns recur in prompts.
"""
