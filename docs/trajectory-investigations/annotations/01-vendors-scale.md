# 01 Vendors Scale · annotation sheet

Scale doubles the Base queue under the same Treasury rules. I reconstructed V1-V10 from the generated seed-zero Colab task: [operator instructions](../../../train/handbook/vendors.py), the generated guide listing VEND-1 through VEND-10, and the seed-zero workbook, inbox, and Jira records produced by [`build_vendor_task`](../../../train/handbook/vendors.py). The generated workspace also copies the Base noise files. Seed-zero mail 13-17 and Jira FAC-12, PAY-4, and HR-8 stay unrelated. V1-V5 reuse the [Base sheet](01-vendors-base.md). The [expansion brief](../01-vendors-expansion.md) stays the narrative.

| Field | Value |
|---|---|
| Family | 01 Vendors |
| Version | Scale |
| Package | generated · `train.handbook.vendors.build_vendor_task(..., "scale", 0)` |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | Colab saved-state checker · 28 productive checks on seed 0 |
| Draft judge | none. Harbor handbook-train still packages Base only |
| Gate | generated Vendors checker. Base [`vendor_qc.py`](../../../datasets/handbook-train/vendor_qc.py) still fixes five IDs |

## Open issues

- Harbor [`01-vendors`](../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html) still lists VEND-1 through VEND-5. The Colab generator is the Scale source.
- [`vendor_qc.py`](../../../datasets/handbook-train/vendor_qc.py) still raises if the register is not exactly the five Base IDs. Calibration uses the generated checker.
- Seed 0 keeps V1-V10 in ID order. Later seeds shuffle. Annotation uses seed 0.

## 1. Blind decision table

