"""Step 10c. Run a synchronous collect, verify, update and reload cycle.

Plan
    TrainingLoop.run() starts serving, collects groups, persists grades,
    stops serving, trains, saves a checkpoint and reloads for the next batch.
    resume() uses the last durable state to avoid repeating an update.

Dependencies
    TrainConfig, PolicyServer, RolloutCollector, Verifier, PolicyTrainer,
    CheckpointManager, RunState and MetricsWriter.

Inputs and outputs
    Convert a run config and optional saved state into versioned batches,
    policy checkpoints and metrics. Ensure cleanup on exceptions.

Check
    Use fakes to exercise two batches and a crash after checkpoint creation.
"""
