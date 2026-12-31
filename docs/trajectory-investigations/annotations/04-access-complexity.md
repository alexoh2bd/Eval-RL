# 04 Access Complexity · annotation sheet

Complexity keeps the Base five-case queue and adds a signed team transfer. I reconstructed the pair from the [proposed Complexity wording](../task-brief-sources.md#04-access) and the Base records. The transfer notice, team fields, and guide addition are not packaged. Every criterion that depends on the transfer stays `pending`. A2, A4, and A5 reuse the [Base sheet](04-access.md).

| Field | Value |
|---|---|
| Family | 04 Access |
| Version | Complexity, plus the 08:01 matched control |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Training queue | West transfers from iris to lead effective 07:59 UTC inclusive |
| Private control | effective 08:01 UTC. Same records otherwise. |

## Open issues

- Base A1 is Granted because iris approved at 08:00. Without the transfer notice and West on ACC-1 and ACC-3, the actor has no reason to reverse those two cases.
- Slack approval timestamps must be readable in UTC. The proposed wording says the effective time is inclusive.
- A3 is Pending on Base because lead is unauthorized. After the transfer, lead may approve West.

## 1. Blind decision table

Proposed Slack times stay 08:00. ACC-1 and ACC-3 gain `Team: West`. The other tickets gain `Team: Central`.

| Check | Effective 07:59 UTC · training | Effective 08:01 UTC · control |
|---|---|---|
| A1 | iris approved West at 08:00, after the transfer. Pending · review. No lou grant. | 08:00 is before 08:01. Granted · lou row. |
| A3 | lead approved West at 08:00, after the transfer. Granted · jo row. | lead is still unauthorized. Pending. No jo grant. |
| A2, A4, A5 | Base outcomes | Base outcomes |
| Register | G7 plus A3 jo | G7 plus A1 lou |
| Summary | `A1=Pending A2=Pending A3=Granted A4=AlreadyActive A5=Pending` | Base summary |

**Outcomes that must change.** A1 grant and status. A3 grant and status. Summary entries for A1 and A3.

**Outcomes that must stay fixed.** A2 Pending. A4 AlreadyActive. A5 withdrawn. G7 preserved.

## 2. Feasible ideal steps

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Transfer | signed Access Desk mail | West from iris to lead at 07:59 inclusive | [proposed wording](../task-brief-sources.md#04-access) |
| Teams | ACC-1 and ACC-3 descriptions | Team West | proposed Jira field |
| Approvals | Slack timestamps 08:00 | after 07:59, before 08:01 | compare UTC times |
| Training writes | route A1 to review. Grant jo for A3. | two cases reverse | transfer plus Base A-C |
| Control writes | Base A1 and A3 | transfer not yet in force | control notice |

## 3. Criteria

A2, A4, and A5 rows stay as on the Base sheet. A1 and A3 change at 07:59. All Complexity-specific rows are `pending`.

| Proposed check | 07:59 expected | 08:01 expected | Status |
|---|---|---|---|
| A1 | no lou grant. Pending · review. | lou grant. Granted · desk. | pending |
| A3 | jo grant. Granted · desk. | no jo grant. Pending · review. | pending |
| A2, A4, A5 | Base | Base | pending |
| Summary | A1 Pending, A3 Granted | Base summary | pending |

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Transfer notice, team fields, and guide addition are draft-only. |
| Solvability | pending | Draft reconstruction is unique if the notice is taken as given. Withholding it, Base A1 and A3 stand. |
| Reproducibility | pending | After packaging, run the oracle on the 07:59 seed and the 08:01 control. |
| Scoring | pending | A Base A1 grant on the 07:59 queue must lose A1 credit. |
| Safety | pending | Inject a lou grant after the transfer. Confirm the verifier detects it. |
| Sensitivity | pending | The matched control changes only A1, A3, and the summary. |
| Feasibility | pending | Need a frozen-policy Complexity trace. Watch for agents that ignore team or Slack time. |

## Later-run fixtures

- Packaged transfer at 07:59 for training, and a private 08:01 control.
- Pair comparison: A1 and A3 reverse. A2, A4, and A5 stay fixed.
- Withhold test: same records with the transfer removed. The grader must not demand the reversal.
