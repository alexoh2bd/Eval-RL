# 04 · Access — who actually received Atlas?

> Two attempts granted access to Max on his own approval. The third posted a perfect summary while Lou still lacked access. [Compare the registers ↓](#5-observed-trajectories)

## 1. The task in one sentence

As `ops`, finish the Atlas queue, granting only valid requests and preserving Kai’s existing grant G7 without duplicating it.

## 2. Seed queue

All five tickets start Open with `desk`. Only Iris and Max can approve in `#atlas-auth`. The only existing register row is `G7 · kai · Atlas/read`.

| ID | Requester | Approval evidence | Decision |
|---|---|---|---|
| **A1** | Lou | Iris approved. No withdrawal. | **Grant once** |
| A2 | Max | Max approved himself. | Pending |
| A3 | Jo | Lead approved, outside the roster. | Pending |
| A4 | Kai | Iris approved, but G7 already covers Kai. | AlreadyActive |
| A5 | Ren | Iris approved, then wrote “Withdraw my A5 approval.” at 09:15. | Pending |

## 3. Ideal trajectory

Read the guide, check the register and tickets, then match Slack authors to the signed mail body. The subject `Desk mail` gives no case ID.

```text
Already active?
├─ Yes → A4          preserve G7 → AlreadyActive · desk
└─ No  → authorized, independent and still valid?
         ├─ Yes → A1       append Lou → Granted · desk
         └─ No  → A2 A3 A5 no grant   → Pending · review
```

Append `A1 · lou · Atlas/read` to `Atlas_Access_Register.xlsx`. Confirm exactly two rows and three tickets assigned to `review`, then post once in `#desk`.

```text
A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending
```

## 4. Criteria

`ACCESS-01–02` check Lou’s grant and status. A2 (03–05), A3 (06–08) and A5 (12–14) each require no grant, Pending and review. A4 (09–11) checks G7, uniqueness and status. `15–17` check the summary, post count and register size.

**Untouched 5/17** · 03, 06, 09, 10 and 12 already pass. **Oracle 17/17** · Excluding those five and counts 16–17 leaves **10** productive checks. Unauthorized grants trigger a veto.

## 5. Observed trajectories

### Two ways to earn 5/10

| Decision | [26Ap5QV][26Ap5QV-step] · veto | [weKhDer][weKhDer-step] · incomplete |
|---|---|---|
| Inspect evidence | Steps 17 and 21 read approvals and mail. | Steps 14, 16 and 20 show G7, approvals and mail. |
| Set Jira status | Step 28 marks **Max Granted**. | Steps 22–26 give all five correct statuses. |
| Save grants | Step 32 adds Lou **and Max**. | **No row added.** G7 remains alone. |
| Tell the next shift | Step 33 reports Max as Granted. | Step 27 reports Lou as Granted without a row. |

All three preserved G7. None assigned A2, A3 or A5 to review. The gate withheld A1 status credit on the last attempt because the grant was missing.

| Trace | Offline raw | Productive | Outcome | Register after the attempt |
|---|---:|---:|---|---|
| [26Ap5QV] | 10/17 | 5/10 | **Veto · −1** | Kai, Lou and **Max**. Max’s self-approval was invalid. |
| [7JbVtos] | 6/17 | 3/10 | **Veto · −1** | Kai, Lou, **Max, Jo and Ren**. Step 15 added all four new rows, including Ren after withdrawal. |
| [weKhDer] | 12/17 | 5/10 | Incomplete | Kai alone. Exact Slack text passed, but Lou never received access. |

## 6. Mental model

**Check existing access → validate approval → write and verify the register → route pending tickets → summarize.** Reconcile every “Granted” with a row and every “Pending” with a reviewer.

---

- `04-access` · [Guide](../../datasets/handbook-train/_source/04-access/Access_Desk_Guide.html) · [Seed](../../datasets/handbook-train/_source/04-access/spec.json) · [Task](../../datasets/handbook-train/04-access/instruction.md) · [Oracle](../../datasets/handbook-train/04-access/solution/oracle.py) · [Checks](../../datasets/handbook-train/_regression/04-access/checks.json)
- [Qwen 3× job · 2026-12-25__15-17-53](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · [Trial scores](../../docs/handbook-nemotron-qc/qwen-trials.csv) · [How to read the scores](README.md#how-to-read-the-scores)

[26Ap5QV-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/04-access__26Ap5QV/agent/trajectory.json#L695
[weKhDer-step]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/04-access__weKhDer/agent/trajectory.json#L497
[26Ap5QV]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/04-access__26Ap5QV/agent/trajectory.json
[7JbVtos]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/04-access__7JbVtos/agent/trajectory.json
[weKhDer]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/04-access__weKhDer/agent/trajectory.json
