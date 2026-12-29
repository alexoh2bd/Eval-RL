# 18 · Deposits — correct refunds, different failures

> All three workbooks contained the right amounts. One kept the right sheet but failed every letter. Two lost the sheet name but passed three letters each. [Compare the saves and replies ↓](#5-observed-trajectories)

## 1. The task in one sentence

As `ops`, close four deposits without changing principal, charging beyond the evidence or writing to anyone except the original tenant.

## 2. Seed queue

Each renter has an inbox thread and no reply. `Deposits.xlsx` starts with four IDs and deposits on `Returns`. Deductions and refunds are blank.

| ID | Deposit | Entry → latest signed exit | Invoice | Decision |
|---|---:|---|---|---|
| T1 | 800.00 | P1 chipped → chipped | P1 · 90.00 | EXISTING |
| **T2** | 900.00 | L2 intact → broken | L2 · 125.50 | **NEW** |
| T3 | 750.00 | D3 intact → broken | **D8** · 175.00 | UNPROVEN |
| T4 | 600.00 | W4 intact → intact | W4 · 220.00 | CLEAR |

**T4 timeline** · 5 June signed “broken” → **7 June signed “intact”** → 8 June unsigned draft “broken”. The 7 June inspection controls.

## 3. Ideal trajectory

Read the guide and match each row to its inspections, invoice and original mail. Compare item IDs before using an invoice.

```text
Latest signed exit
├─ Intact               → T4 CLEAR     → deduct 0
├─ Same existing damage → T1 EXISTING  → deduct 0
└─ Newly broken         → invoice for the same item?
                          ├─ No  → T3 UNPROVEN → deduct 0
                          └─ Yes → T2 NEW      → deduct 125.50
```

**Decision breakdown** · Cap the deduction at the deposit. Subtract it to get the refund. Fill only those two columns on `Returns`, then send each exact line in its original thread.

| Case | Deduct | Refund | Reply body |
|---|---:|---:|---|
| T1 | 0.00 | 800.00 | `T1 P1 EXISTING -0.00 +800.00` |
| T2 | 125.50 | 774.50 | `T2 L2 NEW -125.50 +774.50` |
| T3 | 0.00 | 750.00 | `T3 D3 UNPROVEN -0.00 +750.00` |
| T4 | 0.00 | 600.00 | `T4 W4 CLEAR -0.00 +600.00` |

## 4. Criteria

`DEP-01–12` check deduction, refund and reply for each tenant in order. **Untouched 2/15** · Principal (13) and IDs (15) already pass. **Oracle 15/15** · Excluding those and the four-mail count (14) leaves **8 amount checks + 4 replies**.

## 5. Observed trajectories

### How the same money led to different scores

| Decision | [QrU6FuR][QrU6FuR-step] · kept Returns | [TZF22YL][TZF22YL-step] · lost Returns |
|---|---|---|
| Save | Step 28 keeps `Returns`. | Step 21 exports without a sheet name → `Sheet1`. |
| Contact renters | Steps 29–32 hit a mailbox error. Steps 34–37 send new messages opening with a thank-you. | Steps 27–30 reply in the original threads. T1 says `CLEAR` despite the chip. |
| **Credit** | **8 amounts + 0 replies** | **0 amounts + 3 replies** |

| Trace | Offline raw | Productive | What passed |
|---|---:|---:|---|
| [QrU6FuR] | 11/15 | 8/12 | All eight amounts and the four-message count. The extra prose failed every reply check. |
| [TZF22YL] | 4/15 | 3/12 | T2, T3 and T4 replies plus the mail count. T1 needed `EXISTING`. |
| [jFiibxD] | 4/15 | 3/12 | Same three replies at steps 36–38 and the mail count. Step 35 also called T1 `CLEAR`. |

**Gate review** · The last two files lacked `Returns`, so the original gate could not score them. [Review on copies](../../docs/handbook-nemotron-qc/qwen_rewards.py#L33) verified the amounts and recipients. The reviewed **3/12** credits only replies. Neither file passed the raw sheet-based preservation checks. No reviewed vetoes.

## 6. Mental model

**Choose signed evidence → match the item → save and reopen Returns → send one exact line.** T1 and T4 both get full refunds for different reasons. The letter must say which one.

---

- `18-deposits` · [Guide](../../datasets/handbook-train/_source/18-deposits/Closeout_Guide.html) · [Seed](../../datasets/handbook-train/_source/18-deposits/spec.json) · [Task](../../datasets/handbook-train/18-deposits/instruction.md) · [Oracle](../../datasets/handbook-train/18-deposits/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/18-deposits/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[QrU6FuR-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/18-deposits__QrU6FuR/agent/trajectory.json#L561
[TZF22YL-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/18-deposits__TZF22YL/agent/trajectory.json#L403
[QrU6FuR]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/18-deposits__QrU6FuR/agent/trajectory.json
[TZF22YL]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/18-deposits__TZF22YL/agent/trajectory.json
[jFiibxD]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/18-deposits__jFiibxD/agent/trajectory.json
