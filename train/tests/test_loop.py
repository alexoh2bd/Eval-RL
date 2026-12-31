"""Step 10 tests for TrainingLoop and RunState using pytest and fake services.

Record phase calls for two batches. Assert inference stops before training,
the second batch uses new weights and restart cannot update a batch twice.
Simulate a failed sandbox and ensure resources are released.
"""
