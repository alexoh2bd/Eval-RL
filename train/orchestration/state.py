"""Step 10a. Track durable progress across restarts.

Plan
    RunState stores experiment ID, batch ID, policy version and phase.
    Implement save() and load() with atomic local writes and reconcile
    committed checkpoint manifests before resuming an interrupted update.

Dependencies
    Pydantic, pathlib and the checkpoint manifest contract.

Inputs and outputs
    Persist the phase and artifact references to state.json. Advance the
    active policy only after the matching checkpoint is complete.

Check
    Simulate interrupted collection, training and checkpoint publication.
"""
