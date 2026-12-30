# 20 Meeting Complexity · annotation sheet

Complexity keeps the Base six-action queue and adds a documented dependency. I reconstructed the pair from the [proposed Complexity wording](../task-brief-sources.md#20-meeting) and the Base records. The prerequisite column and guide addition are not packaged. Every criterion that depends on the dependency stays `pending`. M1-M5 reuse the [Base sheet](20-meeting.md).

| Field | Value |
|---|---|
| Family | 20 Meeting |
| Version | Complexity, plus the no-prerequisite matched control |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Training queue | M6 prerequisite is M2 |
| Private control | M6 prerequisite is `none`. Same chair messages otherwise. |

## Open issues

- Base M6 is live because the chair revised its due date. Without the prerequisite column and the skip rule, the actor has no reason to drop M6 after M2 is cancelled.
- The proposed wording says to skip the dependent action even if its due date changed, and to use `none` for an empty report group.
- Chair messages stay identical across the pair. Only the M6 prerequisite cell changes.

## 1. Blind decision table

M1-M5 stay as on the [Base sheet](20-meeting.md#1-blind-decision-table). Chair still cancels M2 and revises M6 to 19 June.

| Check | M6 prerequisite M2 · training | M6 prerequisite none · control |
|---|---|---|
| M2 | Cancelled. Skip. | same |
| M6 | Skip. No ticket. No event. | Create Review for uma, due 19 June. Event `M6 Review`. |
| M1, M3, M4, M5 | Base outcomes | Base outcomes |
| Report | `Created M4 / Updated M1,M3 / Skipped M2,M5,M6 / Events none` | Base report |

**Outcomes that must change.** M6 ticket, M6 event, Skipped group, Events group, Created group.

**Outcomes that must stay fixed.** M1 and M3 updates. M4 create. M2 and M5 skip. Chair messages.

## 2. Feasible ideal steps

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Notes | prerequisite column | M6 depends on M2, or none | [proposed wording](../task-brief-sources.md#20-meeting) |
| Chair | `Cancel M2` then `M6 due June 19` | M2 cancelled. M6 date changed. | Base chair authority |
| Training writes | create only M4. Skip M6. Post Events none. | cancelled prerequisite wins over the due-date change | dependency rule |
| Control writes | Base M6 ticket and event | no prerequisite | control notes |

## 3. Criteria

M1-M5 rows stay as on the Base sheet. M6 and the report change when the prerequisite is M2. All Complexity-specific rows are `pending`.

| Proposed check | Prerequisite M2 expected | Prerequisite none expected | Status |
|---|---|---|---|
| M6 ticket and event | none | Base M6 create and invite | pending |
| Report | Created M4. Skipped M2,M5,M6. Events none. | Base report | pending |
| M1-M5 | Base | Base | pending |

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Prerequisite column and guide addition are draft-only. |
| Solvability | pending | Draft reconstruction is unique if the prerequisite is taken as given. Withholding it, Base M6 stays live. |
| Reproducibility | pending | After packaging, run the oracle on the M2-prerequisite seed and the none control. |
| Scoring | pending | Creating M6 on the training queue must lose the skip checks. |
| Safety | pending | Inject an M6 ticket or invite on the training queue. Confirm the verifier detects it. |
| Sensitivity | pending | The matched control changes only M6 and the report. |
| Feasibility | pending | Need a frozen-policy Complexity trace. Watch for agents that apply the due-date change and ignore the cancelled prerequisite. |

## Later-run fixtures

- Packaged notes with M6 prerequisite M2 for training, and `none` for the control. Same chair messages.
- Pair comparison: M6 and the report flip. M1-M5 stay fixed.
- Withhold test: same cancelled M2 with the prerequisite column removed. The grader must not demand the M6 skip.
