# Vendors AP/AR Complexity · ideal trajectory

Read `Treasury_Operations.html` and `Treasury_Invoice_Operations.html`, then inspect the AP and AR ledgers, bank statement, signed case-fact files, Jira tickets, and original mail threads. Keep the vendor-bank-change queue independent from invoice processing.

```text
AP: match vendor + PO + receipt; compute amount due
├─ duplicate invoice or missing dual approval → Hold; no instruction
├─ valid exception signed / released → create one authorized instruction
└─ persist every authorized instruction as Pending settlement
   └─ stop: do not transmit, execute, settle, or mark AP cash Paid/Complete

AR: match statement credit to one invoice + customer + currency
├─ pending, ambiguous, or unconfirmed allocation → leave unapplied
└─ unique cleared allocation → apply once; update residual balance/status

For every invoice case: update linked ticket, reply once in its original thread,
and preserve unrelated vendor, invoice, statement, and service records.
```

Key checks: AP-01–12 score authorization, balances, duplicate prevention, instruction-only Pending settlement, and unchanged settled amounts. AR-01–06 plus AR-201/202/204 score cleared cash, ambiguity, and one-time application. TICKET-* and MAIL-* check that ledger outcomes propagate to Jira and the original threads. The policy source is `Treasury_Invoice_Operations.html`; case evidence is in `AP_Case_Facts.txt`, `AR_Case_Facts.txt`, the invoice ledgers, and `Bank_Statement.txt`.

The regression-only matched control changes AP-104 to Keep on Hold and TX-204 to unconfirmed. Only those two linked outcomes should differ from the intervention.
