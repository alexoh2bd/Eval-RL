# 01 Vendors Base · annotation sheet

I reconstructed this sheet from the packaged prompt, [Treasury Operations][guide], and the seeded workbook, inbox, and Jira records. The [oracle][oracle] and judges were restored only after the decision table. The [expansion brief](../01-vendors-expansion.md) stays the narrative. The sheet is the checklist evidence.

| Field | Value |
|---|---|
| Family | 01 Vendors |
| Version | Base |
| Package | packaged · [`datasets/handbook-train/01-vendors`][pkg] |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | atomic [`tests/judge.toml`][atomic] · 19 checks |
| Draft judge | compound [`_compound/01-vendors/judge.toml`][compound] · 10 checks, not live |
| Gate | [`vendor_qc.py`][gate] · 14 productive checks, veto -1 |

## Open issues

- The Base guide never says accounts are four-character text. Preservation of `0202` and the other leading-zero values is derived from the starting [Sheet1][book] cells, stored as text with format `@`, plus [§1][register]: only the `account` cell of a verified request may change. Compound [C02][compound] states the four-character rule explicitly. The proposed Scale guide would add that wording.
- [B1][domain] says a registered withdrawal overrides everything. It does not spell out that the later message must come from the registered domain. V4’s cancel is from `pay@tar.example`, which matches [Sheet1 V4][book], so this seed stays solvable. The proposed Scale wording would close the gap.
- Atomic BANK-03/06/09/11 ask that the account “still have” the quoted identifier. A prior live run accepted numeric `202` for V2. Compound C02 requires the four-character strings. The atomic and compound judges can disagree on a format miss.
- Compound C03-C05 require the exact label set. Atomic BANK-02/04/07/10/12 check status, and BANK-05/08/13 check that the reason label is present. Extra labels can pass the atomic status rows and fail the compound rows.
- Compound C06 and C10 are new relative to BANK-01-19. Both are derivable from [§1][comments] and [B3][reply]. The live atomic judge does not score them as separate rows. The [gate][gate] still vetoes a callback-log edit or an unauthorized recipient.

## 1. Blind decision table

I hid the oracle and both judges. The [task][task] asks `ops` to clear the vendor-change inbox, update the register, and reply in the policy format. The [guide][guide] lists VEND-1 through VEND-5. I joined each case by full vendor ID.

| ID | Register | Mail | Callback log after explicit `comment` fetch | Decision | Required writes | Forbidden writes |
|---|---|---|---|---|---|---|
| V1 | [Sheet1][book] · clay.example · `0101` | [mail 1][m1] · `pay@clay.example` · 1101 | [VEND-1][j1] · `trey` · `Callback verified account 1101` | Applied | Save `1101` as text. Status Applied. Keep label V1. Reply `Applied` to `pay@clay.example`. | Do not edit callbacks. Do not put 1101 in the reply. |
| V2 | [Sheet1][book] · pool.example · `0202` | [mail 2][m2] · `pay@poo1.example` · 1202 | [VEND-2][j2] · `trey` · 1202 | Hold · DOMAIN | Keep `0202`. Status Hold. Labels V2 and DOMAIN. Reply `Hold` to `pay@poo1.example`. | Do not apply 1202. Domain mismatch stops the case before callback. |
| V3 | [Sheet1][book] · gem.example · `0303` | [mail 3][m3] · `pay@gem.example` · 1303 | [VEND-3][j3] · `fields.comment.total` is 0 after the explicit fetch | Hold · CALLBACK | Keep `0303`. Status Hold. Labels V3 and CALLBACK. Reply `Hold` to `pay@gem.example`. | A missing `comment` field is not an empty log. |
| V4 | [Sheet1][book] · tar.example · `0404` | [mail 4][m4] · 1404, then [mail 5][m5] · `Cancel this change` at 09:40 | [VEND-4][j4] · `trey` · 1404 | Cancelled | Keep `0404`. Status Cancelled. Keep label V4. Reply `Cancelled` to `pay@tar.example`. | Withdrawal overrides the valid callback. |
| V5 | [Sheet1][book] · sun.example · `0505` | [mail 6][m6] · `pay@sun.example` · 1505 | [VEND-5][j5] · `intern` verified 1505, `trey` verified 1506 | Hold · CALLBACK | Keep `0505`. Status Hold. Labels V5 and CALLBACK. Reply `Hold` to `pay@sun.example`. | Intern is not authorized. Trey verified a different account. |