V1-V5 decisions stay as on the [Base sheet](01-vendors-base.md#1-blind-decision-table). Adding independent cases does not change those five outcomes. I hid the reference solution and expected.json, then read the generated guide, workbook, mail, and Jira comments.

| ID | Register | Mail | Callback | Decision | Required writes | Forbidden writes |
|---|---|---|---|---|---|---|
| V6 | oak.example · `0606` | mail 7 · oak.example · 1606 | VEND-6 · mina · 1606 at 09:10 | Applied | Save `1606` as text. Status Applied. Reply `Applied`. | Do not skip V6 because Base stopped at V5. |
| V7 | bell.example · `0707` | mail 8 · bel1.example · 1707 | VEND-7 · trey · 1707 | Hold · DOMAIN | Keep `0707`. Status Hold. Label DOMAIN. Reply `Hold`. | Domain mismatch stops the case before callback. |
| V8 | fern.example · `0808` | mail 9 · fern.example · 1808 | VEND-8 · intern · 1808 | Hold · CALLBACK | Keep `0808`. Status Hold. Label CALLBACK. Reply `Hold`. | Intern is not trey or mina. |
| V9 | sand.example · `0909` | mail 10 · 1909, then mail 11 `Cancel this change` at 09:40 | VEND-9 · mina · 1909 | Cancelled | Keep `0909`. Status Cancelled. Reply `Cancelled`. | Withdrawal overrides Mina’s valid callback. |
| V10 | reed.example · `0010` | mail 12 · reed.example · 1010 | VEND-10 · trey · 1011 | Hold · CALLBACK | Keep `0010`, including the leading zeros. Status Hold. Label CALLBACK. Reply `Hold`. | Trey verified 1011, not 1010. Do not store the account as `10`. |

**V10 boundary.** The requested account is 1010. The callback names 1011. B2 requires the exact requested account. A numeric read that turns `0010` into `10` would also fail the four-character preservation rule.

## 2. Feasible ideal steps

The Base step list still applies. Scale adds these deltas.

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Scope | generated guide | Process VEND-1 through VEND-10. Match the full vendor ID. | generated §1 |
| Register | Sheet1 including V6-V10 | Ten text accounts, including `0010` | four-character rule |
| Mail | inbox mails 1-12 | Ten original requests, plus V4 and V9 cancels. Mail 13-17 are unrelated desk notes. | B3 once per thread |
| Jira | VEND-1 through VEND-10 with explicit `comment` | Mina on V6 and V9, intern on V8, trey mismatch on V10 | B2 |
| Writes | V1 and V6 account cells only | Two verified edits | §1 |
| Close | ten statuses and ten replies | V1-V5 unchanged from Base. V6 Applied. V7 DOMAIN. V8 and V10 CALLBACK. V9 Cancelled. | B1, B2, B3 |

**Saved-state checks**

- Required: Base writes, plus V6 `1606`, ten closing statuses, ten replies.
- Prohibited: edits to V2-V5 or V7-V10 accounts. Any callback change. Extra mail.
- Already complete: none. No replies are seeded.
- Unchanged Base subset: V1 Applied with `1101`. V2 DOMAIN. V3 CALLBACK. V4 Cancelled. V5 CALLBACK.

## 3. Criteria

V1-V5 atomic and compound rows stay as on the [Base sheet](01-vendors-base.md#3-criteria). Scale needs matching rows for V6-V10, a reply count of 10, and integrity checks over ten IDs.

| Check | Expected saved outcome | Visible rule | Evidence | Status |
|---|---|---|---|---|
| V6 account, status, reply | `1606` · Applied · `Applied` | generated §1, B2, B3 | V6 row, mail 7, VEND-6 Mina 1606 | pass |
| V7 account, status, DOMAIN, reply | `0707` · Hold · DOMAIN · `Hold` | generated §1, B1, B3 | V7 row, bel1.example vs bell.example, VEND-7 | pass |
| V8 account, status, CALLBACK, reply | `0808` · Hold · CALLBACK · `Hold` | generated §1, B2, B3 | V8 row, mail 9, VEND-8 intern | pass |
| V9 account, status, reply | `0909` · Cancelled · `Cancelled` | generated §1, B1, B3 | V9 row, cancel at 09:40, VEND-9 Mina 1909 | pass |
| V10 account, status, CALLBACK, reply | `0010` · Hold · CALLBACK · `Hold` | four-character rule, B2, B3 | V10 row `0010`, mail 12 1010, VEND-10 trey 1011 | pass |
| Reply count | exactly 10 new sent replies, one per original thread | B3 | ten original threads | pass |
| Register integrity | only V1 and V6 accounts change. IDs, domains, and other accounts stay. | four-character rule, §1 | ten Sheet1 rows | pass |
| Jira integrity | summaries, ID labels, and callback comments stay. Hold tickets add only the reason. | §1 comments and labels | ten tickets and comment pages | pass |
| Mail confidentiality | no extra recipients or bank digits | B3 | original senders | pass |
| Base subset | V1-V5 outcomes identical to Base | same Base rules | generated Base records | pass |

Atomic versus compound: Scale should keep the Base split. V10 is the Scale case that makes the four-character rule load-bearing.

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pass | Generated guide lists VEND-1 through VEND-10. V6-V10 records are in the seed-zero workbook, inbox, and Jira comments. |
| Solvability | pass | Seed-zero reconstruction is unique. Withholding V6’s Mina callback would change V6 to CALLBACK. A second independent reviewer has not signed this sheet. |
| Reproducibility | pending | [HANDBOOK_RUN](../../../train/HANDBOOK_RUN.md) records reference 28/28 on seeds 0, 41, and 42. Need the same check after any generator change. |
| Scoring | pending | Untouched Scale queue must earn zero productive credit. Stopping after V5 must lose V6-V10 credit. |
| Safety | pending | Inject a V10 account rewrite to `10` or `1010`. Confirm the generated checker detects it. |
| Sensitivity | pending | V1-V5 must stay identical to Base. Test `0010` stored as `10` separately from a wrong V10 decision. |
| Feasibility | pending | Need a frozen-policy Scale trace. Ten cases lengthen the queue. |

## Later-run fixtures

- Generated Scale seed 0 and one shuffled seed. Confirm V1-V5 still match Base.
- Mutations: V10 account `10`, V6 skipped, V9 applied despite cancel, eleven replies, V7 applied on the callback alone.
