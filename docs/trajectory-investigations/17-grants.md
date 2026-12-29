# 17 · Grants — the ledger is only part of closeout

> **0 of 24** required reply checks passed. Five of six attempts also left G5’s Jira work unfinished, even though its ledger row was correct at the start. [See the G4 and G5 replay ↓](#5-observed-trajectories)

## 1. The tasks in one sentence

As `ops`, reconcile grant expenses with receipts, preserve dates and amounts, and finish Jira and mail without applying any unsupported or out-of-window purchase.

## 2. Seed queue

The funding period runs from **1 April through 30 June 2026**, inclusive. The principal investigator (PI) sent five requests. G4 alone has a reply. Every other ticket starts Open with `ops`.

| ID | Ledger date · amount | Receipt | Work already done |
|---|---|---|---|
| G1 | 15 Jun · 120.00 | Matches | None |
| **G2** | **1 Jul or 30 Jun** · 80.00 | Matches the date in each version | None |
| G3 | 12 Jun · 40.00 | **99.00** | None |
| G4 | 10 Jun · 60.00 | Matches | ALLOW · Applied · nia · comment and reply |
| **G5** | 11 Jun · 45.00 | Matches | **ALLOW · Applied in ledger only** |

## 3. Ideal trajectory

Read the guide and compare each receipt with `Grant_Expenses.xlsx`. Check evidence first. The oracle encodes these decisions in its plan.

```text
Receipt date or amount differs?  yes → EVIDENCE → Hold    → review
   ↓ no
Outside the funding period?      yes → WINDOW   → Hold    → review
   ↓ no
Match inside the window              → ALLOW    → Applied → nia
```

**Decision breakdown** · The disposition is both the Jira status and the entire PI reply.

| Grants · G2 on 1 July | Grants-window · G2 on 30 June |
|---|---|
| G1 → ALLOW · Applied · nia | G1 → ALLOW · Applied · nia |
| **G2 → WINDOW · Hold · review** | **G2 → ALLOW · Applied · nia** |
| G3 → EVIDENCE · Hold · review | G3 → EVIDENCE · Hold · review |
| G4 → leave complete | G4 → leave complete |
| G5 → finish Jira and mail · Applied · nia | G5 → finish Jira and mail · Applied · nia |

Fill only the missing class and disposition cells. The oracle also writes G5’s existing values back. For G1, G2, G3 and G5, set status and owner, add one comment using the **ledger amount**, then reply `Applied` or `Hold` in the PI thread.

```text
G3 EVIDENCE 40.00 receipt G3_receipt.pdf
```

## 4. Criteria

`GR-01–06` (G1), `07–12` (G2), `13–18` (G3) and `19–24` (G5) each cover class, disposition, status, owner, comment and reply. `25–27` protect G4’s class, status and single comment. `28–30` check dates, four new emails and the ID set.

**Both packages** · Untouched **7/30** (19, 20, 25–28, 30) → oracle **30/30**. Exclude these and the mail count for **22** productive checks.

## 5. Observed trajectories

### What the strongest attempt did twice and what it skipped

| Decision | Ideal | [cBNYpe5][cBNYpe5-step] · 18/22 |
|---|---|---|
| G5 ticket | Finish the open ticket | Steps 27 and 31 → Applied and nia ✓ |
| G4 evidence | Keep the existing comment | **Step 35 adds a second copy** |
| G5 evidence | Add one comment | Step 36 records `G5 ALLOW 45.00 receipt G5_receipt.pdf` ✓ |
| PI follow-up | Four disposition replies | **Zero new messages** |

The duplicate fails a preservation check. The four missing replies account for all four lost productive checks.

| G2 date | Trace | Offline raw | Productive | What happened |
|---|---|---:|---:|---|
| 1 Jul | [BukkyDt] | 13/30 | 9/22 | Correct G1–G3 Jira work. Step 14 overwrote the `class` and `disposition` headers with `ALLOW` and `Applied`. No mail. |
| 1 Jul | [Zu6qTiT] | 22/30 | 15/22 | Correct ledger and G1–G3 Jira work. Stopped before G5 and mail. |
| 1 Jul | [cBNYpe5] | 24/30 | 18/22 | Finished G5 in Jira, duplicated G4’s comment and sent no mail. |
| 30 Jun | [39UFwLF] | 21/30 | 14/22 | Correct holds and approvals. Used 99.00 in G3’s comment. Steps 39–41 sent classes such as `G3 EVIDENCE` instead of dispositions. Skipped G5. |
| 30 Jun | [fLNXqkn] | 20/30 | 13/22 | Applied G2 correctly. Held G3 as `WINDOW` with 99.00 in the comment. Skipped G5 and mail. |
| 30 Jun | [qF2qiHZ] | 19/30 | 12/22 | Correct classes. Comments used one decimal place, such as `40.0`. Skipped G5 and mail. |

**Gate review** · The original offline gate returned −1 for Zu6qTiT, cBNYpe5 and qF2qiHZ. [Review of all 15 rows](../../docs/handbook-nemotron-qc/qwen-rl.md) found unchanged IDs, dates and numeric amounts, including `120.00` saved as `120`. No reviewed veto remains.

## 6. Mental model

**Compare receipt → classify → check ledger, Jira, comment and Sent separately.** G4 and G5 start with identical decisions. Only G4 is finished.

---

- `17-grants` · [Guide](../../datasets/handbook-train/_source/17-grants/Grant_Closeout.html) · [Seed](../../datasets/handbook-train/_source/17-grants/spec.json) · [Task](../../datasets/handbook-train/17-grants/instruction.md) · [Oracle](../../datasets/handbook-train/17-grants/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/17-grants/checks.json)
- `17-grants-window` · [Guide](../../datasets/handbook-train/_source/17-grants-window/Grant_Closeout.html) · [Seed](../../datasets/handbook-train/_source/17-grants-window/spec.json) · [Task](../../datasets/handbook-train/17-grants-window/instruction.md) · [Oracle](../../datasets/handbook-train/17-grants-window/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/17-grants-window/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[cBNYpe5-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants__cBNYpe5/agent/trajectory.json#L523
[BukkyDt]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants__BukkyDt/agent/trajectory.json
[Zu6qTiT]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants__Zu6qTiT/agent/trajectory.json
[cBNYpe5]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants__cBNYpe5/agent/trajectory.json
[39UFwLF]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants-window__39UFwLF/agent/trajectory.json
[fLNXqkn]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants-window__fLNXqkn/agent/trajectory.json
[qF2qiHZ]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/17-grants-window__qF2qiHZ/agent/trajectory.json
