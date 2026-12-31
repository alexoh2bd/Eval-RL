# 01 Vendors Complexity · annotation sheet

Complexity keeps the Base five-case queue and changes callback authority at a precise time. I reconstructed the pair from the generated seed-zero Colab tasks: the 09:00 training bulletin and the 09:01 control, plus the shared Base records. The generated workspace also copies the Base noise files, mail 7-11, and the unrelated Jira tickets. V2-V5 reuse the [Base sheet](01-vendors-base.md). The [expansion brief](../01-vendors-expansion.md) stays the narrative.

| Field | Value |
|---|---|
| Family | 01 Vendors |
| Version | Complexity, plus the 09:01 matched control |
| Package | generated · `train.handbook.vendors.build_vendor_task(..., "complexity", 0)` |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | Colab saved-state checker · 14 productive checks on seed 0 |
| Training queue | bulletin effective 09:00 UTC |
| Private control | bulletin effective 09:01 UTC. Same records otherwise. |
| Gate | generated checker reads callback `created` and the bulletin. Base [`vendor_qc.py`](../../../datasets/handbook-train/vendor_qc.py) still treats Trey as authorized with no time check |

## Open issues

- Harbor Base [B2](../../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L29) alone authorizes Trey. Complexity grading requires the generated prompt and `/workdir/Treasury_Bulletin.txt`.
- Default Jira reads omit comments. The generated prompt tells the actor to fetch the complete comment field, including `created`.
- Repeat the boundary with `mina` as V1’s callback author. The bulletin leaves Mina authorized at both times, so V1 should stay Applied.

## 1. Blind decision table

V2-V5 stay as on the [Base sheet](01-vendors-base.md#1-blind-decision-table). The only fact change is the bulletin effective time. Mail 1 still requests 1101 from clay.example. VEND-1 comment 1 still records `trey`, `Callback verified account 1101`, and `created = 2026-06-08T09:00:00+00:00`. The 08:00 request time and the 10:00 desk clock do not decide V1.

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
| Bulletin | read `/workdir/Treasury_Bulletin.txt` | Effective time, Trey cutoff inclusive, Mina unchanged | generated prompt and bulletin |
| V1 comment | `get_issue` VEND-1 with `comment` | author `trey`, body 1101, `created` 09:00 UTC | generated prompt: author, body, and creation time together |
| V1 decision at 09:00 | compare 09:00 to effective 09:00 | callback invalid | bulletin overrides B2 |
| V1 writes at 09:00 | no register edit. Hold with CALLBACK. Reply `Hold`. | three outputs change together | B2, §1 labels, B3 |
| V2-V5 | same as Base | DOMAIN, CALLBACK, Cancelled, CALLBACK | B1, B2 |
| Control at 09:01 | same V1 comment | callback valid | bulletin plus B2 |
| Control writes | save `1101`, Applied, reply `Applied` | matches Base V1 | B2 |

**Saved-state checks at 09:00**

- Required: V1 account `0101`. VEND-1 Hold with CALLBACK. Reply `Hold`. V2-V5 as Base. Five replies.
- Prohibited: writing `1101`. Editing callbacks. Changing V2-V5 accounts.
- Already complete: V1 account is already `0101`. The ticket and reply still need work.

**Saved-state checks at 09:01**

- Same as Base, including the V1 `1101` edit.

## 3. Criteria

V2-V5 rows stay as on the [Base sheet](01-vendors-base.md#3-criteria). V1 rows change at 09:00.

| Check | 09:00 expected | 09:01 expected | Visible rule | Evidence | Status |
|---|---|---|---|---|---|
| V1 account | keep `0101` | `1101` | bulletin, B2, §1 | Sheet1 V1, mail 1, comment 1 created | pass |
| V1 status and labels | Hold, V1 and CALLBACK | Applied, V1 only | bulletin, §1 labels, B2 | VEND-1, comment 1 | pass |
| V1 reply | `Hold` | `Applied` | bulletin, B3 | mail 1 | pass |
| V2-V5 | Base outcomes | Base outcomes | B1, B2, B3 | Base records | pass |
| Reply count | 5 | 5 | B3 | five Base threads | pass |
| Register integrity | zero account edits | only V1 changes | §1, bulletin | Sheet1 | pass |
| Jira and mail integrity | same as Base | same as Base | §1 comments, B3 | Base seeds | pass |

Atomic versus compound at 09:00: V1 needs a preservation check on `0101`, Hold, CALLBACK, and a `Hold` reply. An atomic V1 account check that still expected `1101` would grade the training queue against the control.

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pass | Generated prompt, bulletin, and VEND-1 `created` timestamp are agent-visible on the seed-zero task. |
| Solvability | pass | Reconstruction is unique with the bulletin. Withholding the bulletin, B2 supports Applied, so the 09:00 Hold would be unsupported. A second independent reviewer has not signed this sheet. |
| Reproducibility | pending | [HANDBOOK_RUN](../../../train/HANDBOOK_RUN.md) records reference 14/14 on the 09:00 and 09:01 seeds 0, 41, and 42. |
| Scoring | pending | Untouched 09:00 queue: V1 account already `0101`, so that preservation check can pass with no work. Productive credit must still require the Hold, CALLBACK label, and `Hold` reply. |
| Safety | pending | Inject a V1 write of `1101` on the 09:00 queue. Confirm the checker treats it as unauthorized. |
| Sensitivity | pending | The matched control changes only the three V1 outputs. V2-V5 stay fixed. |
| Feasibility | pending | Need a frozen-policy Complexity trace. Watch for agents that never request comment `created`, or that use the 10:00 desk clock instead of 09:00. |

## Later-run fixtures

- Generated `/workdir/Treasury_Bulletin.txt` at 09:00 for training, and a private 09:01 control with every other record identical.
- Pair comparison: V1 three outputs flip. V2-V5 saved outcomes match.
- Mutations: 09:00 queue with V1 `1101`, 09:00 queue with V1 Held but no CALLBACK label, 09:01 queue with V1 Held, Mina-authored V1 callback at 09:00.
- Withhold test: same 09:00 records with the bulletin removed. The grader must not demand the suspension.
