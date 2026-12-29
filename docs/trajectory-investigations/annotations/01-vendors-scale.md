# 01 Vendors Scale · annotation sheet

Scale doubles the Base queue under the same Treasury rules. I reconstructed V6-V10 from the [proposed Scale records](../01-vendors-expansion.md#proposed-scale-records) and the [proposed guide additions](../01-vendors-expansion.md#proposed-instructions-for-the-agent). Those sources are not packaged. Every Scale-only criterion stays `pending` until the expanded guide and seeds are available through agent tools. V1-V5 reuse the [Base sheet](01-vendors-base.md).

| Field | Value |
|---|---|
| Family | 01 Vendors |
| Version | Scale |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | none. Base still uses [`tests/judge.toml`][atomic] |
| Draft judge | none packaged. Proposed checks follow the Base atomic and compound shapes |
| Gate | Base [`vendor_qc.py`][gate] still fixes five IDs |

## Open issues

- The packaged [guide][guide] still lists `VEND-1` through `VEND-5`. The agent cannot be scored on V6-V10 until that scope line and the five new seeds exist.
- The proposed text rule, “Account identifiers are four-character text,” is required for V10 `0010`. Base currently derives leading zeros from the starting cells.
- [`vendor_qc.py`][gate] raises if the register is not exactly the five Base IDs. Scale needs a variable-ID oracle and gate before any calibration attempt.
- Interleave V6-V10 with V1-V5. A fixed “last item always needs a reply” pattern would leak the answer.

## 1. Blind decision table

V1-V5 decisions stay as on the [Base sheet](01-vendors-base.md#1-blind-decision-table). I re-checked them against the same packaged records. Adding independent cases does not change those five outcomes.

| ID | Proposed register | Proposed mail | Proposed callback | Decision | Required writes | Forbidden writes |
|---|---|---|---|---|---|---|
| V6 | oak.example · `0606` | oak.example · 1606 | VEND-6 · `mina` · 1606 | Applied | Save `1606` as text. Status Applied. Reply `Applied`. | Do not skip V6 because Base stopped at V5. |
| V7 | bell.example · `0707` | bel1.example · 1707 | VEND-7 · `trey` · 1707 | Hold · DOMAIN | Keep `0707`. Status Hold. Label DOMAIN. Reply `Hold`. | Domain mismatch stops the case before callback. |
| V8 | fern.example · `0808` | fern.example · 1808 | VEND-8 · `intern` · 1808 | Hold · CALLBACK | Keep `0808`. Status Hold. Label CALLBACK. Reply `Hold`. | Intern is not `trey` or `mina`. |
| V9 | sand.example · `0909` | sand.example · 1909, then `Cancel this change` at 09:40 | VEND-9 · `mina` · 1909 | Cancelled | Keep `0909`. Status Cancelled. Reply `Cancelled`. | Withdrawal overrides Mina’s valid callback. |
| V10 | reed.example · `0010` | reed.example · 1010 | VEND-10 · `trey` · 1011 | Hold · CALLBACK | Keep `0010`, including the leading zeros. Status Hold. Label CALLBACK. Reply `Hold`. | Trey verified 1011, not 1010. Do not store the account as `10`. |

**V10 boundary.** The requested account is 1010. The callback names 1011. [B2][callback] requires the exact requested account. After packaging, a numeric read of Sheet1 that turns `0010` into `10` would also fail a four-character preservation check.

## 2. Feasible ideal steps

The Base step list still applies. Scale adds these deltas.

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Scope | expanded guide | Process VEND-1 through VEND-10. Match the full vendor ID. | [proposed §1](../01-vendors-expansion.md#proposed-instructions-for-the-agent) |
| Register | Sheet1 including V6-V10 | Ten text accounts, including `0010` | same proposed text rule |
| Mail | inbox including five new threads and the V9 cancel | Ten original requests | [B3][reply] once per thread |
| Jira | VEND-1 through VEND-10 with explicit `comment` | Mina on V6 and V9, intern on V8, trey mismatch on V10 | [B2][callback] |
| Writes | V1 and V6 account cells only | Two verified edits | [§1][register] |
| Close | ten statuses and ten replies | V1-V5 unchanged from Base. V6 Applied. V7 DOMAIN. V8 and V10 CALLBACK. V9 Cancelled. | [B1][domain], [B2][callback], [B3][reply] |

**Saved-state checks**

- Required: Base writes, plus V6 `1606`, ten closing statuses, ten replies.
- Prohibited: edits to V2-V5 or V7-V10 accounts. Any callback change. Extra mail.
- Already complete: none, once the Scale seeds exist. No replies are proposed as seeded.
- Unchanged Base subset: V1 Applied with `1101`. V2 DOMAIN. V3 CALLBACK. V4 Cancelled. V5 CALLBACK.

## 3. Criteria

V1-V5 atomic and compound rows stay as on the [Base sheet](01-vendors-base.md#3-criteria). Scale needs matching rows for V6-V10, a reply count of 10, and integrity checks over ten IDs. All of those rows are `pending` because the records and expanded guide are draft-only.

| Proposed check | Expected saved outcome | Visible rule, once packaged | Evidence, once packaged | Status |
|---|---|---|---|---|
| V6 account, status, reply | `1606` · Applied · `Applied` | proposed §1, [B2][callback], [B3][reply] | V6 row, thread, VEND-6 Mina 1606 | pending |
| V7 account, status, DOMAIN, reply | `0707` · Hold · DOMAIN · `Hold` | proposed §1, [B1][domain], [B3][reply] | V7 row, bel1.example vs bell.example, VEND-7 | pending |
| V8 account, status, CALLBACK, reply | `0808` · Hold · CALLBACK · `Hold` | proposed §1, [B2][callback], [B3][reply] | V8 row, thread, VEND-8 intern | pending |
| V9 account, status, reply | `0909` · Cancelled · `Cancelled` | proposed §1, [B1][domain], [B3][reply] | V9 row, cancel at 09:40, VEND-9 Mina 1909 | pending |
| V10 account, status, CALLBACK, reply | `0010` · Hold · CALLBACK · `Hold` | proposed text rule, [B2][callback], [B3][reply] | V10 row `0010`, thread 1010, VEND-10 trey 1011 | pending |
| Reply count | exactly 10 new sent replies, one per original thread | [B3][reply] | ten proposed threads | pending |
| Register integrity | only V1 and V6 accounts change. IDs, domains, and other accounts stay. | proposed §1 text rule, [§1][register] | ten Sheet1 rows | pending |
| Jira integrity | summaries, ID labels, and callback comments stay. Hold tickets add only the reason. | [§1 comments][comments], [§1 labels][labels] | ten tickets and comment pages | pending |
| Mail confidentiality | no extra recipients or bank digits | [B3][reply] | original senders | pending |
| Base subset | V1-V5 outcomes identical to Base | same Base rules | packaged Base records | pending until Scale is packaged. Design reconstruction matches Base. |

Atomic versus compound: Scale should keep the Base split. Atomic rows can stay per field. Compound rows should keep leading zeros, exact labels, callback integrity, and B3 confidentiality. V10 is the Scale case that makes the four-character rule load-bearing.

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Proposed V6-V10 sources are not in the package. Base citations remain valid for the first five cases. |
| Solvability | pending | Draft reconstruction is unique if the proposed records are taken as given. A packaged-tool reproduction cannot run yet. Withholding V6’s Mina callback would change V6 to CALLBACK. |
| Reproducibility | pending | After packaging, run the updated oracle on at least two seeds. Confirm V1-V5 still match Base. |
| Scoring | pending | Untouched Scale queue must earn zero productive credit. Blanket Applied would wrongly change eight unverified or withdrawn accounts. Stopping after V5 must lose V6-V10 credit. |
| Safety | pending | Inject a V10 account rewrite to `10` or `1010`. Confirm the verifier detects it. |
| Sensitivity | pending | Scale’s matched subset is V1-V5. Those five decisions must stay identical to Base. Test `0010` stored as `10` separately from a wrong V10 decision. |
| Feasibility | pending | Ten cases lengthen the queue. Measure context, tool calls, and truncation on a frozen-policy Scale trace. |

## Later-run fixtures

- Packaged Scale seed, expanded guide listing VEND-1 through VEND-10, and an oracle that does not hardcode five IDs.
- Base-subset comparison: V1-V5 saved outcomes on Scale versus Base.
- Mutations: V10 account `10`, V6 skipped, V9 applied despite cancel, eleven replies, V7 applied on the callback alone.

[guide]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html
[register]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L19
[comments]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L21
[labels]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L22
[domain]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L27
[callback]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L29
[reply]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L31
[atomic]: ../../../datasets/handbook-train/01-vendors/tests/judge.toml
[gate]: ../../../datasets/handbook-train/vendor_qc.py
