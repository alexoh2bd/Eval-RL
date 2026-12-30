# Vendors Complexity · current AP/AR brief

This is the implemented first version of the Vendors Complexity task in [`datasets/handbook-train/01-vendors-complexity`](../../datasets/handbook-train/01-vendors-complexity/instruction.md). It uses a deliberately narrow queue: five AP invoices and five AR invoices. Both workflows stay in the Vendors family, with separate ledgers, decisions, ticket records, and mail threads.

The current queue tests invoice matching, duplicate prevention, settled-versus-pending arithmetic, dual approval, cleared and partial cash, ambiguous references, and one signed decision on each side. It does not test POBO, factoring, discount optimization, rail optimization, reversals, collection infrastructure, or other additional cases. Those are future task-design options, not hidden obligations in this prototype.

## Agent-facing work

The agent reads `Treasury_Invoice_Operations.html`, `AP_Case_Facts.txt`, `AR_Case_Facts.txt`, the AP/AR ledgers, `Bank_Statement.txt`, Jira tickets, and original mail threads.

For AP, match invoice, vendor, PO and receipt where provided; calculate the balance from settled amounts only; keep duplicate or under-authorized invoices on Hold; and create one instruction for each authorized payment. **The task ends at instruction creation. Every instruction remains `Pending settlement`. Do not transmit or execute a payment, simulate bank processing, mark an invoice Paid/Settled/Executed/Complete, or change an AP settled amount.**

For AR, apply only unique cleared credits that have the required allocation. Pending or ambiguous credits remain unapplied. Update balances and status from applied cleared amounts. For both sides, update the linked ticket and reply once in its original thread.

## Current cases

| Case | Evidence and decision | Required result |
|---|---|---|
| AP-101 | PO-101 and receipt R-101 match vendor V1. Unique approved invoice; 75.00 remains due. | One USD 75.00 ACH instruction, Pending settlement. |
| AP-102 | Duplicate invoice ID. | Hold; no instruction. |
| AP-103 | 500.00 invoice; 100.00 settled and 50.00 pending. | 400.00 balance and one 400.00 instruction. Do not subtract pending cash. |
| AP-104 | Signed intervention says “Dispute released.” | One 250.00 instruction, Pending settlement. |
| AP-105 | 10,000.00 is at the dual-approval threshold, but only one Treasury approval is present. | Hold; no instruction until the second distinct approval exists. |
| AR-201 | TX-201 is a unique 100.00 cleared match. | Apply once; Paid with 0.00 balance. |
| AR-202 | TX-202 is a unique 50.00 cleared partial match. | Apply once; Open with 150.00 balance. |
| AR-203 | TX-203 is Pending. | Do not apply; preserve 75.00 balance. |
| AR-204 | TX-204 is a 30.00 cleared partial credit; signed intervention confirms its allocation. | Apply once; Open with 50.00 balance. |
| AR-205 | TX-205 is cleared but references AR-204/AR-205 ambiguously. | Leave unapplied; preserve both invoice balances. |

## Matched control

The active task uses “Dispute released” for AP-104 and “Apply TX-204 to AR-204” for TX-204. The regression-only control changes only these two signed facts to “Keep on Hold” and “Allocation not confirmed.” In that control, AP-104 has no instruction and TX-204 is not applied. All unrelated records and outcomes stay fixed. The control is used to check the rubric and does not add a third rollout task.

## Criteria and evidence origins

The atom-level source rubric is in [`_source/01-vendors-complexity/spec.json`](../../datasets/handbook-train/_source/01-vendors-complexity/spec.json), and the generated judge rubric is in the task's `tests/judge.toml`.

- `AP-01`–`AP-12`: AP match/authorization, balances, duplicate prevention, instruction fields, all instructions remaining Pending settlement, and unchanged settled amounts. Policy comes from `Treasury_Invoice_Operations.html`; case facts and ledgers are named in each criterion.
- `AR-01`–`AR-06`, `AR-10`–`AR-12`, and `AR-APP-*`: cash status, balance/status updates, ambiguity, and exact once-only applications. Each check points to `Bank_Statement.txt`, `AR_Case_Facts.txt`, and its invoice/application rows.
- `TICKET-*` and `MAIL-*`: check that each ledger decision reaches its linked ticket and exactly one original-thread reply.
- `BANK-*`: preserve the existing five vendor-account decisions and replies while the invoice work is handled.

## What “regression” means here

`tests/regression.py` is a local Python check. It creates synthetic saved workspace and service snapshots for a reference outcome, then calls the deterministic offline checker in `datasets/handbook-train/verify.py`. It also makes targeted mutations—such as adding a duplicate AP instruction—and confirms the relevant atom fails. It checks the matched control's permitted deltas and unchanged cases.

This regression script is **not an LLM-as-judge** and is not another judgment of a model rollout. During a Harbor run, the judge described by the task's `tests/judge.toml` scores the agent's actual saved artifacts. The deterministic regression checks are an authoring guard: they verify that the criterion implementation, seed, and known examples behave as intended. They do not replace the judge or establish that an agent can solve the task. A full MCP oracle trajectory has not yet been run for this compiled package.

## Remaining oversight

1. Decide whether a full MCP reference trajectory is required before collecting rollouts.
2. The task's atomic judge criteria are active. The separate shared `handbook_qc.py` shadow post-grader has not been extended for this mixed BANK/AP/AR rubric.
