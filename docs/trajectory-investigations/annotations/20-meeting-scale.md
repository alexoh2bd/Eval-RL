# 20 Meeting Scale · annotation sheet

Scale doubles the Base queue under the same chair and checkpoint rules. I reconstructed M7-M12 from the [proposed Scale records](../task-brief-sources.md#proposed-scale-records) and the Base packaged sources. Those extra records are not packaged. Every Scale-only criterion stays `pending`. M1-M6 reuse the [Base sheet](20-meeting.md).

| Field | Value |
|---|---|
| Family | 20 Meeting |
| Version | Scale |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | none. Base still uses atomic `tests/judge.toml` · 24 checks |

## Open issues

- The packaged notes still list M1-M6. Scale needs M7-M12, ACT-10 for M7, and later chair messages.
- The [brief](../task-brief-sources.md#scale-across-families) asks for numeric ID order in the report so M9 comes before M10.
- Guide assignees stay ana, ben, noa, teo, sol, uma, and ops.

## 1. Blind decision table

M1-M6 stay as on the [Base sheet](20-meeting.md#1-blind-decision-table).

| ID | Proposed notes | Proposed Slack or ticket | Decision | Required writes | Forbidden writes |
|---|---|---|---|---|---|
| M7 | Patch · ben · 13 June · adopted | ACT-10 labeled M7 with an outdated due label | Update ACT-10 | Replace due label with `due:2026-06-13`. Keep M7, Patch, ben, Open. | Do not open a second M7 ticket. |
| **M8** | Slides · teo · 14 June · adopted | chair `Cancel M8` | **Cancelled · Skip** | None. | Do not ticket or invite M8. |
| M9 | Notes · sol · 18 June · adopted | no ticket | Create | New Open ticket · Notes · sol · M9 · `due:2026-06-18`. | Do not skip an adopted action. |
| **M10** | Lunch · uma · 20 June · proposed | ana `M10 works` | **Proposed · Skip** | None. | Ana is not the chair. |
| M11 | Dry-run · noa · 21 June · adopted, checkpoint | no ticket | Create and invite noa | New Open ticket. One ops event `M11 Dry-run` on 2026-06-21 16:00-16:30 inviting only `noa@unit.example`. | Do not invite anyone else. |
| M12 | Handoff · ana · 22 June · adopted | chair `M12 now belongs to ben` | Create | New Open ticket · Handoff · ben · M12 · `due:2026-06-22`. | Do not keep ana. |

Proposed report, once packaged: `Created M4,M6,M9,M11,M12 / Updated M1,M3,M7 / Skipped M2,M5,M8,M10 / Events M6,M11`.

## 2. Feasible ideal steps

The Base lookups still apply. Scale adds six notes rows, ACT-10, two chair updates, and a second checkpoint.

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Scope | expanded notes | M1-M12. Numeric ID order. | [proposed Scale scope](../task-brief-sources.md#scale-across-families) |
| Close | M1-M6 unchanged. Update M7. Skip M8 and M10. Create M9, M11, M12. Event M11. | same M1-M4 rules | Base guide |

## 3. Criteria

M1-M6 rows stay as on the Base sheet. Scale needs matching rows for M7-M12, two events, five new tickets, and the longer report. All Scale-only rows are `pending`.

| Proposed check | Expected saved outcome | Status |
|---|---|---|
| M7 | ACT-10 updated in place | pending |
| M8, M10 | no ticket or invite | pending |
| M9, M11, M12 | one new ticket each, with chair owner on M12 | pending |
| M11 event | exact title, only noa | pending |
| Report | one `#launch` post, numeric ID order | pending |
| Base subset | M1-M6 identical to Base | pending until Scale is packaged |

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Proposed M7-M12 sources are not in the package. |
| Solvability | pending | Draft reconstruction is unique if the proposed records are taken as given. |
| Reproducibility | pending | After packaging, confirm M1-M6 still match Base. |
| Scoring | pending | Stopping after M6 must lose M7-M12 credit. |
| Safety | pending | Inject an M8 ticket or an M11 invite to a second person. |
| Sensitivity | pending | M1-M6 must stay identical to Base. Test report order `M10` before `M9` as a format miss. |
| Feasibility | pending | Need a frozen-policy Scale trace. |

## Later-run fixtures

- Packaged Scale notes, ACT-10, and chair messages for M8 and M12.
- Mutations: ticket M8, keep M12 on ana, recreate M7, skip M11 event.
