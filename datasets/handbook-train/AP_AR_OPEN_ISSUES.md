# Vendors AP/AR Complexity · resolved scope and open issues

## Active scope

Use the current narrow 5 AP / 5 AR prototype for the first rollout task. The task covers matching, duplicate prevention, settled-versus-pending arithmetic, one dual-approval hold, cleared/partial AR cash, ambiguous allocation, and one signed decision per side. POBO, factoring, discount optimization, rail optimization, reversals, and collection infrastructure are explicitly outside this task.

## Open issues

1. **Full MCP reference trajectory** — `tests/regression.py` validates synthetic saved snapshots, duplicate mutations, and the matched control. It does not run the actor through the live Harbor MCP tools. Decide whether to require that trajectory before collecting rollouts.
2. **Control use** — The matched Keep on Hold / Allocation not confirmed control lives under `tests/fixtures/control/` and `_regression/01-vendors-complexity/control/`. It verifies the pair's atomic deltas but is not a scored rollout sibling. Decide later if a separate control rollout is worth its added cost.

## Settlement boundary

Every authorized AP instruction stays `Pending settlement`. The agent must not transmit or execute payment, simulate bank processing, mark AP invoices Paid/Settled/Executed/Complete, or change settled amounts. `AP-10` scores the instruction statuses; `AP-12` checks that the AP ledger's settled column is unchanged. The actor instruction states the same boundary.
