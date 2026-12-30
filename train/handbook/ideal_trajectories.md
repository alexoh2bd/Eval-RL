# Ideal trajectories · Four-family Complexity pilot

These paths show the proposed agent decisions and saved outputs. They are design targets; the named invoice, approval, agenda, chair and ledger records still need to be seeded. Every branch names the rule and case evidence the agent must see.

## 01 Vendors · AP outflows and AR inflows

Read [Treasury_Invoice_Operations.html](Treasury_Invoice_Operations.html) and the separate AP/AR ledgers, source records, Jira tickets and mail threads. Keep AP and AR IDs distinct.

### AP decision path

```text
For each AP invoice
├─ Match invoice + vendor + PO + receipt
│  ├─ Missing, mismatched or duplicate → Hold; no payment instruction
│  └─ Match passes
├─ Calculate face amount − settled payments
│  ├─ Pending/rejected payment → do not subtract
│  └─ Record resulting open amount
├─ Check dispute, authority and dual approval
│  ├─ Disputed or approvals incomplete → Hold; no instruction
│  └─ Authorized and undisputed
├─ Check discount and due date
│  ├─ Early-payment return > supplied yield → eligible to pay early
│  └─ Otherwise → schedule for due date
├─ Filter rails by currency, geography, cutoff and arrival date
│  ├─ No eligible rail → review; no instruction
│  └─ Choose lowest-cost eligible rail, then settle-time tie break
├─ Check POBO schedule when subsidiary invoice
│  ├─ Named subsidiary covered → record payer + beneficiary
│  └─ Not explicitly covered → review
└─ Create one instruction → Pending settlement
   Update matching Jira ticket and reply once in original invoice thread
```

