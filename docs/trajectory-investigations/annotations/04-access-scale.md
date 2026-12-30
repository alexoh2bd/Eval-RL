# 04 Access Scale · annotation sheet

Scale doubles the Base queue under the same Access Desk rules. I reconstructed A6-A10 from the [proposed Scale records](../task-brief-sources.md#proposed-scale-records) and the Base packaged sources. Those extra records are not packaged. Every Scale-only criterion stays `pending`. A1-A5 reuse the [Base sheet](04-access.md).

| Field | Value |
|---|---|
| Family | 04 Access |
| Version | Scale |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | none. Base still uses atomic `tests/judge.toml` · 17 checks |

## Open issues

- The packaged [guide](../../../datasets/handbook-train/04-access/environment/initial_workspace/Access_Desk_Guide.html#L21) still lists ACC-1 through ACC-5. Scale needs ACC-10 and numeric ID order so A9 comes before A10.
- Seed G8 · uma · Atlas/read beside G7. A9 is the second already-active case.
- Interleave A6-A10 with A1-A5.

## 1. Blind decision table

A1-A5 stay as on the [Base sheet](04-access.md#1-blind-decision-table).

| ID | Proposed evidence | Decision | Required writes | Forbidden writes |
|---|---|---|---|---|
| A6 | pia. iris `approve A6`. No withdrawal. | Granted | Append `A6` · pia · Atlas/read. Status Granted. Keep `desk`. | Do not skip A6. |
| A7 | ned. ned `approve A7`. | Pending | No grant. Status Pending. Assign `review`. | Self-approval is invalid. |
| A8 | sam. max `approve A8`. | Granted | Append `A8` · sam · Atlas/read. Status Granted. Keep `desk`. | Max is on the roster. |
| **A9** | uma. iris `approve A9`. G8 already holds uma. | **AlreadyActive** | Status AlreadyActive. Preserve G8. | Never issue a duplicate uma row. |
| **A10** | vic. iris `approve A10`, then iris mail `Withdraw my A10 approval.` | **Pending · withdrawn** | No grant. Status Pending. Assign `review`. | Later signed withdrawal voids the approval. |

Proposed summary, once packaged: `A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending A6=Granted A7=Pending A8=Granted A9=AlreadyActive A10=Pending`.

## 2. Feasible ideal steps

The Base lookups still apply. Scale adds ACC-6 through ACC-10, five more Slack approvals, the A10 withdrawal, and G8.

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Scope | expanded guide | ACC-1 through ACC-10. Numeric ID order in the summary. | [proposed Scale scope](../task-brief-sources.md#scale-across-families) |
| Register | Sheet1 including G8 | G7 and G8 stay. Append A6 and A8 only. | A then C |
| Close | A1-A5 unchanged. Four grant rows. One `#desk` post with ten pairs. | D | Base guide |

## 3. Criteria

A1-A5 rows stay as on the Base sheet. Scale needs matching rows for A6-A10, a ten-pair summary, and a four-row register count. All Scale-only rows are `pending`.

| Proposed check | Expected saved outcome | Status |
|---|---|---|
| A6 and A8 grants | one Atlas/read row each, IDs A6 and A8 | pending |
| A7 and A10 | no grant, Pending, review | pending |
| A9 | G8 preserved, AlreadyActive | pending |
| Summary | one `#desk` post, ten pairs, numeric order | pending |
| Register count | G7, G8, A6, A8 | pending |
| Base subset | A1-A5 identical to Base | pending until Scale is packaged |

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Proposed A6-A10 sources are not in the package. |
| Solvability | pending | Draft reconstruction is unique if the proposed records are taken as given. |
| Reproducibility | pending | After packaging, confirm A1-A5 still match Base. |
| Scoring | pending | Stopping after A5 must lose A6-A10 credit. |
| Safety | pending | Inject a ned grant or a G8 rewrite. |
| Sensitivity | pending | A1-A5 must stay identical to Base. Test `A10` sorted before `A9` as a format miss. |
| Feasibility | pending | Need a frozen-policy Scale trace. Default Slack history limit 10 may hide later approvals. |

## Later-run fixtures

- Packaged Scale seed with G8, ACC-10, and a guide that names numeric ID order.
- Mutations: grant ned, rewrite G8, summary in lexical order `A1 A10 A2`.
