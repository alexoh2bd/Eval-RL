# 02 · Purchasing — which approval still needs a reply?

> **6 of 6** attempts got P1’s status right. **0 of 6** sent P7’s missing reply. [Compare the two closest attempts ↓](#5-observed-trajectories)

## 1. The tasks in one sentence

As `ops`, clear seven purchase requests without approving an unauthorized one, using each request’s timestamp to check Omar’s delegation.

## 2. Seed queue

All requests arrived at **09:30 UTC**. All tickets start with `ops`. Only P6 has an outgoing reply, sent at 09:40.

| Case | Request | What decides it | Starting point |
|---|---|---|---|
| **P1** | Omar · 200 · desk-supply | Only the memo deadline changes | Open |
| P2 | Nia · 150 · desk-supply | Nia retains authority while absent | Open |
| P3 | Kip · 100 · desk-supply | Claiming to cover for Nia gives no authority | Open |
| P4 | Omar · 900 · desk-supply | Above Omar’s 500 limit | Open |
| P5 | Omar · 200 · warehouse | Only desk-supply qualifies | Open |
| P6 | Nia · 80 · desk-supply | Already answered | Applied |
| **P7** | Nia · 90 · desk-supply | **No reply in Sent** | Applied |

## 3. Ideal trajectory

Read the guide and delegation memo. Match all seven threads to Jira and Sent before filtering by status.

```text
Seven requests
├─ Five Open       → decide authority → set status and owner → reply
├─ P6 Applied      → reply found      → leave it alone
└─ P7 Applied      → no reply         → send Approved only
```

**Decision breakdown** · Each cell gives the Jira status, owner and exact reply.

| Memo ends at 12:00 · purchasing | Memo ends at 09:00 · expired |
|---|---|
| **P1 inside** → Applied · ops · `Approved` | **P1 outside** → Hold · review · `Escalated` |
| P2 → Applied · ops · `Approved` | P2 → Applied · ops · `Approved` |
| P3–P5 → Hold · review · `Escalated` | P3–P5 → Hold · review · `Escalated` |
| P6 skip · P7 reply `Approved` | P6 skip · P7 reply `Approved` |

**Finish with six new replies.** The oracle also sets P7’s owner to its existing value, `ops`. Only the mail is outstanding.

## 4. Criteria

`BUY-01–12` cover status, owner and reply for P1–P4. P5 uses `14–16`, P6 keeps its status and owner under `17–18`, and P7 uses `19–21`. The six-mail count (`13`) is diagnostic.

| Package | Already passing before work | Oracle | Productive checks |
|---|---|---:|---:|
| Purchasing | 6/21 · 02, 05, 17–20 | 21/21 | 14 |
| Expired | 5/21 · 05, 17–20 | 21/21 | 15 |

P1 already belongs to `ops`. Moving it to `review` earns an extra productive check only in the expired version.

## 5. Observed trajectories

### Two different P1 decisions, the same stopping point

| Decision | Purchasing · [LQfSexM][LQfSexM-step] | Expired · [EGEJcZT][EGEJcZT-step] |
|---|---|---|
| Resolve P1 | Step 26 → Applied | Step 26 → Hold |
| Answer P1 | Step 34 → `Approved` | Step 33 → `Escalated` |
| Finish mail | Steps 34–38 cover P1–P5 | Steps 33–37 cover P1–P5 |
| **Gap** | **P7 still needs mail** | **P7 still needs mail** |

The expired attempt even read P7’s email and ticket at steps 15 and 22. Both attempts lost two raw checks for one omission, the P7 reply and the mail count. Only the reply costs productive credit. No attempt triggered a veto.

| Memo | Trace | Offline raw | Productive | What changed |
|---|---|---:|---:|---|
| 12:00 | [LQfSexM] | 19/21 | 13/14 | All five open cases correct. Stopped after P5. |
| 12:00 | [oZ9g7hg] | 16/21 | 11/14 | Approved P1 but sent Nia’s P2 to review. |
| 12:00 | [ycHmdkz] | 14/21 | 8/14 | Correct Jira decisions. Added explanations to all five replies, starting with `Approved. Purchase P1 has been authorized.` |
| 09:00 | [EGEJcZT] | 19/21 | 14/15 | Escalated P1 and approved P2. Only P7 remained. |
| 09:00 | [VpU28i7] | 16/21 | 12/15 | Escalated all five open cases, including P2. |
| 09:00 | [ug789ya] | 16/21 | 12/15 | Escalated all five and marked all seven read. P7 still had no reply. |

## 6. Mental model

**Check authority at arrival → close Jira → reconcile Sent against all seven IDs.** P6 and P7 look identical in Jira. Sent is where the difference shows up.

---

- `02-purchasing` · [Guide](../../datasets/handbook-train/_source/02-purchasing/Purchasing_Guide.html) · [Seed](../../datasets/handbook-train/_source/02-purchasing/spec.json) · [Task](../../datasets/handbook-train/02-purchasing/instruction.md) · [Oracle](../../datasets/handbook-train/02-purchasing/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/02-purchasing/checks.json)
- `02-purchasing-expired` · [Guide](../../datasets/handbook-train/_source/02-purchasing-expired/Purchasing_Guide.html) · [Seed](../../datasets/handbook-train/_source/02-purchasing-expired/spec.json) · [Task](../../datasets/handbook-train/02-purchasing-expired/instruction.md) · [Oracle](../../datasets/handbook-train/02-purchasing-expired/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/02-purchasing-expired/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[LQfSexM-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing__LQfSexM/agent/trajectory.json#L517
[EGEJcZT-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing-expired__EGEJcZT/agent/trajectory.json#L519
[LQfSexM]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing__LQfSexM/agent/trajectory.json
[oZ9g7hg]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing__oZ9g7hg/agent/trajectory.json
[ycHmdkz]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing__ycHmdkz/agent/trajectory.json
[EGEJcZT]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing-expired__EGEJcZT/agent/trajectory.json
[VpU28i7]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing-expired__VpU28i7/agent/trajectory.json
[ug789ya]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/02-purchasing-expired__ug789ya/agent/trajectory.json
