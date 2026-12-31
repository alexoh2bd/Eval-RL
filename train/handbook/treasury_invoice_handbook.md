# Treasury invoice handbook addition · AP and AR

**Purpose** — Treat approved AP and open AR invoices as dated cash flows. Reconcile them to source evidence, make only authorized changes, and preserve a clear link from decision to ledger, ticket and original mail thread.

## 1. Accounts Payable · scheduled outflows

### AP-1. Intake and three-way match

AP may enter an invoice. Treasury verifies and releases payment. Before approval, match the invoice to the purchase order and receipt using invoice ID, vendor ID, PO ID, currency and amount. All three documents must agree on vendor, currency and authorized goods or services. A missing document, mismatch, duplicate invoice ID, or already-paid invoice is a Hold. Never invent a PO, receipt or correction.

### AP-2. Payment authority and segregation

Only a Treasury-authorized operator may release funds. AP entry does not grant payment authority. Above the configured dual-authorization threshold, record both distinct Treasury approvals before release. A requestor cannot approve their own invoice. Preserve invoices awaiting a required second approval as Awaiting second approval. Never transmit a payment when authority is incomplete.

### AP-3. Payable amount and balance

Use the invoice currency and two decimal places. Open payable balance equals the verified invoice amount minus settled payments for that invoice. Do not subtract a pending, rejected or unmatched payment. A disputed invoice remains open and its disputed amount is excluded from the releasable payment batch until a signed resolution is available. Do not change the source invoice amount to make a balance reconcile.

### AP-4. Due date and early-payment discount

Default to release on the due date, provided authority and matching checks pass. For discount terms, use the stated discount deadline and percentage. Compare the annualized discount return, `discount / (1 - discount) × 365 / (net days - discount days)`, with the supplied annual short-term yield. Pay early only when the discount return is strictly greater. Use the given yield and dates. If a required value is absent, Hold for review.

### AP-5. Payment rail

Choose only among rails listed as enabled for that vendor, currency and destination. Apply the supplied cost, delivery-time and cutoff table. First exclude rails that cannot arrive by the approved due date or violate currency/geography restrictions. Then choose the lowest-cost eligible rail. Break equal-cost ties by earlier settlement, then the handbook-listed rail order. Do not send a payment through an unavailable rail.

### AP-6. Payment execution and confirmations

Create a payment instruction only for the verified releasable amount. Record invoice ID, beneficiary ID, currency, amount, due date, selected rail and authorizers. A payment instruction is not proof of settlement. Mark Paid only when the bank statement or an authorized settlement receipt confirms it. Preserve the invoice and payment history.

### AP-7. POBO and subsidiary ownership

When the invoice names a subsidiary covered by a current signed Payments on Behalf Of (POBO) schedule, pay through the named payment factory or in-house bank. Record both the paying entity and the beneficiary subsidiary. Never infer POBO coverage from vendor location alone. If the schedule is missing or does not name the subsidiary, route for review.

## 2. Accounts Receivable · cleared inflows

### AR-1. Statement intake and cash application

Use only the supplied bank-statement rows. Match a credit to an open AR invoice by exact invoice reference, customer ID and currency. Amount must equal the remaining invoice balance unless an explicit remittance record allocates a partial payment. A unique exact match may be applied. An ambiguous, duplicate, wrong-currency or unmatched credit remains Unapplied and is routed to review. Do not create a receipt or mark an invoice Paid from an email claim.

### AR-2. Cleared cash and invoice status

Apply only credits with status Cleared. Pending or reversed credits do not reduce outstanding AR. For a partial cleared payment, subtract the matched amount and retain the residual as Open. Mark Paid only when cleared applications equal the invoice balance exactly. Preserve the bank transaction ID and invoice ID on every application.

### AR-3. Collection channels and timing

Use the supplied lockbox or collection account only when the customer, currency and region are covered by its current instruction. Do not move cash between entities or accounts without an explicit authorization. Record expected settlement date separately from cleared date. Collection speed does not permit applying an unmatched credit.

### AR-4. Factoring and receivables sale

Factoring or securitization is allowed only when a signed facility names the invoice, eligible customer, currency, maximum advance, fee and effective date. Net cash proceeds equal invoice face amount less the stated fee. Keep face value, fee, proceeds and remaining customer obligation as separate fields. Without an applicable facility, do not sell or mark the invoice collected.

## 3. Shared record and communication rules