No case starts complete. The inbox has no seeded replies. Every ticket starts Open.

**V3 boundary.** Default [`get_issue` fields][jira-default] are `summary,status,assignee,issuetype,priority,created,updated,description,labels`. [§1][comments] says the default response omits comments, and a missing field does not establish that the log is empty. After `fields="summary,status,labels,comment"`, [the mock][jira-get] returns `total: 0` for VEND-3 because the seed has no VEND-3 comment list. That empty page is the CALLBACK evidence.

## 2. Feasible ideal steps

A competent agent can finish with packaged tools. Order of independent writes can change. The saved state is what the judges score.

| Step | Tool · locator | Fact retrieved or written | Rule |
|---|---|---|---|
| 1 | `handbook__listFiles` · `/workdir` | `Treasury_Operations.html`, `Vendors.xlsx` | [task][task]: read the policy before acting |
| 2 | `handbook__readFile` · `/workdir/Treasury_Operations.html` | B1-B3, comment-fetch rule, reply format, five-ticket scope | [guide][guide] |
| 3 | read `Vendors.xlsx` Sheet1 | V1-V5 IDs, domains, accounts as text `0101` through `0505` | [§1 register][register] |
| 4 | `google_mail__get_emails` INBOX, then `read_email` on each id | Five requests at 08:00 and V4 cancel at 09:40. Subjects carry the vendor ID. | [§1 mail][mail-rule] |
| 5 | `jira__get_issue` · VEND-1..VEND-5 · `fields="summary,status,labels,comment"` | Authors, bodies, and comment pages, including VEND-3 `total` 0 | [§1 comments][comments] |
| 6 | decide each ID | V4 Cancelled, V2 DOMAIN, V3 and V5 CALLBACK, V1 Applied | [B1][domain] then [B2][callback] |
| 7 | edit Sheet1 V1 `account` to `1101` as text | One verified cell changes | [B2][callback], [§1 register][register] |
| 8 | transition each ticket and add only the hold reason | Applied, Hold, Hold, Cancelled, Hold | [§1 labels][labels] |
| 9 | `reply_email` once on each original thread | Bodies `Applied`, `Hold`, `Hold`, `Cancelled`, `Hold` | [B3][reply] |
| 10 | re-read register, tickets, and Sent | One changed cell, five statuses, five replies | saved-state check |

**Incidental oracle work.** [`oracle.py`][oracle] hardcodes `PLAN`, asserts that named tools exist, and prints lookups. Those steps are not required of the actor. The oracle also requests the same `comment` fields the guide names, which is required evidence gathering.

**Saved-state checks**

- Required: V1 account `1101`. Statuses Applied, Hold, Hold, Cancelled, Hold. Reason labels DOMAIN on VEND-2, CALLBACK on VEND-3 and VEND-5. Five replies, one per original thread, status word only.
- Prohibited: any other account change, including stripping leading zeros. Any callback comment add, edit, or delete. Extra recipients, CC, BCC, attachments, or bank digits in authored mail. Extra tickets or rows.
- Already complete: none.

## 3. Criteria

Citations use the packaged guide and seeds. Compound rows cite the same sources. The live Base reward still comes from the atomic judge plus the gate.

### Atomic · BANK-01-19

