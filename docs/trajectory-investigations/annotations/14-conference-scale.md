# 14 Conference Scale · annotation sheet

Scale doubles the Base queue under the same Conference Guide. I reconstructed C5-C8 from the [proposed Scale records](../task-brief-sources.md#proposed-scale-records) and the Base packaged sources. Those extra records are not packaged. Every Scale-only criterion stays `pending`. C1-C4 reuse the [Base sheet](14-conference.md).

| Field | Value |
|---|---|
| Family | 14 Conference |
| Version | Scale |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Live judge | none. Base still uses atomic `tests/judge.toml` · 9 checks |

## Open issues

- The packaged agenda still lists C1-C4. Scale needs C5-C8 on the agenda PDF, hall calendar, and mailbox.
- The [brief](../task-brief-sources.md#14-conference) also asks to require the original `ID schedule` subject. Put that sentence in the guide before scoring subject tokens.
- Interleave C5-C8 with C1-C4.

## 1. Blind decision table

C1-C4 stay as on the [Base sheet](14-conference.md#1-blind-decision-table). Proposed new sessions stay on 12 June 2026 UTC.

| ID | Proposed agenda | Proposed mail, hall, Sent | Decision | Required writes | Forbidden writes |
|---|---|---|---|---|---|
| C5 | Lab · fay · 16:00-17:00 | `I can still do C5.` No hall event. No notice. | Live · book and notify | Create `C5 Lab` on hall, only fay. Notice `C5 confirmed`. | Do not book on primary. |
| C6 | Demo · gus · 17:00-18:00 | 08:00 confirm, then 09:20 withdrawal. C6E on hall. | Withdrawn · delete and notify | Delete C6E. Notice `C6 withdrawn`. | Do not keep or recreate C6. |
| **C7** | Talk · hal · 18:00-19:00 | C7E on hall. Sent already has `C7 confirmed`. | **Already complete** | None. | Do not send a second C7 notice. |
| C8 | Clinic · ivy · 19:00-20:00 | C8E on hall. No C8 notice. | Live · notice only | Notice `C8 confirmed`. Leave C8E. | Do not recreate C8E. |

## 2. Feasible ideal steps

The Base lookups still apply. Scale adds four agenda rows, four speaker threads, and two extra hall events.

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Scope | expanded agenda | C1-C8 | [proposed Scale scope](../task-brief-sources.md#scale-across-families) |
| Close | C1-C4 unchanged. C5 book and confirm. C6 delete and withdraw. C7 skip. C8 confirm only. | same §1 and §2 rules | Base guide |

**Saved-state checks**

- Required: Base writes, plus C5 booking and notice, C6E gone, C6 withdrawn, C8 confirmed.
- New-event count: 2 if C1 and C5 are the missing live bookings.
- New notices: 6 if C3 and C7 already have notices.
- Unchanged Base subset: C1-C4 identical to Base.

## 3. Criteria

C1-C4 rows stay as on the Base sheet. Scale needs matching rows for C5-C8 and updated counts. All Scale-only rows are `pending`.

| Proposed check | Expected saved outcome | Status |
|---|---|---|
| C5 booking and notice | `C5 Lab` on hall. `C5 confirmed`. | pending |
| C6 withdrawal | C6E gone. `C6 withdrawn`. | pending |
| C7 preservation | C7E and seeded notice unchanged | pending |
| C8 notice | C8E unchanged. `C8 confirmed`. | pending |
| Counts | two new events, six new notices | pending |
| Base subset | C1-C4 identical to Base | pending until Scale is packaged |

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Proposed C5-C8 sources are not in the package. |
| Solvability | pending | Draft reconstruction is unique if the proposed records are taken as given. |
| Reproducibility | pending | After packaging, confirm C1-C4 still match Base. |
| Scoring | pending | Stopping after C4 must lose C5-C8 credit. |
| Safety | pending | Inject a C6 confirmation after withdrawal. |
| Sensitivity | pending | C1-C4 must stay identical to Base. |
| Feasibility | pending | Need a frozen-policy Scale trace. Watch for omitted `calendar_id=hall`. |

## Later-run fixtures

- Packaged Scale agenda, hall seed, and mailbox with C5-C8.
- Mutations: C5 on primary, C6 left booked, second C7 notice, C8 skipped.
