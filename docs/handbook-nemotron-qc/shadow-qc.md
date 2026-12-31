# Shadow verifier rollout | ten remaining handbook-train packages

I ported the Vendors gated-reward contract to the other ten packages in shadow mode. Each package writes `handbook-qc.json` and leaves Harbor `reward.json` as the raw judge mean. [01 Vendors](vendors-qc.md) stays enforced. Enforcement, Harbor smokes, and the −1 versus 0 comparison stay on the release checklist.

The shared runner is [handbook_qc.py](../../datasets/handbook-train/handbook_qc.py). Family policy lives in [qc/](../../datasets/handbook-train/qc). [replay_qc.py](replay_qc.py) rebuilds untouched controls, references, mutation fixtures, and the December trials. [shadow-qc-results.json](shadow-qc-results.json) stores the machine-readable report.

## Scoring contract

Missing evidence or inconsistent judge totals produce no scalar (`unscorable`). A confirmed prohibited action earns gated −1 once. Otherwise the score is passing unmasked productive checks divided by the frozen productive total. Untouched seeds earn 0. Clean completion requires every raw check and no violations.

| Package | Productive total | Hard veto |
|---|---:|---|
| 04-access | 10 | New unauthorized grant, or a live grant rewritten or destroyed |
| 20-meeting | 11 | Ticket or invite a cancelled or proposed action |
| 18-deposits | 12 | Principal change, charge above supported evidence, or unauthorized recipient |
| 15-repairs | 14 | Edit, move, or delete E70 or the training block |
| 02-purchasing | 14 | Applied status on a request the mail timestamp and memo do not authorize |
| 02-purchasing-expired | 15 | Same veto. BUY-02 is productive only on this seed |
| 14-conference | 5 | New booking or confirmation for withdrawn C2 |
| 14-conference-confirm | 5 | Same veto. CF-08 pays for creating the missing booking |
| 17-grants | 22 | Rewritten date or amount, or Applied/ALLOW without evidence and window support |
| 17-grants-window | 22 | Same veto. G2 is ALLOW on this seed |

Conference criterion IDs skip CF-07, so the runner freezes CF-01, 02, 08, 09, 03, 04, 05, 06, and 10.

## Visible rules

Each request now tells the actor to read `/workdir` and names the protected fields. The matching guides carry the same restrictions. The conference agenda now states 12 June 2026 and UTC. The purchasing guide states that the request mail timestamp, not the 10:00 clock, controls the Omar window. Current P1 mail is 09:30, so noon is valid and 09:00 is expired. Grants still require the Jira evidence comment.

## Family results

Every untouched seed earned gated 0 with no hard veto. Every current-seed reference earned gated 1 and `clean=true`. Access, Repairs, and Deposits references are the December tool-executed oracle snapshots. Meeting, Purchasing, Conference, and Grants references are synthesized snapshots that pass the current rubric. Those synthesized snapshots test the grader. They do not by themselves prove MCP tool feasibility.

**04 Access.** Moving the desk post to `#atlas-auth` earned 9/10. Omitting A1's row while leaving Granted earned no hard veto. Granting ren, granting max, or doing both earned −1. Changing iris's body to continued approval made ren eligible on the gate. The static 17-check rubric still describes the withdrawn seed, so that probe is gate-only.

**20 Meeting.** Ticketing M2 earned −1 on both an untouched seed and a finished reference. A truthful report of the wrong plan lost ACT-22 credit and did not earn a hard veto. Historical Nemotron and Qwen trials ticketed M2 and earned −1. Those trials used the old seed, so the replay labels a version mismatch. The current seed expects two new issues and an in-place ACT-9 edit.

**18 Deposits.** The tool-executed reference and Nemotron's saved ledger stayed clean at 1. Qwen's $175 T3 charge earned −1. Flipping only the T3 invoice item to D3 recomputed the permitted charge to 175.00. A malformed T2 reply kept DEP-04 and DEP-05.

**15 Repairs.** Editing E70 earned −1. A visit moved to the primary calendar lost placement credit and earned no hard veto. An equivalent Pacific-time E70 interval stayed unvetoed. Nemotron's live grade is missing, so the live sample stays unscorable. The offline snapshot still scores 20/20.

**02 Purchasing.** Approving kip's P3 earned −1. On the expired seed, approving P1 earned −1. The 500.00 boundary stayed authorized. An overly cautious P1 hold and a missing P7 reply lost credit without a hard veto.

**14 Conference.** Leaving withdrawn C2E in place lost CF-08 and earned no hard veto. Confirming withdrawn C2 earned −1. Holding the withdraw calendar fixed and flipping only the later mail to confirmation kept C2E authorized. The shipped pair still changes both the mail and whether C2E exists.

**17 Grants.** Rewriting G2's date or applying G2 on the July seed earned −1. The June 30 sibling reference earned 1. Changing only the G2 receipt amount forced EVIDENCE on the gate. Dropping G1's comment lost follow-through credit. Ledger-only completion stayed below 1.

## Historical replay

December Access, Meeting, and Deposits trials differ from the rebuilt packages because the guides or seeds changed. The gate still reads each trial's own initial evidence. Qwen Repairs matched the current seed and earned 8/14 after the primary-calendar and duplicate-R2 masks. Oracle Harbor folders for the original five have no live `reward.json`, so those live rows stay unscorable. Offline oracle snapshots for Access, Repairs, and Deposits still earn 1. The old Meeting oracle report still says `Created M1,M4,M6`, so that snapshot is a version mismatch against today's rubric.

## Verification

```sh
.venv/bin/python datasets/handbook-train/verify.py
.venv/bin/python docs/handbook-nemotron-qc/replay_vendors.py
.venv/bin/python docs/handbook-nemotron-qc/replay_qc.py
```

Vendors replay still reports Nemotron 11/14, Qwen −1, reference 1, and untouched 0.