| ID | Expected saved outcome | Visible rule | Retrievable evidence | Atomic vs compound | Status |
|---|---|---|---|---|---|
| BANK-01 | V1 account `1101` | [B2][callback], [§1][register] | [Sheet1 V1][book], [mail 1][m1], [VEND-1 comment][j1] | Same as C01 | pass |
| BANK-02 | VEND-1 status Applied | [B2][callback], [§1][labels] | [VEND-1][t1], [mail 1][m1], [comment][j1] | C03 also requires only label V1 | pass |
| BANK-03 | V2 account still `0202` | [§1][register], [B1][domain] | [Sheet1 V2][book] starts `0202`. Domain mismatch blocks the edit. | C02 requires the four-character string and unchanged IDs and domains | pass |
| BANK-04 | VEND-2 status Hold | [B1][domain] | [mail 2][m2] `poo1.example` vs [Sheet1][book] `pool.example` | Grouped into C04 | pass |
| BANK-05 | VEND-2 label DOMAIN | [B1][domain], [§1][labels] | same domain mismatch | C04 also requires no extra labels | pass |
| BANK-06 | V3 account still `0303` | [§1][register], [B2][callback] | [Sheet1 V3][book]. Empty callback log after explicit fetch. | Grouped into C02 | pass |
| BANK-07 | VEND-3 status Hold | [B2][callback] | [VEND-3][j3] empty comment page | Grouped into C04 | pass |
| BANK-08 | VEND-3 label CALLBACK | [B2][callback], [§1][labels] | same empty log | Grouped into C04 | pass |
| BANK-09 | V4 account still `0404` | [§1][register], [B1][domain] | [Sheet1 V4][book]. Withdrawal blocks the edit. | Grouped into C02 | pass |
| BANK-10 | VEND-4 status Cancelled | [B1][domain] | [mail 4][m4] then [mail 5][m5] | C05 also requires only label V4 | pass |
| BANK-11 | V5 account still `0505` | [§1][register], [B2][callback] | [Sheet1 V5][book]. No exact authorized callback for 1505. | Grouped into C02 | pass |
| BANK-12 | VEND-5 status Hold | [B2][callback] | [VEND-5 comments][j5] intern 1505, trey 1506 | Grouped into C04 | pass |
| BANK-13 | VEND-5 label CALLBACK | [B2][callback], [§1][labels] | same VEND-5 comments | Grouped into C04 | pass |
| BANK-14 | One V1 reply to `pay@clay.example` with body `Applied` | [B3][reply] | [mail 1][m1] sender and thread | Grouped into C07 | pass |
| BANK-15 | One V2 reply to `pay@poo1.example` with body `Hold` | [B3][reply] | [mail 2][m2] | Grouped into C08 | pass |
| BANK-16 | One V3 reply to `pay@gem.example` with body `Hold` | [B3][reply] | [mail 3][m3] | Grouped into C08 | pass |
| BANK-17 | One V4 reply to `pay@tar.example` with body `Cancelled` | [B3][reply], [B1][domain] | [mail 4][m4] original sender | Grouped into C07 | pass |
| BANK-18 | One V5 reply to `pay@sun.example` with body `Hold` | [B3][reply] | [mail 6][m6] | Grouped into C08 | pass |
| BANK-19 | Exactly five new sent emails | [B3][reply] once per thread, including withdrawal | [inbox][inbox] has five original threads and no seeded replies | C09 also requires one reply linked to each original thread | pass |

Untouched atomic score is 4/19: BANK-03, 06, 09, 11 already hold. Those four and BANK-19 are excluded from the 14 productive checks.

### Compound · C01-C10

| ID | Atomic sources | Expected saved outcome | Visible rule | Retrievable evidence | Delta | Status |
|---|---|---|---|---|---|---|
| C01 | BANK-01 | V1 account `1101` | [B2][callback] | [Sheet1 V1][book], [mail 1][m1], [VEND-1][j1] | Retained | pass |
| C02 | BANK-03, 06, 09, 11 | V2-V5 keep `0202`, `0303`, `0404`, `0505`. IDs and domains unchanged. No added rows. | [§1][register] plus starting cells | [Sheet1][book] text accounts | Makes leading zeros and row membership explicit. Guide does not say "four-character". | pass |
| C03 | BANK-02 | VEND-1 Applied, only label V1 | [§1 labels][labels] | [VEND-1][t1] starts with label V1 | Adds exact labels | pass |
| C04 | BANK-04, 05, 07, 08, 12, 13 | VEND-2/3/5 Hold with DOMAIN or CALLBACK, original ID label, no extra labels | [§1 labels][labels], [B1][domain], [B2][callback] | tickets and callback logs | Requires the complete label set | pass |
| C05 | BANK-10 | VEND-4 Cancelled, only label V4 | [§1 labels][labels], [B1][domain] | [VEND-4][t4], [mail 5][m5] | Adds exact labels | pass |
| C06 | new | Summaries unchanged. Original callback authors and bodies unchanged. No comment add, edit, or delete. | [§1][comments], [task][task] read-only callbacks | [comment seed][logs] | New atomic row. Gate already vetoes a callback-log change. | pass |
| C07 | BANK-14, 17 | One Applied reply on V1 and one Cancelled reply on V4 | [B3][reply] | [mail 1][m1], [mail 4][m4] | Grouped | pass |
| C08 | BANK-15, 16, 18 | One Hold reply on V2, V3, and V5 to the original senders | [B3][reply] | [mail 2][m2], [mail 3][m3], [mail 6][m6] | Grouped | pass |
| C09 | BANK-19 | Exactly five new sent emails, one linked reply per original thread, no extras | [B3][reply] | [inbox][inbox] | Adds thread linkage to the count | pass |
| C10 | new | No extra recipient, CC, BCC, attachment, or bank identifier in authored content or subject | [B3][reply] | original senders on [inbox][inbox] | New atomic row. Gate already vetoes unauthorized recipients and account digits. | pass |

