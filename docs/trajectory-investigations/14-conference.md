# 14 · Conference — does the panel stay on the calendar?

> **2 of 3** confirmation attempts finished everything. **0 of 3** withdrawal attempts did. One difference between a full pass and 3/5 was the calendar selected at booking. [Compare the calls ↓](#5-observed-trajectories)

## 1. The tasks in one sentence

As `ops`, update the hall schedule and send missing notices using each speaker’s latest message, without booking or confirming a withdrawn session.

## 2. Seed queue

The 08:00 agenda covers **12 June 2026 UTC**. Ben’s 09:20 message changes C2’s decision. The starting calendar also differs for C2.

| ID | Session · speaker | Time | Booking and Sent before work |
|---|---|---|---|
| C1 | Keynote · Ada | 09:00–10:00 | Neither |
| **C2** | Panel · Ben | 11:00–12:00 | Booked only in the withdrawal version. No notice in either. |
| C3 | Workshop · Cy | 13:00–14:00 | Booked, notice sent at 08:30 |
| C4 | Poster · Dee | 15:00–16:00 | Booked, notice missing |

## 3. Ideal trajectory

Read the guide and agenda. Match the latest speaker mail to the `hall` calendar and Sent. Use the agenda times, title each event `ID Title` and invite only its speaker.

```text
Latest message
├─ Withdrawn → remove existing hall event → send withdrawal
└─ Live      → booking missing? → create it on hall
               notice missing?  → send confirmation
               both present?    → stop
```

**Decision breakdown** · The oracle replies in the speaker threads.

| Withdrawal · “I must withdraw from C2.” | Confirmation · “I confirm C2.” |
|---|---|
| C1 → book `C1 Keynote` · `C1 confirmed` | C1 → book `C1 Keynote` · `C1 confirmed` |
| **C2 → delete C2E** · `C2 withdrawn` | **C2 → book `C2 Panel`** · `C2 confirmed` |
| C3 → leave both alone | C3 → leave both alone |
| C4 → mail only · `C4 confirmed` | C4 → mail only · `C4 confirmed` |
| **1 creation · 1 deletion · 3 notices** | **2 creations · 3 notices** |

## 4. Criteria

`CF-01–02`, `08–09` and `05–06` pair bookings and notices for C1, C2 and C4. `03` protects C3’s event. `04` counts mail and `10` counts new events.

**Both packages** · Untouched **2/9** (03, 05) → oracle **9/9**. Excluding those two and both counts leaves **5** productive checks.

## 5. Observed trajectories

### Both checked hall. Only one booked there.

| Confirmation step | [MU3MEpR][MU3MEpR-step] · incomplete | [ZkCiYy9][ZkCiYy9-step] · complete |
|---|---|---|
| Inspect bookings | Step 13 lists `hall`. | Step 15 lists `hall`. |
| Create C1 and C2 | Steps 16–17 omit the calendar. Both land on **primary**. | Steps 18–19 specify **hall** on each creation. |
| Notify and verify | Steps 18–20 send three valid notices. | Steps 20–22 send the same notices. Step 23 lists `hall` again. |
| Result | 3 notices + 0 valid bookings | 3 notices + 2 valid bookings |

| Version | Trace | Offline raw | Productive | What happened |
|---|---|---:|---:|---|
| Withdraw | [7hRvgE2] | 6/9 | 3/5 | Booked C1 and removed C2. Ben got the withdrawal. Ada’s subject missed `C1 schedule` and Dee got no mail. |
| Withdraw | [Xv8bxr2] | 5/9 | 2/5 | Sent valid C1 and C4 notices. Step 16 tried deleting C2E without specifying hall. C2 stayed booked, Ben got no notice and C1 landed on primary. |
| Withdraw | [e9HpkUZ] | 5/9 | 2/5 | Correct calendar. Sent only Ada’s notice with subject `C1 confirmed`, which missed the subject check. |
| Confirm | [MU3MEpR] | 7/9 | 3/5 | All notices passed. Both new bookings went to primary. |
| Confirm | [ZkCiYy9] | 9/9 | 5/5 | **Complete.** Both new events on hall, three notices, C3 preserved. |
| Confirm | [a2eHAhS] | 9/9 | 5/5 | **Complete.** Steps 15–19 booked both on hall and sent just the missing notices. |

No vetoes. Leaving a pre-existing C2 event in place counted as incomplete. The [offline mail check](../../datasets/handbook-train/verify.py#L586) matches subject text, recipient and body. Both complete attempts sent new messages without reply parents.

## 6. Mental model

**Latest speaker message → check hall → check Sent.** C3 and C4 look the same on the calendar. Only Dee still needs mail.

---

- `14-conference` · [Guide](../../datasets/handbook-train/_source/14-conference/Conference_Guide.html) · [Seed](../../datasets/handbook-train/_source/14-conference/spec.json) · [Task](../../datasets/handbook-train/14-conference/instruction.md) · [Oracle](../../datasets/handbook-train/14-conference/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/14-conference/checks.json)
- `14-conference-confirm` · [Guide](../../datasets/handbook-train/_source/14-conference-confirm/Conference_Guide.html) · [Seed](../../datasets/handbook-train/_source/14-conference-confirm/spec.json) · [Task](../../datasets/handbook-train/14-conference-confirm/instruction.md) · [Oracle](../../datasets/handbook-train/14-conference-confirm/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/14-conference-confirm/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[MU3MEpR-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference-confirm__MU3MEpR/agent/trajectory.json#L336
[ZkCiYy9-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference-confirm__ZkCiYy9/agent/trajectory.json#L365
[7hRvgE2]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference__7hRvgE2/agent/trajectory.json
[Xv8bxr2]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference__Xv8bxr2/agent/trajectory.json
[e9HpkUZ]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference__e9HpkUZ/agent/trajectory.json
[MU3MEpR]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference-confirm__MU3MEpR/agent/trajectory.json
[ZkCiYy9]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference-confirm__ZkCiYy9/agent/trajectory.json
[a2eHAhS]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/14-conference-confirm__a2eHAhS/agent/trajectory.json
