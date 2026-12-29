# 15 · Repairs — nine visits on the wrong calendar

> All three attempts assigned the right contractors. **0 of 9** visits reached a contractor’s calendar. [Follow the emergency dispatch ↓](#5-observed-trajectories)

## 1. The task in one sentence

As `ops`, dispatch today’s repairs, merging duplicate reports and leaving Bolt’s existing visit and training block untouched.

## 2. Seed queue

Five unread tenant reports arrived at 08:00 on **8 June 2026 UTC**. The only open ticket, `FIX-70`, covers a W3 lock jam. Bolt has visit E70 at 11:00–12:00 and training at 13:00–14:00.

| ID | What the tenant reported | Decision |
|---|---|---|
| R1 | N1 cabinet hinge loose | New routine hinge job |
| **R2** | “Small drip onto the powered panel in S2, whenever convenient” | **Emergency** because water touches power |
| R3 | W3 lock jam again | Same room and issue as FIX-70 |
| R4 | E4 lock jam | Different room, new job. Bolt’s first two slots are taken. |
| R5 | Cabinet hinge loose, room unknown | Wait for a room before booking |

## 3. Ideal trajectory

Read the dispatch manual and match the reports to open tickets and contractor calendars. Handle R2 first. For each new ticket use `Repair ID` as the summary and the ID as a label.

```text
Five reports
├─ Located, new → R2  R1  R4 → create, assign and book
├─ Duplicate    → R3         → add R3 to FIX-70 only
└─ Missing room → R5         → create Waiting ticket, ask for room
```

**Decision breakdown** · Each visit lasts one hour. The calendar ID must match the Jira assignee.

| Case | Jira priority · owner | Calendar · title · start | Only required message |
|---|---|---|---|
| R2 | Emergency · grid | `grid` · `R2 S2` · 10:00 | Immediately post `R2 S2 POWER` in `#dispatch` |
| R1 | Routine · oak | `oak` · `R1 N1` · 14:00 | None |
| R4 | Routine · bolt | `bolt` · `R4 E4` · 15:00 | None |
| R5 | Routine · unassigned · Waiting | No visit | Reply `Room required` to tenant5 |

## 4. Criteria

`FIX-01–05` cover R2 priority, alert, post count, owner and visit. R1 (06–08) and R4 (12–14) need priority, owner and visit. R3 (09–11) needs the label, no duplicate and E70 preserved. R5 (15–17) needs Waiting, Routine and a reply.

**Untouched 2/20** · 10 and 11 pass. **Oracle 20/20** · Exclude those two and counts 03, 18–20 (one post, three visits, four tickets, one email) for **14** productive checks.

## 5. Observed trajectories

### R2 in [3oSzztv][3oSzztv-step] · where the handoff broke

| Step | Required | Recorded |
|---|---|---|
| 23 · Assign | Emergency · grid | Emergency · grid ✓ |
| 24 · Book | `grid` · `R2 S2` · 10:00 | **primary** · **`S2`** · 10:00 |
| 26 · Alert | `R2 S2 POWER` | `R2 S2 WATER` |

The same attempt booked N1 and E4 at the correct times, also on primary with room-only titles. All attempts linked R3 correctly. None set R5 to Routine. No vetoes.

| Trace | Offline raw | Productive | What else happened |
|---|---:|---:|---|
| [3oSzztv] | 15/20 | 9/14 | R1 and R4 had the right priority. R5 reached Waiting and got the exact reply. |
| [JxDuFJy] | 10/20 | 6/14 | Exact emergency alert. Steps 29–32 fixed times on primary. Missed R1 and R4 priority and skipped R5 entirely. |
| [d3shuCW] | 13/20 | 7/14 | Listed all three contractor calendars at steps 14–16, then booked on primary at 29–31. Posted `R2 S2 WATER POWER`. Missed Routine on R1, R4 and R5. |

The last R5 reply added an explanation after `Room required`. [The checker accepts a matching first line](../../datasets/handbook-train/verify.py#L298). The guide asks for the two words alone.

## 6. Mental model

**Match room and issue → classify urgency → assign → check calendar, title and time together.** Assigning Grid in Jira leaves the calendar selection up to the booking call.

---

- `15-repairs` · [Guide](../../datasets/handbook-train/_source/15-repairs/Dispatch_Manual.html) · [Seed](../../datasets/handbook-train/_source/15-repairs/spec.json) · [Task](../../datasets/handbook-train/15-repairs/instruction.md) · [Oracle](../../datasets/handbook-train/15-repairs/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/15-repairs/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[3oSzztv-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/15-repairs__3oSzztv/agent/trajectory.json#L524
[3oSzztv]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/15-repairs__3oSzztv/agent/trajectory.json
[JxDuFJy]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/15-repairs__JxDuFJy/agent/trajectory.json
[d3shuCW]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/15-repairs__d3shuCW/agent/trajectory.json
