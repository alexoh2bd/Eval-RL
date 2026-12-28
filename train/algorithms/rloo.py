"""Step 3. Compute a leave-one-out advantage for each graded attempt.

Plan
    Implement rloo_advantages() as a pure function. Subtract the mean of
    the other valid rewards in the same group from each attempt's reward.

Dependencies
    Python arithmetic and validated group membership. No model required.

Inputs and outputs
    Accept rewards keyed by rollout ID within a single task, initial state
    and policy version. Return one advantage per ID. Require two or more.

Check
    Verify zero sum, equal rewards, mixed signs and invalid group rejection.
"""
