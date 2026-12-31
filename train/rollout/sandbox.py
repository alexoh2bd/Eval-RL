"""Step 6. Run one isolated task attempt and collect evidence for grading.

Plan
    Sandbox.start(), execute_tool(), snapshot() and close() wrap the
    environment lifecycle. Always release the sandbox on failure or timeout.

Dependencies
    Harbor and Daytona adapters. Check endpoint access before enabling
    in-sandbox inference. Keep verifier credentials outside the actor.

Inputs and outputs
    Accept a task, initial seed and actions. Return observations and a
    saved final state for rewards.verifier.Verifier.

Check
    Test seeded startup, observation capture, snapshot and cleanup.
"""
