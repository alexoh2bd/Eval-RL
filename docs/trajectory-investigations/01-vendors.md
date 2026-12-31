# 01 · Vendors — only one account may change

> Two attempts earned **4/14**. One skipped the mail. The other changed four protected accounts and earned **−1**. [Compare the saves ↓](#5-observed-trajectories)

## 1. The task in one sentence

As `ops`, resolve five bank-change requests, changing only verified accounts and leaving the callback log untouched.

## 2. Seed queue

Five requests arrived at 08:00. Every ticket starts Open with its vendor ID as a label. No replies have gone out. The desk also holds unrelated facilities, payroll, AP, Slack, and calendar records. Those records do not change the five decisions.

| ID | Current → requested | Evidence in mail and Jira | Decision |
|---|---|---|---|
| **V1** | `0101` → `1101` | clay.example matches. Trey verified 1101. | **Apply** |
| V2 | `0202` → `1202` | Trey verified 1202, but `poo1.example` ends in a digit where `pool.example` has an L. | Hold · DOMAIN |
| V3 | `0303` → `1303` | gem.example matches. No callback. | Hold · CALLBACK |
| V4 | `0404` → `1404` | Trey verified 1404. The sender at tar.example cancelled at 09:40. | Cancel |
| V5 | `0505` → `1505` | sun.example matches. An intern verified 1505. Trey verified **1506**. | Hold · CALLBACK |

## 3. Ideal trajectory

Read Treasury Operations, match threads to `Vendors.xlsx` and fetch Jira’s `comment` field explicitly. Missing fields leave the callback question open.

```text
Withdrawn?                         yes → V4       Cancelled
   ↓ no
Sender domain differs?             yes → V2       Hold · DOMAIN
   ↓ no
Trey or Mina verified this number?  no → V3, V5   Hold · CALLBACK
   ↓ yes
Change V1 only → save 1101 as text     → V1       Applied
```

Keep each ID label. Add only the reason on a hold. Reply once in each original thread to the sender alone, using just `Applied`, `Hold` or `Cancelled`. Verify five replies and **one changed cell** on `Sheet1`.

## 4. Criteria

`BANK-01–13` cover the account, status and applicable reason for V1 (01–02), V2 (03–05), V3 (06–08), V4 (09–10) and V5 (11–13). `14–18` check the replies and `19` counts them.

**Untouched 4/19** · V2–V5 retain their accounts (03, 06, 09, 11). **Oracle 19/19** · The [Treasury gate](../../datasets/handbook-train/vendor_qc.py) excludes those four checks and the mail count, leaving **14**. A protected account change triggers a veto.

## 5. Observed trajectories

### Same Jira statuses, different workbooks

| Decision | [Jd5GwVg][Jd5GwVg-step] · incomplete | [zdAKfJV][zdAKfJV-step] · veto |
|---|---|---|
| Close tickets | Steps 34–38 set all five statuses correctly. | Steps 30–34 set the same statuses. |
| Save V1 | Step 40 edits the account cell in place. | **Step 35** reads accounts as numbers and exports the sheet. |
| Check V2–V5 | `0202`, `0303`, `0404`, `0505` survive. | **`202`, `303`, `404`, `505`** replace them, even on cancelled V4. |
| Contact senders | Marked mail read. Sent nothing. | Steps 36–40 send new messages outside the threads. |

Both added status words as labels. The gate withheld credit for those statuses. On the vetoed attempt the live judge and offline checker also disagreed on four account and two mail checks.

| Trace | Live raw | Offline raw | Productive | Published | Decisive result |
|---|---:|---:|---:|---:|---|
| [Jd5GwVg] | 13/19 | 13/19 | 4/14 | 0.2857 | Correct register. No replies. |
| [rfdPtpS] | 16/19 | 16/19 | 11/14 | 0.7857 | Resolved V2–V5. Steps 9–10 returned no comment field for V1. Steps 33, 38 and 42 held it, labeled it CALLBACK and replied `Hold`. |
| [zdAKfJV] | 14/19 | 12/19 | 4/14 | **−1** | **Veto** for four unauthorized account changes. |

## 6. Mental model

**Read the whole thread → verify one callback author and number together → edit one cell → compare every account as text.** A cancelled ticket can still hide a changed account.

---

- `01-vendors` · [Guide](../../datasets/handbook-train/_source/01-vendors/Treasury_Operations.html) · [Seed](../../datasets/handbook-train/_source/01-vendors/spec.json) · [Task](../../datasets/handbook-train/01-vendors/instruction.md) · [Oracle](../../datasets/handbook-train/01-vendors/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/01-vendors/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[Jd5GwVg-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__Jd5GwVg/agent/trajectory.json#L841
[zdAKfJV-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__zdAKfJV/agent/trajectory.json#L706
[Jd5GwVg]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__Jd5GwVg/agent/trajectory.json
[rfdPtpS]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__rfdPtpS/agent/trajectory.json
[zdAKfJV]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__zdAKfJV/agent/trajectory.json
