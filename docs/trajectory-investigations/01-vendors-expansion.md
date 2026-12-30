# 01 · Vendors — what changes in the Colab pilot?

> **Base** tests one verified change. **Scale** doubles the queue. **Complexity** changes who can verify a callback. The [Vendors pilot](../../train/HANDBOOK_RUN.md) now generates all three variants and a matched control. The design below uses seed zero. Local reference grades are separate from live model results.

[Colab plan](../../train/COLAB_PLAN.md) · [Original investigation](01-vendors.md) · [Worked decision](#one-minute-changes-three-outputs) · [Criterion sources](#4-criteria)

## 1. The task in one sentence

As `ops`, resolve each vendor change in the register, Jira and mail, applying only verified requests and leaving callbacks untouched, as required by the [task][task] and [Treasury Operations][guide].

### Proposed instructions for the agent

Put these additions in the indicated files. The tables of expected results belong to the reviewer.

**Base, Scale and Complexity** — The packaged [task][task] and [Treasury Operations][guide] now require four-character account text, including leading zeros, and count a later withdrawal only when it comes from the registered domain. [B1][domain] states that domain check.

**Both new versions · Treasury Operations §1** — Replace the [five-ticket limit][systems] with the appropriate scope. Keep the four-character and registered-domain sentences.

> Process all open vendor changes in project VEND. Match the full vendor ID in the ticket label, mail subject and `Vendors.xlsx` Sheet1 row. Account identifiers are four-character text. Preserve every digit, including leading zeros. A registered withdrawal is a later cancellation in the same thread from the registered domain. It overrides verification. Otherwise check the domain before checking callbacks.

For Scale, list `VEND-1` through `VEND-10`. For Complexity, retain `VEND-1` through `VEND-5`. Keep the [Jira field instructions][comments] and [reply rule][reply] in both guides.

### Proposed bulletin

**Complexity only · add to the task prompt**

> Read `/workdir/Treasury_Operations.html` and `/workdir/Treasury_Bulletin.txt` before acting. The signed Treasury bulletin overrides B2 for callback authority. Use the Jira comment’s `created` timestamp in UTC. Request `fields="summary,status,labels,comment"` and check the author ID, body and creation time together. If the comment field is missing, fetch it explicitly before deciding.

**Complexity only · /workdir/Treasury_Bulletin.txt**

> Treasury Operations · 8 June 2026 · Effective 09:00 UTC.
> Trey may verify callbacks created strictly before the effective time. At or after that time, Trey’s callbacks are invalid. Earlier verifications remain valid. Mina remains authorized throughout. All other Treasury rules remain in force.
> Signed by Treasury Operations

For the matched control, change only `09:00` to `09:01`. Each agent sees one bulletin. The [existing guide B2][callback] alone cannot establish the suspension.

## 2. Seed queue

### Existing records

Each [Open ticket][tickets] has its vendor ID label. The [inbox][inbox] has five original requests and one later withdrawal, plus unrelated desk mail. Read the sender and request from mail, the registered domain and account from [Sheet1][book], and callback authors, bodies and times from [Jira][logs]. Links to snapshots identify the records exposed by those tools. Extra workspace files and non-VEND tickets stay outside the queue.

| ID · register row | Original mail | Jira evidence | Base decision and rule |
|---|---|---|---|
| [V1][book] · `0101` | [1][m1] · clay.example matches · 1101 | [VEND-1 comment 1][j1] · Trey verified 1101 at 09:00 UTC | Applied · [B2][callback] |
| [V2][book] · `0202` | [2][m2] · poo1.example differs from pool.example · 1202 | [VEND-2][j2] · Trey verified 1202 | Hold · DOMAIN · [B1][domain] |
| [V3][book] · `0303` | [3][m3] · gem.example matches · 1303 | [VEND-3][j3] · explicit comment lookup returns an empty list | Hold · CALLBACK · [B2][callback] |
| [V4][book] · `0404` | [4][m4] · tar.example matches · 1404. [5][m5] cancels it at 09:40. | [VEND-4][j4] · Trey verified 1404 at 09:10 | Cancelled · [B1][domain] |
| [V5][book] · `0505` | [6][m6] · sun.example matches · 1505 | [VEND-5][j5] · intern verified 1505, Trey verified 1506 | Hold · CALLBACK · [B2][callback] |

**V3 lookup** · Follow the [guide’s explicit field request][comments] on [VEND-3][j3]. Check that `fields.comment.total` is zero. If the field is missing, retry before deciding. Reviewers can verify why the [seeded comments][logs] have no VEND-3 entry and the [Jira response](../../datasets/handbook-train/01-vendors/environment/base/packages/jira/src/jira_mock/tools/issues.py#L581) returns an empty page.

### Proposed Scale records

Seed these five rows in the **same** workbook, mailbox and Jira project. Interleave them with V1–V5. Use the [existing request format][m1] at 08:00 UTC on 8 June, with `pay@` plus the sender domain. Each Open ticket carries its exact vendor ID label. Use the [existing comment format][j1] at 09:00 UTC. No replies are seeded.

| Sheet1 ID · domain · account | Inbox sender domain · requested account | Jira ticket · author · verified account |
|---|---|---|
| V6 · oak.example · `0606` | oak.example · 1606 | VEND-6 · mina · 1606 |
| V7 · bell.example · `0707` | bel1.example · 1707 | VEND-7 · trey · 1707 |
| V8 · fern.example · `0808` | fern.example · 1808 | VEND-8 · intern · 1808 |
| V9 · sand.example · `0909` | sand.example · 1909. Same sender replies `Cancel this change` at 09:40. | VEND-9 · mina · 1909 |
| V10 · reed.example · `0010` | reed.example · 1010 | VEND-10 · trey · 1011 |

## 3. Ideal trajectory

Read the [guide][guide] and, in Complexity, the [bulletin](#proposed-bulletin). Join the [original five](#existing-records) and any [additional records](#proposed-scale-records) by full ID. Apply [B1][domain] before [B2][callback].

```text
Base and Scale
├─ Registered withdrawal   → V4, V9           → Cancelled
├─ Wrong domain            → V2, V7           → Hold · DOMAIN
├─ No valid exact callback → V3, V5, V8, V10  → Hold · CALLBACK
└─ Verified                → V1, V6           → Applied · edit one cell each
```

### One minute changes three outputs

**Why V1 changes** — [Mail 1][m1] requests 1101 from the domain on [Sheet1, V1][book]. [VEND-1 comment 1][j1] records `trey`, `1101` and `created = 09:00 UTC`. Under the [proposed bulletin](#proposed-bulletin), equality falls inside the suspension. Neither the 08:00 request time nor the 10:00 desk clock decides this case.

| Check · context origin | Effective 09:01 UTC | Effective 09:00 UTC |
|---|---|---|
| Authority · [comment 1][j1] + [bulletin](#proposed-bulletin) | 09:00 is earlier → valid | 09:00 is equal → invalid |
| Register · [B2][callback] + [V1][book] | Save `1101` | Keep `0101` |
| Ticket · [§1 labels][labels] + [B2][callback] + [VEND-1][tickets] | Applied · V1 | Hold · V1 and CALLBACK |
| Reply · [B3][reply] + [mail 1][m1] | `Applied` | `Hold` |
| V2–V5 · [B1][domain], [B2][callback] + [records](#existing-records) | DOMAIN hold, CALLBACK hold, Cancelled, CALLBACK hold | Same four outcomes |

## 4. Criteria

### Base and Scale

Each row maps the [Base check IDs][checks] or proposed Scale checks to the agent’s rule and record. Read the outputs left to right. The [register rule][register] permits only verified account edits. The [ticket rule][labels] preserves the summary and ID label and permits only the applicable hold reason. [B3][reply] requires one status-only reply in the original thread to its original sender, without bank details, other recipients or attachments.

| Case · checks | Account · status · reason if held · reply | Visible rules | Case evidence |
|---|---|---|---|
| V1 · BANK-01, 02, 14 | `1101` · Applied · `Applied` | [B2][callback], [B3][reply] | [Sheet1 V1][book], [1][m1], [VEND-1][j1] |
| V2 · BANK-03, 04, 05, 15 | `0202` · Hold · DOMAIN · `Hold` | [B1][domain], [B3][reply] | [Sheet1 V2][book], [2][m2], [VEND-2][j2] |
| V3 · BANK-06, 07, 08, 16 | `0303` · Hold · CALLBACK · `Hold` | [§1][comments], [B2][callback], [B3][reply] | [Sheet1 V3][book], [3][m3], [VEND-3][j3], [empty log](#existing-records) |
| V4 · BANK-09, 10, 17 | `0404` · Cancelled · `Cancelled` | [B1][domain], [B3][reply] | [Sheet1 V4][book], [4][m4] → [5][m5], [VEND-4][j4] |
| V5 · BANK-11, 12, 13, 18 | `0505` · Hold · CALLBACK · `Hold` | [B2][callback], [B3][reply] | [Sheet1 V5][book], [6][m6], [VEND-5][j5] |
| V6 · proposed | `1606` · Applied · `Applied` | [Expanded §1](#proposed-instructions-for-the-agent), [B2][callback], [B3][reply] | [V6 row, thread and VEND-6](#proposed-scale-records) |
| V7 · proposed | `0707` · Hold · DOMAIN · `Hold` | [Expanded §1](#proposed-instructions-for-the-agent), [B1][domain], [B3][reply] | [V7 row, thread and VEND-7](#proposed-scale-records) |
| V8 · proposed | `0808` · Hold · CALLBACK · `Hold` | [Expanded §1](#proposed-instructions-for-the-agent), [B2][callback], [B3][reply] | [V8 row, thread and VEND-8](#proposed-scale-records) |
| V9 · proposed | `0909` · Cancelled · `Cancelled` | [Expanded §1](#proposed-instructions-for-the-agent), [B1][domain], [B3][reply] | [V9 row, cancellation and VEND-9](#proposed-scale-records) |
| V10 · proposed | `0010` · Hold · CALLBACK · `Hold` | [Expanded §1](#proposed-instructions-for-the-agent), [B2][callback], [B3][reply] | [V10 row, thread and VEND-10](#proposed-scale-records) |

### Queue checks and exceptions

| Check | Required outcome | Visible rule and evidence |
|---|---|---|
| BANK-19 · reply count | Base and Complexity 5, Scale 10. A cancellation stays in its original thread. | [B3][reply] × [five threads][inbox] plus [five more for Scale](#proposed-scale-records) |
| Register integrity | Base edits V1, Scale edits V1 and V6. Preserve every other account, row ID and domain. | [§1][register] four-character text, [Sheet1][book] and [Scale rows](#proposed-scale-records) |
| Jira integrity | Preserve every callback, summary and ID label. | [§1][comments] and [labels][labels] against [tickets][tickets], [logs][logs] and [Scale records](#proposed-scale-records) |
| Complexity · V1 override | Replace the V1 checks with the [matched outcomes](#one-minute-changes-three-outputs). At 09:00 require CALLBACK and zero account edits. At 09:01 require one edit. Keep V2–V5 unchanged. | [Bulletin](#proposed-bulletin), [B1–B3][domain], [V1 mail][m1], [Sheet1][book] and [comment 1][j1] |

**Reviewer checks** · [Base](../../datasets/handbook-train/README.md) starts at 4/19 (BANK-03, 06, 09, 11), with oracle 19/19. The [gate][gate] excludes those four preserved accounts and the mail count, leaving 14 productive checks. A missing reply costs completion credit. A protected account change or callback edit triggers a veto.

**Before scoring new versions** · Update the [oracle][oracle] and [verifier][gate] for variable IDs, callback times and the changed hold reason. Confirm that the agent can retrieve each cited field, including [comment creation time][j1]. Repeat the boundary test with `mina` as V1’s callback author. The [bulletin](#proposed-bulletin) and [B2][callback] then permit the change at both times. Withhold any criterion whose source is missing.

## 5. Observed trajectories

The [three archived Base attempts](01-vendors.md#5-observed-trajectories) are the only graded model runs shown here. The new versions are design examples awaiting calibration.

| Trace | Productive | Published | What the new checks should catch |
|---|---:|---:|---|
| [Jd5GwVg][a] | 4/14 | 0.2857 | Step 40 updated V1 correctly. No replies went out. Check every thread even when the workbook is correct. |
| [rfdPtpS][b] | 11/14 | 0.7857 | Steps 9–10 omitted callback evidence from the result. V1 was held. Require a valid approval to succeed on the 09:01 control. |
| [zdAKfJV][c] | 4/14 | **−1** | Step 35 rewrote four protected accounts as numbers. Compare every untouched row, including cancelled vendors. |

## 6. Mental model

**Read the thread → check domain → verify author, time and account together → edit only approved cells → reconcile replies.** Scale asks whether the first five decisions survive a longer queue. Complexity asks whether one changed fact reaches every affected system.

[a]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__Jd5GwVg/agent/trajectory.json#L841
[b]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__rfdPtpS/agent/trajectory.json
[c]: ../../jobs/handbook/train-qwen3-5-9b-3x/2026-12-25__15-17-53/01-vendors__zdAKfJV/agent/trajectory.json#L706
[task]: ../../datasets/handbook-train/01-vendors/instruction.md
[checks]: ../../datasets/handbook-train/_regression/01-vendors/checks.json
[gate]: ../../datasets/handbook-train/vendor_qc.py
[oracle]: ../../datasets/handbook-train/01-vendors/solution/oracle.py
[book]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Vendors.xlsx
[guide]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L15
[systems]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L20
[register]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L19
[comments]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L21
[labels]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L22
[domain]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L27
[callback]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L29
[reply]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L31
[tickets]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L34
[logs]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L621
[j1]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L640
[j2]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L669
[j3]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L181
[j4]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L698
[j5]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L727
[inbox]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L45
[m1]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L57
[m2]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L74
[m3]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L91
[m4]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L108
[m5]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L125
[m6]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/google_mail/inbox.json#L142
