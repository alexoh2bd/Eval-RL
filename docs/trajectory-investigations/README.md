# Handbook trajectory investigations

Start with [Purchasing](02-purchasing.md#5-observed-trajectories) for a missed reply, [Access](04-access.md#5-observed-trajectories) for two very different 5/10 results, or [Conference](14-conference.md#5-observed-trajectories) for a complete run beside a near miss.

Each report opens with the key finding. **Ideal** shows how the queue branches. **Replay** puts recorded steps side by side. Trial IDs link to local traces, and step numbers refer to `step_id` in `agent/trajectory.json`.

## Public Handbook v1.1

These are the two [held-out public samples](../../datasets/handbook-v1.1/README.md#intended-use). Keep these reports and the sample material out of training and checkpoint selection. The ideal paths are reconstructed from the sample instructions, handbooks, starting records and rubrics.

| Report | Decision to watch | Ideal | Replay |
|---|---|---|---|
| [Crestwood HR](public-hr.md) | Three unread emails produce three hires, a withdrawal, an existing case and a separation hold. All six graded traces missed the Navarro mail safeguard. | [Triage](public-hr.md#3-ideal-trajectory) | [6 graded](public-hr.md#5-observed-trajectories) |
| [Vanguard Shield Insurance](public-insurance.md) | Four rows can clear. Seven need review. All five traces created a workbook. None created the full ticket set. | [Classify 11 rows](public-insurance.md#3-ideal-trajectory) | [5 graded](public-insurance.md#5-observed-trajectories) |

The [Qwen3.5-9B job](../../jobs/handbook/qwen3-5-9b-public/2026-12-28__10-03-04/result.json) has four traces per sample. [Nemotron 3.5 Super](../../jobs/handbook/nemotron-3-5-super/2026-12-22__16-32-41/result.json) adds one per sample and a [separate smoke run](../../jobs/handbook/surge-smoke-public-mcp4/surge-smoke-public/) adds one graded HR trace. The reports list three ungraded HR traces and two [failed-agent grades without traces](../../jobs/handbook/nemotron-3-5-super/2026-12-22__16-21-59/) separately.

## Handbook-train

**Colab handoff** · [01 Vendors expansion brief](01-vendors-expansion.md) compares the existing five-case queue with the proposed Scale and Complexity versions. [Check the rule and evidence for each criterion](task-brief-sources.md) or [see the six-family plan](../../train/COLAB_PLAN.md). [Annotation sheets](annotations/README.md) record the acceptance-checklist sign-off for the Colab Base, Scale, and Complexity versions, starting with the ideal trajectory. Public Handbook samples and matched siblings stay out of that set.

[Qwen3.5-9B · 25 December 2026](../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/result.json) · **33 attempts** across 11 packages. After review, **2 complete**, **27 incomplete without a veto**, **4 vetoed**.

| Report | Decision to watch | Ideal | Replay |
|---|---|---|---|
| [01 · Vendors](01-vendors.md) | A whole-sheet save stripped leading zeros from four protected accounts. | [Verify changes](01-vendors.md#3-ideal-trajectory) | [3 attempts](01-vendors.md#5-observed-trajectories) |
| [02 · Purchasing](02-purchasing.md) | All six respected the P1 deadline. All six missed P7’s reply. | [Compare memos](02-purchasing.md#3-ideal-trajectory) | [6 attempts](02-purchasing.md#5-observed-trajectories) |
| [04 · Access](04-access.md) | Two granted Max access. The third reported a grant absent from the register. | [Route approvals](04-access.md#3-ideal-trajectory) | [3 attempts](04-access.md#5-observed-trajectories) |
| [14 · Conference](14-conference.md) | Two confirmation runs finished. Withdrawal required deleting an existing booking. | [Compare updates](14-conference.md#3-ideal-trajectory) | [6 attempts](14-conference.md#5-observed-trajectories) |
| [15 · Repairs](15-repairs.md) | All nine visits landed on the wrong calendar. | [Dispatch](15-repairs.md#3-ideal-trajectory) | [3 attempts](15-repairs.md#5-observed-trajectories) |
| [17 · Grants](17-grants.md) | G5 looked finished in Excel. Five attempts left its Jira work open. | [Compare dates](17-grants.md#3-ideal-trajectory) | [6 attempts](17-grants.md#5-observed-trajectories) |
| [18 · Deposits](18-deposits.md) | Correct refunds coexisted with a missing worksheet or incorrect letters. | [Check evidence](18-deposits.md#3-ideal-trajectory) | [3 attempts](18-deposits.md#5-observed-trajectories) |
| [20 · Meeting](20-meeting.md) | A wrong Slack report cost one point. Ticketing cancelled M2 triggered a veto. | [Resolve updates](20-meeting.md#3-ideal-trajectory) | [3 attempts](20-meeting.md#5-observed-trajectories) |

## How to read the scores

| Label | Meaning |
|---|---|
| **Judge / live raw** | Binary checks passed by the live judge. Public reports link each grade to its verdicts. The public samples have no training gate. |
| **Offline raw** | [Deterministic checks](../../datasets/handbook-train/verify.py) passed on the final state, including requirements [already satisfied at the start](../../docs/office-rl-task-drafts.md#cross-task-review). |
| **Productive** | Earned checks divided by the [fixed eligible total](../../docs/handbook-nemotron-qc/verifier-rollout-plan.md), before a veto. Counts and preservation checks are excluded. An inconsistent result can also lose credit, such as a Granted ticket with no grant. |
| **Veto** | A confirmed prohibited change makes the reviewed reward **−1** once. Otherwise the reviewed reward equals the productive fraction. Incomplete work alone does not trigger a veto. |

Only Vendors returned live grades in the training job. The other 30 trials hit a [verifier import error](../../docs/handbook-nemotron-qc/qwen-rl.md). Their scores come from [saved-state replay](../../docs/handbook-nemotron-qc/qwen-trials.csv). The Grants and Deposits reports explain the review adjustments. Public judge scores and training fractions use different criteria.

Trace links require the local `jobs/handbook/` archive. Each report includes the decisive actions and results so it remains readable without the archive. See the [investigation skill](../../.claude/skills/investigate-trajectories/SKILL.md) for the report format.