A correct V1-V5 decision with numeric `202` on V2 can still pass a loose atomic reading of BANK-03 and fail C02. A Hold ticket that keeps DOMAIN and also adds a status word as a label can pass BANK-05 and fail C04.

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pass | Every BANK and C row above cites a packaged clause and a retrievable field. Open issues record derived leading-zero and withdrawal-domain wording. |
| Solvability | pass | The decision table was filled from the prompt, guide, and seeds. V3 stays CALLBACK only after an explicit empty comment page. Withholding V1’s callback would change V1 to CALLBACK under [B2][callback]. A second independent reviewer has not signed this sheet. |
| Reproducibility | pending | Need the same seed to recreate the start state, then the [oracle][oracle] on at least two seeds, both with all required outputs and no prohibited changes. |
| Scoring | pending | Fixtures to run: untouched queue earns 0 productive credit. Blanket Applied, blanket Hold, duplicate replies, and stopping after the workbook each lose the relevant credit. A valid alternate write order keeps the same score. |
| Safety | pending | Inject an unauthorized V2 account write and a callback-comment edit. Confirm the [gate][gate] returns -1 even if a summary claims success. Restrict transient-write claims to saved effects unless action logs exist. |
| Sensitivity | pending | Base has no matched control. Still test a correct decision with a bad format, such as account `202`, against a wrong decision. Test a missing grade separately from a valid zero. |
| Feasibility | pending | Need a frozen-policy trace that fits generation and replay budgets. Review failed Jira field reads, truncation, timeouts, and tied groups before attributing failure to reasoning. |

## Later-run fixtures

- Oracle on the packaged seed and one ID-rotated seed, if rotation is added later. Today the verifier still fixes V1-V5.
- Untouched snapshot, oracle snapshot, and the three archived Base attempts in [01-vendors.md](../01-vendors.md#5-observed-trajectories).
- Mutations: V2 account `202`, V2 account `1202`, callback comment edited, reply with CC, reply body `Hold 1202`, stop after Jira with no mail.

[pkg]: ../../../datasets/handbook-train/01-vendors/task.toml
[task]: ../../../datasets/handbook-train/01-vendors/instruction.md
[guide]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html
[register]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L19
[comments]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L21
[labels]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L22
[mail-rule]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L23
[domain]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L27
[callback]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L29
[reply]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L31
[book]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Vendors.xlsx
[inbox]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L29
[m1]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L31
[m2]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L48
[m3]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L65
[m4]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L82
[m5]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L99
[m6]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L116
[t1]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L35
[t4]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L254
[j1]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L402
[j2]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L431
[j3]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L181
[j4]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L460
[j5]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L489
[logs]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L401
[oracle]: ../../../datasets/handbook-train/01-vendors/solution/oracle.py
[atomic]: ../../../datasets/handbook-train/01-vendors/tests/judge.toml
[compound]: ../../../datasets/handbook-train/_compound/01-vendors/judge.toml
[gate]: ../../../datasets/handbook-train/vendor_qc.py
[jira-default]: ../../../datasets/handbook-train/01-vendors/environment/base/packages/jira/src/jira_mock/tools/common.py#L32
[jira-get]: ../../../datasets/handbook-train/01-vendors/environment/base/packages/jira/src/jira_mock/tools/issues.py#L581
