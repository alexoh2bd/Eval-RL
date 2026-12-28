"""Step 2b. Convert verified outcomes into trajectory reward fields.

Plan
    Define RewardResult and score(). Preserve productive task credit,
    violation, clean completion, validity and verifier version separately.

Dependencies
    VerificationResult from verifier.py and the Trajectory reward fields.

Inputs and outputs
    For valid evidence use fractional task credit, with -1 for a confirmed
    prohibited action. Leave the scalar unset on unresolved grading errors.

Check
    Compare partial credit, confirmed veto, genuine zero and missing grade.
"""