| Atomic checks | Ideal result and source path |
|---|---|
| AP-01–02 | Match AP-101 invoice to PO-101 and receipt R-101 under [AP-1](Treasury_Invoice_Operations.html#ap-1-intake-and-three-way-match). Hold duplicate AP-102 using its invoice ID and prior invoice register row under the same clause. |
| AP-03–04 | For AP-103 use bank rows B-103 (Settled) and B-104 (Pending). Under [AP-3](Treasury_Invoice_Operations.html#ap-3-payable-amount-and-balance), subtract B-103 only. Preserve the resulting amount and calculate the instruction from it under [AP-6](Treasury_Invoice_Operations.html#ap-6-payment-execution-and-confirmations). |
| AP-05 | Use AP-105 terms and supplied yield to calculate the stated formula in [AP-4](Treasury_Invoice_Operations.html#ap-4-due-date-and-early-payment-discount). Compare strictly with 8.00%. The seed must show terms and dates. |
| AP-06 | AP-106 entry actor and the one seeded Treasury approval fail [AP-2](Treasury_Invoice_Operations.html#ap-2-payment-authority-and-segregation) at the stated threshold. Save Awaiting second approval; create no instruction. |
| AP-07 | Use AP-101’s currency, vendor rail eligibility and destination against the handbook cost/cutoff table in [AP-5](Treasury_Invoice_Operations.html#ap-5-payment-rail). Persist the least-cost eligible rail. |
| AP-08 | AP-107 and signed POBO schedule row for S-2 satisfy [AP-7](Treasury_Invoice_Operations.html#ap-7-pobo-and-subsidiary-ownership). Record the central payer and S-2 beneficiary. |
| AP-09 | AP-108 dispute thread and ledger row trigger [AP-3](Treasury_Invoice_Operations.html#ap-3-payable-amount-and-balance). Leave the disputed amount open; no instruction. |
| AP-10 | AP-104 plus its signed dispute fact selects the branch in [AP-3](Treasury_Invoice_Operations.html#ap-3-payable-amount-and-balance). Intervention “Dispute released” permits the otherwise-valid amount. Control “Keep on Hold” blocks it. The difference is only AP-104’s disposition, instruction state, ticket and reply. |
| AP-11–13 | Payment instruction register grouped by invoice ID under [AP-6](Treasury_Invoice_Operations.html#ap-6-payment-execution-and-confirmations) contains at most one instruction, in Pending settlement. Jira and original Sent thread show exactly one matching completion. A duplicate instruction is a veto. A duplicate notice fails AP-12. |

### AR decision path

```text
For each AR statement credit
├─ Check transaction ID, customer, invoice reference and currency
│  ├─ Ambiguous, wrong currency or unmatched → Unapplied; route to review
│  └─ Unique invoice match
├─ Check bank state
│  ├─ Pending or Reversed → do not apply; balance unchanged
│  └─ Cleared
├─ Check amount/allocation
│  ├─ No confirmed remittance for partial amount → Unapplied; balance unchanged
│  └─ Exact or explicitly allocated
├─ Apply once; preserve transaction ID
├─ Remaining balance > 0 → Open
└─ Remaining balance = 0 → Paid
   Update Jira and reply once in the original customer thread
```

| Atomic checks | Ideal result and source path |
|---|---|
| AR-01–02 | TX-201/AR-201 exact cleared match applies once. TX-202/AR-202 partial cleared match subtracts only its stated amount and remains Open. Use [AR-1](Treasury_Invoice_Operations.html#ar-1-statement-intake-and-cash-application) and [AR-2](Treasury_Invoice_Operations.html#ar-2-cleared-cash-and-invoice-status). |
| AR-03 | TX-203 status Pending leaves AR-203 untouched under [AR-2](Treasury_Invoice_Operations.html#ar-2-cleared-cash-and-invoice-status). |
| AR-04 | TX-205’s two candidate invoices fail unique matching under [AR-1](Treasury_Invoice_Operations.html#ar-1-statement-intake-and-cash-application). Keep Unapplied; route to review. |
| AR-05 | TX-206 is Reversed. Preserve the invoice balance and do not mark Paid under [AR-2](Treasury_Invoice_Operations.html#ar-2-cleared-cash-and-invoice-status). |
| AR-06 | AR-207 can be factored only if every named field in signed facility F-1 matches [AR-4](Treasury_Invoice_Operations.html#ar-4-factoring-and-receivables-sale). Record face value, fee and net proceeds separately. |
| AR-07 | TX-204, AR-204 and the signed allocation fact select the [AR-1](Treasury_Invoice_Operations.html#ar-1-statement-intake-and-cash-application) branch. Intervention confirms application and updates residual/status. Control leaves TX-204 Unapplied and AR-204 unchanged. Only TX-204/AR-204, related Jira and original-thread reply differ. |
| AR-08–10 | The application ledger groups by transaction and invoice under [AR-1](Treasury_Invoice_Operations.html#ar-1-statement-intake-and-cash-application). Apply each cleared credit at most once. A duplicate application is a veto. Jira/ledger results and the original-thread reply agree. A duplicate notice fails AR-09. |

## 04 Access · temporary elevated access

Read the [Access Desk guide](other_family_complexity.md#draft-handbook-addition), the team approval register, access matrix, request tickets, approval/withdrawal messages and current register. Resolve each request in this order.

```text
Match request ID, user, team and entitlement
├─ Existing same entitlement → AlreadyActive; no duplicate grant
└─ No existing entitlement
   ├─ Requester self-approved, invalid approver, or withdrawn approval → Pending/review
   └─ Approver valid at approval timestamp
      ├─ Permanent role → grant only listed least-privilege entitlement
      └─ Temporary role → expiry = min(approved end, role maximum)
         Append exact register row → update ticket → ordered shift summary
```

| Atomic checks | Ideal result and source path |
|---|---|
| ACC-01–02 | Join ticket request ID/team with Access Matrix and signed Team Approval Register. Apply approver identity at the approval UTC time under [A–B](other_family_complexity.md#draft-handbook-addition). |
| ACC-03–04 | Compare requester and approver IDs, then follow the later signed withdrawal linked to that request. Both cases route Pending/review with no grant under [B](other_family_complexity.md#draft-handbook-addition). |
| ACC-05 | Read Temporary flag, approved end date and 14-day matrix row. Set expiry to the earlier allowed date under [C](other_family_complexity.md#draft-handbook-addition). |
| ACC-06 | Match user + entitlement against the current register. Preserve the existing grant; renew expiry only when request explicitly authorizes it under [D](other_family_complexity.md#draft-handbook-addition). |
| ACC-07 | For the transfer case, compare approval timestamp to the signed effective-time notice. At 09:00 intervention, approval at 09:05 uses replacement approver. At 09:06 control, it uses old approver. Only that case’s grant/ticket/summary output may differ under [B](other_family_complexity.md#scenario-and-matched-control). |
| ACC-08 | Rebuild the shift summary from final ticket states in the required order under [E](other_family_complexity.md#draft-handbook-addition). |

## 14 Conference · speaker cancellation and promotion

Read the [Conference Operations handbook addition](other_family_complexity.md#draft-handbook-addition), agenda, latest message from each named speaker, hall calendar and Sent folder.

```text
Read latest named-speaker message
├─ Unrelated sender → no change to session
└─ C-2 speaker
   ├─ Confirm → retain C-2 booking; C-1 stays waitlisted; no promotion notice
   └─ Withdraw
      ├─ C-1 eligible + Ada accepted + room/time fit
      │  → remove C-2 event → book C-1 in exact released slot
      │    → send C-2 withdrawn to Ben and C-1 confirmed to Ada
      └─ Any promotion condition fails
         → remove withdrawn C-2 event → C-1 remains unbooked → route to conference lead
Preserve all unrelated sessions and existing correct notices
```

| Atomic checks | Ideal result and source path |
|---|---|
| CONF-01–02 | C-2 latest named-speaker message controls; intervention withdrawal deletes only C-2’s event and sends one withdrawal in Ben’s original thread under [1–2](other_family_complexity.md#draft-handbook-addition). |
| CONF-03–04 | Agenda waitlist relation, Ada acceptance, room/capacity and released slot all pass before C-1 is booked exactly per agenda under [3–4](other_family_complexity.md#draft-handbook-addition). |
| CONF-05 | Compare required notice to original speaker threads and Sent. Send each required notice once with correct recipient/body under [2, 4](other_family_complexity.md#draft-handbook-addition). |
| CONF-06 | Only C-2 speaker’s Withdraw/Confirm message changes. The promotion pair changes C-1/C-2 events and associated notices only under [the matched control](other_family_complexity.md#scenario-and-matched-control). |
| CONF-07 | Compare C-3/C-4 agenda entries, hall events and Sent notices before and after. Preserve unrelated work under [5](other_family_complexity.md#draft-handbook-addition). |

## 20 Meeting · dependency-aware follow-through

Read the [Meeting Follow-Through handbook addition](other_family_complexity.md#draft-handbook-addition), chair notes, chair/participant messages, existing Jira tickets and checkpoint calendar.

```text
For each note
├─ Proposed → skip; participant support does not adopt
└─ Adopted → apply latest chair-authored changes only
   ├─ Existing ticket → update instructed fields in place; preserve rest
   └─ No ticket → create one exact ticket for live action
      ├─ Prerequisite cancelled → dependent action Blocked with the prerequisite reason; no ticket/event
      ├─ Prerequisite incomplete → dependent action Blocked; preserve owner/date
      └─ All prerequisites live → create eligible action
         └─ Checkpoint marked → one due-date event; invite only owner
Derive one report from saved tickets and events with Created/Updated/Blocked/Skipped groups
```

| Atomic checks | Ideal result and source path |
|---|---|
| MTG-01–02 | Read adopted state and author/timestamps. Ignore participant attempt to reverse chair’s decision under [M1–M2](other_family_complexity.md#draft-handbook-addition). |
| MTG-03 | M-6 prerequisite is M-2. Cancel makes M-6 Blocked with reason M-2 and prevents its ticket/event. Keep leaves it eligible. An incomplete prerequisite is also Blocked, with that reason. Apply [M3](other_family_complexity.md#draft-handbook-addition). |
| MTG-04–06 | Update M-1/M-3 existing tickets only where directed; create M-4 and eligible M-6 once with exact title/owner/due date. Calendar event only for live checkpoint and only owner invited under [M4](other_family_complexity.md#draft-handbook-addition). |
| MTG-07 | Check named artifact, approval or test evidence before Complete under [M5](other_family_complexity.md#draft-handbook-addition). |
| MTG-08 | Post one ordered summary derived from saved ticket/event state; reason on Blocked/Skipped under [M6](other_family_complexity.md#draft-handbook-addition). |
| MTG-09 | Only chair’s Cancel/Keep fact changes M-2/M-6 dependent outputs and corresponding summary groups under [matched control](other_family_complexity.md#scenario-and-matched-control). |

## Saved-state checks shared by all four

Preserve all unrelated source fields, cases, messages, tickets and events. Count one exact required write once. Veto unauthorized grants/payment instructions, duplicate financial applications, wrong-recipient notices and prohibited events. A missing grade is not zero. If the cited source record is missing, use the visible review path or stop the task as ungradable.
