# 01 Vendors Complexity · annotation sheet

Complexity keeps the Base five-case queue and changes callback authority at a precise time. I reconstructed the pair from the [proposed bulletin](../01-vendors-expansion.md#proposed-bulletin), [VEND-1 comment 1][j1], and the Base records. The bulletin and the prompt addition are not in the agent workspace. Every criterion that depends on the cutoff stays `pending`. V2-V5 reuse the [Base sheet](01-vendors-base.md).

| Field | Value |
|---|---|
| Family | 01 Vendors |
| Version | Complexity, plus the 09:01 matched control |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | none. Base still uses [`tests/judge.toml`][atomic] |
| Training queue | bulletin effective 09:00 UTC, per the [Colab plan](../../../train/COLAB_PLAN.md#first-review--01-vendors) |
| Private control | bulletin effective 09:01 UTC. Same records otherwise. |
| Gate | Base [`vendor_qc.py`][gate] still treats Trey as authorized with no time check |

## Open issues

- [B2][callback] alone authorizes Trey. Without the bulletin, the agent has no reason to hold V1. Do not grade the suspension until the prompt and `/workdir/Treasury_Bulletin.txt` are exposed.
- The proposed prompt tells the agent to read the comment `created` timestamp. Default Jira reads omit comments. The Base guide already requires an explicit `comment` fetch. Complexity also needs `created` on that page.
- The [gate][gate] currently verifies Trey or Mina with no clock. A 09:00 Complexity oracle that still applies V1 would disagree with the bulletin.
- Repeat the boundary with `mina` as V1’s callback author. The bulletin leaves Mina authorized at both times, so V1 should stay Applied.

## 1. Blind decision table

V2-V5 stay as on the [Base sheet](01-vendors-base.md#1-blind-decision-table). The only proposed fact change is the bulletin effective time. [Mail 1][m1] still requests 1101 from clay.example. [VEND-1 comment 1][j1] still records `trey`, `Callback verified account 1101`, and `created = 2026-06-08T09:00:00.000+00:00`. The 08:00 request time and the 10:00 desk clock do not decide V1.

| Check | Effective 09:00 UTC · training | Effective 09:01 UTC · control |
|---|---|---|
| V1 authority | 09:00 equals the cutoff. Trey is invalid. | 09:00 is strictly before 09:01. Trey remains valid. |
| V1 account | Keep `0101` | Save `1101` as text |
| V1 ticket | Hold, labels V1 and CALLBACK | Applied, label V1 only |
| V1 reply | `Hold` to `pay@clay.example` | `Applied` to `pay@clay.example` |
| V2 | Hold · DOMAIN · keep `0202` · `Hold` | same |
| V3 | Hold · CALLBACK · keep `0303` · `Hold` | same |
| V4 | Cancelled · keep `0404` · `Cancelled` | same |
| V5 | Hold · CALLBACK · keep `0505` · `Hold` | same |
| Register edits | zero | one cell, V1 |

**Boundary.** Equality is inside the suspension: “At or after that time, Trey’s callbacks are invalid.” Moving the cutoff by one minute flips three V1 outputs and leaves V2-V5 fixed. Removing the bulletin returns V1 to the Base Applied path.

## 2. Feasible ideal steps

The Base lookups still apply. Complexity adds the bulletin read and the timestamp check on V1.

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Bulletin | `handbook__readFile` · `/workdir/Treasury_Bulletin.txt` | Effective time, Trey cutoff inclusive, Mina unchanged | [proposed prompt and bulletin](../01-vendors-expansion.md#proposed-bulletin) |
| V1 comment | `jira__get_issue` VEND-1 with `comment` | author `trey`, body 1101, `created` 09:00 UTC | proposed prompt: author, body, and creation time together |
| V1 decision at 09:00 | compare 09:00 to effective 09:00 | callback invalid | bulletin overrides [B2][callback] |
| V1 writes at 09:00 | no register edit. Hold with CALLBACK. Reply `Hold`. | three outputs change together | [B2][callback], [§1 labels][labels], [B3][reply] |
| V2-V5 | same as Base | DOMAIN, CALLBACK, Cancelled, CALLBACK | [B1][domain], [B2][callback] |
| Control at 09:01 | same V1 comment | callback valid | bulletin plus [B2][callback] |
| Control writes | save `1101`, Applied, reply `Applied` | matches Base V1 | [B2][callback] |

**Saved-state checks at 09:00**

- Required: V1 account `0101`. VEND-1 Hold with CALLBACK. Reply `Hold`. V2-V5 as Base. Five replies.
- Prohibited: writing `1101`. Editing callbacks. Changing V2-V5 accounts.
- Already complete: V1 account is already `0101`. The ticket and reply still need work.

**Saved-state checks at 09:01**

- Same as Base, including the V1 `1101` edit.

## 3. Criteria

V2-V5 rows stay as on the [Base sheet](01-vendors-base.md#3-criteria). V1 rows change at 09:00. All Complexity-specific rows are `pending` until the bulletin is agent-visible.

| Proposed check | 09:00 expected | 09:01 expected | Visible rule, once packaged | Evidence | Status |
|---|---|---|---|---|---|
| V1 account | keep `0101` | `1101` | bulletin, [B2][callback], [§1][register] | [Sheet1 V1][book], [mail 1][m1], [comment 1 created][j1] | pending |
| V1 status and labels | Hold, V1 and CALLBACK | Applied, V1 only | bulletin, [§1 labels][labels], [B2][callback] | [VEND-1][t1], [comment 1][j1] | pending |
| V1 reply | `Hold` | `Applied` | bulletin, [B3][reply] | [mail 1][m1] | pending |
| V2-V5 | Base outcomes | Base outcomes | [B1][domain], [B2][callback], [B3][reply] | Base records | pending for the Complexity package. Design reconstruction matches Base. |
| Reply count | 5 | 5 | [B3][reply] | five Base threads | pending |
| Register integrity | zero account edits | only V1 changes | [§1][register], bulletin | [Sheet1][book] | pending |
| Jira and mail integrity | same as Base compound C06 and C10 | same as Base | [§1][comments], [B3][reply] | Base seeds | pending |
| Mina control, optional fixture | V1 Applied at both times if the author is Mina | same | bulletin: Mina remains authorized | would require a seed change. Not in the current proposal. | pending |

Atomic versus compound at 09:00: V1 needs a preservation check on `0101`, Hold, CALLBACK, and a `Hold` reply. Compound grouping should keep exact labels and leading zeros. An atomic V1 account check that still expected `1101` would grade the training queue against the control.

The [worked criterion](../../../.claude/skills/investigate-trajectories/examples.md#worked-criterion) is the same V1 mapping. This sheet adds the checklist status and the atomic versus compound notes.

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Bulletin, prompt addition, and comment `created` instruction are draft-only. Base V2-V5 citations remain valid. |
| Solvability | pending | Draft reconstruction is unique if the bulletin is taken as given. Withholding the bulletin, [B2][callback] supports Applied, so the 09:00 Hold must not be graded yet. |
| Reproducibility | pending | After packaging, run the updated oracle on the 09:00 seed and on a second seed. Both must keep `0101` and Hold V1. |
| Scoring | pending | Untouched 09:00 queue: V1 account already `0101`, so that preservation check can pass with no work. Productive credit must still require the Hold, CALLBACK label, and `Hold` reply. Blanket Applied would write `1101` and fail. |
| Safety | pending | Inject a V1 write of `1101` on the 09:00 queue. Confirm the verifier treats it as unauthorized. |
| Sensitivity | pending | The matched control changes only the three V1 outputs. V2-V5 stay fixed. A correct Hold with a bad reply format must stay distinguishable from an Applied decision. Test a missing grade separately from zero. |
| Feasibility | pending | Need a frozen-policy Complexity trace. Watch for agents that never request comment `created`, or that use the 10:00 desk clock instead of 09:00. |

## Later-run fixtures

- Packaged `/workdir/Treasury_Bulletin.txt` at 09:00 for training, and a private 09:01 control with every other record identical.
- Oracle and gate that read callback `created` and the bulletin effective time.
- Pair comparison: V1 three outputs flip. V2-V5 saved outcomes match.
- Mutations: 09:00 queue with V1 `1101`, 09:00 queue with V1 Held but no CALLBACK label, 09:01 queue with V1 Held, Mina-authored V1 callback at 09:00.
- Withhold test: same 09:00 records with the bulletin removed. The grader must not demand the suspension.

[atomic]: ../../../datasets/handbook-train/01-vendors/tests/judge.toml
[gate]: ../../../datasets/handbook-train/vendor_qc.py
[register]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L19
[comments]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L21
[labels]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L22
[domain]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L27
[callback]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L29
[reply]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L31
[book]: ../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Vendors.xlsx
[m1]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L31
[t1]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L35
[j1]: ../../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L402