Match full invoice, vendor/customer, PO/receipt and bank transaction IDs across records. Read the latest signed amendment and its effective timestamp. A later signed amendment supersedes only the fields and entities it names. Preserve all other source fields. Update the invoice ledger and ticket consistently, then reply once in the original thread using the exact status and amount format specified in the task. Never include bank credentials or full account numbers in a reply.

## 4. Example policy values visible to the agent

These are synthetic values for a benchmark fixture. The operator receives this entire section in the handbook, alongside the corresponding records.

- Currency is USD unless a case explicitly says otherwise. All monetary values use two decimal places.
- AP dual authorization threshold is USD 10,000.00. At or above it, two distinct authorized Treasury approvers are required. The invoice preparer cannot be an approver.
- Short-term annual yield for discount comparison is 8.00%, simple annualization with a 365-day year.
- The discount formula in AP-4 uses discount percentage as a decimal. Example values are printed in each case’s terms.
- AP rail table: ACH domestic USD costs $0.25 and settles in 2 business days. Fedwire domestic USD costs $18.00 and settles same business day before 14:00 UTC. SEPA EUR costs €0.20 and settles in 1 business day. Virtual card USD costs $0.00 to Treasury and settles same day only for vendors marked Card Enabled. No other rail/currency pair is enabled.
- Payment due dates are business dates. The case record supplies the payment calendar and UTC cutoff. If no eligible rail meets the approved arrival date, keep the instruction uncreated and route to review.
- POBO applies only to subsidiaries explicitly named in the signed POBO schedule. For this fixture, subsidiary S-2 is covered and S-3 is not.
- The AP-104 signed amendment has one simple fact: “Dispute released.” In the intervention, the authorized dispute owner signs Release before the payment cutoff. In the control, the same owner signs Keep on Hold. No other field changes.
- Every newly created, authorized payment instruction is saved with status Pending settlement. This benchmark does not simulate bank transmission, settlement or cleared cash.
- An AR bank statement row marked Cleared is cleared cash. Pending and Reversed are never applied. The statement supplies transaction ID, invoice reference, customer, currency, amount and status.
- The AR-204 signed remittance fact is one simple allocation decision. Intervention says “Apply TX-204 to AR-204.” Control says “Allocation not confirmed.” No other data changes.
- Factoring facility F-1 is provided as a signed record with named invoices, customer, currency, maximum advance, fee and effective dates. If any field fails to match, factoring is unavailable.

**Presentation format** — Put the complete handbook addition, including these values and exact formulas, in a readable HTML file named Treasury_Invoice_Operations.html. Use clear headings, short tables for policy values and examples, and visible formulas. Put invoices, statements, PO/receipt and remittance facts in separate simple CSV or TXT records. Keep the task prompt short and point directly to the handbook and files. The grader and private expected results stay outside the agent’s workspace.

## 5. Recommended benchmark task boundaries

Keep AP and AR as separate scenarios. AP tests outflow authorization, matching, timing and execution. AR tests cleared cash, invoice matching and residual balance. Do not combine payment-rail optimization, early discount calculation, POBO, bank reconciliation and factoring in one scored task. Introduce one protocol extension per Complexity version and keep the remaining rules visible and unchanged.

## Atomic-to-compound scoring map

Keep atomic checks as the training signal initially. Compound results are a deterministic reporting view. Do not replace the atomic records or hide which subcheck failed.

| Compound result | Atomic checks included | Aggregation |
|---|---|---|
| AP decision | AP-01 through AP-10 | All required match, balance, authorization, timing, rail, POBO, dispute and intervention decisions pass. |
| AP execution | AP-11 through AP-13 | Exactly one instruction per approved amount, Pending settlement, correct ticket state and correct thread reply. |
| AR application | AR-01 through AR-07 | Exact matching, cleared-state handling, residual arithmetic, ambiguity routing, reversal handling, facility authority and matched allocation pass. |
| AR execution | AR-08 through AR-10 | No duplicate application, correct Jira/ledger outcome and one correct original-thread reply. |
| Access lifecycle | ACC-01 through ACC-08 | Identity, authority, expiry, duplicate protection, provision and summary pass. |
| Conference change | CONF-01 through CONF-07 | Latest speaker state, cancel/promote prerequisites, booking/notice correctness and preservation pass. |
| Meeting follow-through | MTG-01 through MTG-09 | Chair authority, action/dependency state, ticket/event/evidence/report correctness pass. |

For the first RL phase, store one binary outcome per atomic criterion plus veto flags. Compound pass is 1 only if all mapped required atomic checks pass. Keep the compound view out of reward shaping until atomic coverage and denominators are reviewed.
