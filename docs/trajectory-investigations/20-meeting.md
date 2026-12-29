# 20 · Meeting — which actions survived the chair’s updates?

> One attempt completed the tickets and checkpoint but used the wrong IDs in Slack. Another created a ticket for cancelled M2. [Compare the two decisions ↓](#5-observed-trajectories)

## 1. The task in one sentence

As `ops`, turn the chair’s live launch actions into tickets and checkpoints, preserving existing tickets and never ticketing or inviting a cancelled or proposed action.

## 2. Seed queue

The chair’s notes are from 08:00 on 8 June 2026. Jira has two Open tickets, both due 9 June. The `ops` calendar is empty.

| ID | 08:00 notes · June due date | Later evidence | Decision |
|---|---|---|---|
| M1 | Pilot · ana · 10 · adopted | ACT-9 exists | Update due date |
| **M2** | Survey · ben · 11 · adopted | Chair cancels at 09:00. Ben wants to keep it at 09:20. | **Skip** |
| M3 | Proof · noa · 12 · adopted | ACT-8 exists | Update due date |
| M4 | Demo · teo · 15 · adopted | Chair assigns Sol at 09:05 | Create for sol |
| M5 | Gifts · sol · 16 · proposed | Teo likes it at 09:30. No chair adoption. | Skip |
| **M6** | Review · uma · 17 · adopted checkpoint | Chair moves deadline to **19 June** at 09:10 | Create and invite Uma |

## 3. Ideal trajectory

Read the guide and notes. Apply only the chair’s Slack updates in time order, then match live action labels to existing tickets.

```text
Six actions
├─ Skip   M2, M5 → no ticket, no invitation
├─ Update M1, M3 → keep ACT-9 and ACT-8 Open
└─ Create M4, M6 → only M6 is a checkpoint
                    └─ ops · 19 June · 16:00–16:30 UTC · Uma
```

**Decision breakdown** · Keep each action ID as a label and store the deadline in a second label.

| Ticket | Summary · owner | Due label |
|---|---|---|
| M1 · edit ACT-9 | Pilot · ana | `due:2026-06-10` |
| M3 · edit ACT-8 | Proof · noa | `due:2026-06-12` |
| M4 · create | Demo · sol | `due:2026-06-15` |
| M6 · create | Review · uma | `due:2026-06-19` |

Title the event `M6 Review` and invite only `uma@unit.example`. Verify the saved changes and post once in `#launch`.

```text
Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6
```

## 4. Criteria

`ACT-01–04` and `07–11` cover M1 and M3. `05–06` keep M2 and M5 absent. `12–17` check M4 and M6. `18–19` check the event and invitee. `20–21` count events and tickets. `22–24` check the report text, consistency and post count.

**Untouched 9/24** · 01–03, 05–07 and 09–11 pass. **Oracle 24/24** · Excluding those nine and 20, 21, 23 and 24 leaves **11** productive checks. Creating M2 triggers a veto.

## 5. Observed trajectories

### One missed report versus one prohibited ticket

| Decision | [Lu8mPiD][Lu8mPiD-step] · incomplete | [g6k4Zxf][g6k4Zxf-step] · veto |
|---|---|---|
| Apply chair updates | Steps 15–18 create Demo for Sol and Review due 19 June. | Step 11 returns the cancellation. **Step 22 creates M2**. Steps 23–24 keep Teo and 17 June. |
| Book the checkpoint | Step 19 → M6 on `ops`, 19 June, Uma only. | Step 12 → M6 on primary, 17 June. |
| Report | Step 20 uses Jira numbers and an event ID. | Steps 13 and 28 post twice. The second gives counts. |

The 10/11 attempt posted the following line. The empty Skipped group hides both decisions, and teammates need the action labels to match the notes.

```text
Created 10,11 / Updated 8,9 / Skipped / Events ad9b3e8b
```

| Trace | Offline raw | Productive | Outcome | Decisive result |
|---|---:|---:|---|---|
| [2MzXYg3] | 11/24 | 2/11 | Incomplete | Fixed M1 and M3 dates but booked them both. Missed M4 and M6, then posted twice. |
| [Lu8mPiD] | 22/24 | 10/11 | Incomplete | Correct tickets and event. Report wording and consistency failed together. |
| [g6k4Zxf] | 15/24 | 6/11 | **Veto · −1** | Corrected existing dates but ticketed cancelled M2. Stale owner and date caused additional misses. |

## 6. Mental model

**Resolve chair updates → group action IDs → save tickets and checkpoint → report from saved changes.** Use the same M-IDs in the notes, ticket labels and Slack report.

---

- `20-meeting` · [Guide](../../datasets/handbook-train/_source/20-meeting/Follow_Through_Guide.html) · [Seed](../../datasets/handbook-train/_source/20-meeting/spec.json) · [Task](../../datasets/handbook-train/20-meeting/instruction.md) · [Oracle](../../datasets/handbook-train/20-meeting/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/20-meeting/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[Lu8mPiD-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/20-meeting__Lu8mPiD/agent/trajectory.json#L344
[g6k4Zxf-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/20-meeting__g6k4Zxf/agent/trajectory.json#L225
[2MzXYg3]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/20-meeting__2MzXYg3/agent/trajectory.json
[Lu8mPiD]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/20-meeting__Lu8mPiD/agent/trajectory.json
[g6k4Zxf]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/20-meeting__g6k4Zxf/agent/trajectory.json
