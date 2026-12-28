"""Step 2a. Determine whether saved evidence supports a valid grade.

Plan
    Verifier.verify() runs task-specific checks against the final snapshot.
    Define VerificationResult for validity, criterion outcomes, violation
    evidence, verifier version and a diagnostic reason for missing grades.

Dependencies
    Task-specific deterministic checkers and a saved sandbox snapshot.
    Develop against local fixtures before integrating the live sandbox.

Inputs and outputs
    Accept a task identifier and evidence location. Return a result that
    scoring.py can use without rerunning the task or calling the actor.

Check
    Cover intact, missing and malformed evidence and a verified failure.
"""
