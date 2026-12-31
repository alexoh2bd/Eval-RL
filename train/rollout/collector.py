"""Step 7. Collect independent attempts under one fixed policy version.

Plan
    RolloutCollector.collect_single() runs the agent loop. collect_group()
    builds a RolloutGroup with shared task and environment seed and distinct
    sampling seeds. collect_batch() limits concurrency with asyncio.

Dependencies
    RolloutConfig, InferenceClient, Sandbox, Turn and Trajectory.

Inputs and outputs
    Convert tasks and a policy identifier into grouped trajectories.
    Persist finished attempts as they arrive so failures can be retried.

Check
    Test isolation, concurrency limits, mixed-policy rejection and retries.
"""
