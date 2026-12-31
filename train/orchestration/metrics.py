"""Step 10b. Record one comparable metrics entry per policy and batch.

Plan
    MetricsWriter records coverage, reward spread, violations, token counts,
    timings, gradient norm and skipped updates. Keep counts with aggregates.

Dependencies
    Trajectory, RewardResult, trainer diagnostics and JSONL storage.

Inputs and outputs
    Append a metrics.jsonl record keyed by experiment, batch and policy.
    Keep credential values and raw tool output out of metrics.

Check
    Test all-invalid and all-tied groups without treating absent data as zero.
"""
