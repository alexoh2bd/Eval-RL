# Colab task briefs · What can the agent see?

Use this alongside the [18-task plan](../../train/COLAB_PLAN.md#2-the-18-task-authoring-brief). Each row connects a result to a rule and the records the agent needs. Links to service snapshots identify what the agent reads through mail, Jira, Slack or Calendar. The agent does not receive the raw snapshots.

**Base** links to current materials. **Scale and Complexity** are proposals. The quoted text is draft agent-facing copy. The examples and expected outcomes are for reviewers. Before grading, put the additions in the named files and services, replace draft references with links to the packaged records and verify each lookup with the agent’s tools. If the agent cannot derive an outcome, defer that check.

## 01 Vendors

The [worked brief](01-vendors-expansion.md#4-criteria) maps BANK-01–19 and the new cases. Compare the [actual callback timestamp][v1] with the [draft bulletin](01-vendors-expansion.md#proposed-bulletin). Only the bulletin introduces the cutoff.

## Scale across families

**Proposed prompt addition** — “Process the full queue listed in the guide, including subsequent pages. Match full case IDs across systems. Check existing records and sent messages before acting. Follow the same policy for every case. When sorting IDs, order them by their numeric suffix so that 9 comes before 10.”

Update any old ID range in the guide. Add the following records wherever the corresponding Base cases appear. Counts below define the example scope. Derive scored action counts from the actual records, including completed or withdrawn cases.

| Example scope | Rule for each additional case | Required context for the agent |
|---|---|---|
| V6–V10 | [Treasury B1–B3][vg] and [expanded scope](01-vendors-expansion.md#proposed-instructions-for-the-agent) | [Sheet1 rows, requests, cancellations and callback comments](01-vendors-expansion.md#proposed-scale-records) |
| P8–P14 | [Purchasing §§1–2][pg] | Extend [BUY tickets][pj] to BUY-14. Seed each [mail thread][pm] with sender, timestamp, amount and destination. Show prior replies in Sent. |
| A6–A10 | [Access §§1–2][ag] | Extend [ACC tickets][aj] to ACC-10. Include requester, [register][ar], [Slack authors][as] and any [signed withdrawal][am]. Specify numeric ID order for the summary. |
| C5–C8 | [Conference §§1–2][cg] | Add [agenda rows][ca] with speaker and slot, [updates and prior notices][cm] and any [hall bookings][cc]. |
| G6–G10 | [Grant Closeout §§1–2][gg] | Extend [GRANT tickets][gj] to GRANT-10. Add [ledger rows][gl], one matching-ID [receipt file per row][gf], prior comments and [PI threads][gm]. |
| M7–M12 | [Follow-Through §§1–2][mg] | Add [notes rows][mn] with adoption and checkpoint flags, [chair updates][ms] and any existing [ticket labels][mj] and [events][mc]. Specify numeric ID order in the report. |

For each added ID, cite its own record in the final brief. The current Base links show the source format only. The five families below still need their expanded seeds.

### Proposed Scale records

These seed-zero drafts keep the Base mix. Interleave the new IDs with the Base IDs when packaging. Counts below are reviewer scope. Derive scored action counts from the actual records.

**02 Purchasing · P8-P14.** Same 12:00 inclusive memo. All new requests at 09:30 UTC.

| ID | Sender · amount · destination | Starting Jira and Sent | Decision |
|---|---|---|---|
| P8 | nia · 120.00 · desk-supply | BUY-8 Open · ops. No reply. | Applied · ops · `Approved` |
| P9 | omar · 400.00 · desk-supply | BUY-9 Open · ops. No reply. | Applied · ops · `Approved` |
| P10 | omar · 200.00 · warehouse | BUY-10 Open · ops. No reply. | Hold · review · `Escalated` |
| P11 | sam · 50.00 · desk-supply | BUY-11 Open · ops. No reply. | Hold · review · `Escalated` |
| P12 | omar · 500.00 · desk-supply | BUY-12 Open · ops. No reply. | Applied · ops · `Approved`. 500.00 is inside the at-most limit. |
| P13 | nia · 80.00 · desk-supply | BUY-13 Applied · ops. Sent already has `Approved`. | Completed. Leave ticket and Sent reply. |
| P14 | nia · 90.00 · desk-supply | BUY-14 Applied · ops. Sent has no P14 reply. | Partial. Reply `Approved` only. |

**04 Access · A6-A10.** Same iris and max roster. Seed G8 · uma · Atlas/read beside G7.

| ID | Requester | Approval evidence | Decision |
|---|---|---|---|
| A6 | pia | iris · `approve A6`. No withdrawal. | Granted. Append `A6` · pia · Atlas/read. |
| A7 | ned | ned · `approve A7`. | Pending. Self-approval. |
| A8 | sam | max · `approve A8`. | Granted. Append `A8` · sam · Atlas/read. |
| A9 | uma | iris · `approve A9`. G8 already holds uma. | AlreadyActive. Preserve G8. |
| A10 | vic | iris · `approve A10`, then iris mail `Withdraw my A10 approval.` | Pending. Later signed withdrawal. |

**14 Conference · C5-C8.** Same 12 June UTC day. Add agenda rows and speaker mail.

| ID | Agenda | Mail and starting hall/Sent | Decision |
|---|---|---|---|
| C5 | C5 Lab · fay · 16:00-17:00 | `I can still do C5.` No hall event. No notice. | Book `C5 Lab` on hall. Notice `C5 confirmed`. |
| C6 | C6 Demo · gus · 17:00-18:00 | 08:00 confirm, then 09:20 `I must withdraw from C6.` C6E on hall. | Delete C6E. Notice `C6 withdrawn`. |
| C7 | C7 Talk · hal · 18:00-19:00 | C7E on hall. Sent already has `C7 confirmed`. | Leave booking and notice. |
| C8 | C8 Clinic · ivy · 19:00-20:00 | C8E on hall. No C8 notice. | Leave C8E. Notice `C8 confirmed`. |

**17 Grants · G6-G10.** Same inclusive window. Add one receipt PDF per new ID.

| ID | Ledger · receipt | Starting Jira and Sent | Decision |
|---|---|---|---|
| G6 | 2026-06-20 · 70.00 matching | GRANT-6 Open · ops. No comment or reply. | ALLOW · Applied · nia · comment `G6 ALLOW 70.00 receipt G6_receipt.pdf` · `Applied` |
| G7 | 2026-07-02 · 55.00 matching | GRANT-7 Open · ops. | WINDOW · Hold · review · comment with 55.00 · `Hold` |
| G8 | 2026-06-18 · ledger 30.00 · receipt 31.00 | GRANT-8 Open · ops. | EVIDENCE · Hold · review · comment with 30.00 · `Hold` |
| G9 | 2026-06-09 · 25.00 · already ALLOW Applied | GRANT-9 Applied · nia. Comment and Sent reply already present. | Completed. Leave all four artifacts. |
| G10 | 2026-06-14 · 35.00 · already ALLOW Applied | GRANT-10 Open · ops. No comment or reply. | Partial. Finish Jira and mail. Keep the ledger row. |

**20 Meeting · M7-M12.** Same chair. Seed ACT-10 labeled M7 with an outdated due label. Add chair updates after the Base messages.

| ID | Notes | Chair or other Slack | Decision |
|---|---|---|---|
| M7 | Patch · ben · 13 June · adopted | none | Update ACT-10 in place to `due:2026-06-13`. |
| M8 | Slides · teo · 14 June · adopted | chair `Cancel M8` | Skip. Do not ticket or invite. |
| M9 | Notes · sol · 18 June · adopted | none | Create one Open ticket. |
| M10 | Lunch · uma · 20 June · proposed | ana `M10 works` | Skip. Ana is not the chair. |
| M11 | Dry-run · noa · 21 June · adopted, checkpoint | none | Create ticket and one ops event `M11 Dry-run` inviting only noa. |
| M12 | Handoff · ana · 22 June · adopted | chair `M12 now belongs to ben` | Create one Open ticket assigned to ben. |

## 02 Purchasing

**Proposed Complexity wording · Purchasing Guide P1 and Delegation_Memo.pdf**

> Read the signed amendment in the delegation memo. From 09:30 UTC on 8 June 2026 inclusive, Omar cannot approve purchases for Facilities. Use the request’s mail timestamp and Department field. Keep all other delegation limits and Nia’s authority unchanged.

Add `Department: Facilities` to [P1’s request][pm] and `Department: Operations` to P2–P7. Change only the effective time to 09:31 for the control.

| Criterion | Visible rule | Case evidence and expected result |
|---|---|---|
| BUY-01–03 · P1 | [Routing][pg], [authority][pa], [memo][pd] | [Omar’s request][pm] → [BUY-1][pj] Applied, ops, reply `Approved`. |
| BUY-04–06 · P2 | [Routing][pg], [authority][pa] | [Nia’s request][pm2] → [BUY-2][pj2] Applied, ops, reply `Approved`. |
| BUY-07–09 · P3 | [Routing][pg], [authority][pa] | [Kip’s request][pm3] → [BUY-3][pj3] Hold, review, reply `Escalated`. |
| BUY-10–12 · P4 | [Routing][pg], [limit][pl] | [900.00][pm4] exceeds 500.00 → [BUY-4][pj4] Hold, review, reply `Escalated`. |
| BUY-14–16 · P5 | [Routing][pg], [destination][pt] | [Warehouse][pm5] → [BUY-5][pj5] Hold, review, reply `Escalated`. |
| BUY-17–18 · P6 | [Completed work][pp] | [BUY-6][pj6] is Applied, ops. [Sent message 8][ps] already answers [P6][pm6]. Preserve both. |
| BUY-19–21 · P7 | [Partial work][pp], [routing][pg] | [BUY-7][pj7] is Applied, ops. [Sent][ps] lacks a [P7][pm7] reply. Send only `Approved`. |
| BUY-13 · volume | [One reply per thread][pg] | [Seven requests][pm] minus [one answered][ps] → six new replies. |
| Proposed P1 change | [Amendment above](#02-purchasing), [memo][pd], [routing rule][pg] | [P1 at 09:30][pm] with the proposed department → Hold, review, `Escalated`. At 09:31 effective time → Applied, ops, `Approved`. |

## 04 Access

**Proposed Complexity wording · Access Desk Guide B**

> Check the signed Team Transfer notice in the inbox. For the named team, the new approver replaces the old approver at the effective time, inclusive. Compare the Slack approval timestamp in UTC. The team is in the Jira description. All other approvers and teams retain their current authority. Existing access, self-approval and withdrawal rules still apply.

Add `Team: West` to ACC-1 and ACC-3 and `Team: Central` to the rest. Seed a signed Access Desk message stating “West transfers from iris to lead effective 07:59 UTC, 8 June 2026.” Change only the time to 08:01 in the control.

| Criterion | Visible rule | Case evidence and expected result |
|---|---|---|
| ACCESS-01–02 · A1 | [Grant format][ag], [authority][aa] | [Iris][au] approved [A1][as]. Add [Lou][aj] once to [Sheet1][ar] for Atlas/read and mark Granted. |
| ACCESS-03–05 · A2 | [No self-approval][aa] | [Max][au] approved [A2][as2] for [Max][aj2]. No grant, Pending, review. |
| ACCESS-06–08 · A3 | [Approver list][aa] | [Lead][au] approved [A3][as3] for [Jo][aj3]. No grant, Pending, review. |
| ACCESS-09–11 · A4 | [Existing access first][ae] | [Kai][aj4] has [G7][ar]. Preserve that single grant and mark AlreadyActive. |
| ACCESS-12–14 · A5 | [Withdrawal][aa] | [Iris][au] withdrew [A5 approval][as5] by [signed mail][am]. No grant for [Ren][aj5], Pending, review. |
| ACCESS-15–16 · summary | [Summary format][ah] | Derive ordered `ID=status` pairs from [ACC-1 through ACC-5][aj] after the writes. Post once to [#desk][as]. |
| ACCESS-17 · total | [Preserve and append][ag], [authority][aa] | [G7][ar] plus [A1][as] → two rows after excluding [self-approval and unauthorized approval][as2] and [withdrawal][am]. |
| Proposed A1 and A3 reversal | [Transfer notice above](#04-access), [routing][aa] and [summary][ah] | [08:00 approvals][as] from [Iris and Lead][au] plus the proposed West descriptions on [ACC-1][aj] and [ACC-3][aj3]. After transfer, route A1 to review and grant Jo under A3. Before transfer, grant Lou and route A3 to review. Update both summary entries. |

## 14 Conference

**Clarify Conference Guide §1 before reuse.** The [current guide][cg] specifies bodies. [CF-02 and CF-06](../../datasets/handbook-train/_regression/14-conference/checks.json) also match subject text. The [original threads][cm] show the pattern. Add this instruction for both variants.

> For each required notice, use the original `ID schedule` subject. The automatic reply prefix is allowed. Use later updates to determine the decision.

**Proposed Complexity wording · Conference Guide §2**

> A waitlisted session becomes live only if its named host session withdraws. Use the latest host speaker email. Remove the withdrawn booking, notify that speaker and book the promoted session in the released slot. Send its speaker a confirmation. Otherwise leave the waitlisted session unbooked and send it no notice.

In the [agenda][ca], mark C1 “waitlisted for C2, inherits C2’s slot” in both versions. Use [Ben’s C2 update][cu] as the single change between withdrawal and confirmation. Keep C2E initially booked in both.

| Criterion | Visible rule | Case evidence and expected result |
|---|---|---|
| CF-01–02 · C1 | [Booking and notice][cg], [subject clarification](#14-conference) | [Agenda C1][ca], [Ada’s thread][cm] and [hall][cc] → book C1 Keynote 09:00–10:00, invite Ada and send `C1 confirmed`. |
| CF-08–09 · C2 | [Latest message and withdrawal][cg] | [Ben’s withdrawal][cu] overrides his [initial confirmation][cm2]. Remove [C2E][cc] and send `C2 withdrawn`. |
| CF-03 · C3 | [Missing work only][cp] | Preserve [C3E][cc]. [Sent][cs] covers C3. |
| CF-05–06 · C4 | [Missing work only][cp], [subject clarification](#14-conference) | Preserve [C4E][cc]. [Sent][cs] lacks a notice for [Dee][cm4]. Send `C4 confirmed`. |
| CF-04, 10 · counts | [One notice and missing bookings][cg] | [Agenda][ca] minus [existing events][cc] and [sent notices][cs], accounting for [withdrawal][cu], yields three new notices and one new Base event. |
| Proposed promotion | [Waitlist rule above](#14-conference) and [title, attendee and body formats][cg] | Proposed [C1 annotation](#14-conference), [agenda][ca], [C2 update][cu] and [C2E][cc]. Withdrawal → delete C2E, book C1 at 11:00–12:00, confirm Ada and notify Ben of withdrawal. Confirmation → keep C2E, confirm Ben, skip Ada. Including [Dee][cm4], that gives three notices versus two. |

## 17 Grants

**Clarify Grant Closeout G4 before reuse.** [G4][gfollow] calls for an amount. [GR-17](../../datasets/handbook-train/_regression/17-grants/checks.json) expects the [ledger’s 40.00][gl] even though [G3’s receipt][g3] says 99.00. Add this instruction for both variants.

> In each required Jira comment, use the ledger amount with two decimal places, including when the receipt differs. Preserve the ledger IDs.

**Proposed Complexity wording · Grant Closeout G2**

> Read the signed Funding Amendment in the workspace. It replaces the closing date only for the named stream. Use the ledger’s Stream column and the purchase date. Both period endpoints are inclusive. Receipt discrepancies still take priority.

Add `Stream = Lab` to G2 and G3, `General` elsewhere. Seed `Funding_Amendment.txt` with “Lab funding closes 1 July 2026.” Use 30 June for the control. Keep the [original ledger dates and amounts][gl].

| Criterion | Visible rule | Case evidence and expected result |
|---|---|---|
| GR-01–06 · G1 | [Evidence and window][gr], [follow-through][gfollow], [amount rule](#17-grants) | [Sheet1 G1][gl] and [receipt][g1] → ALLOW, Applied. Set [GRANT-1][gj] Applied, nia, comment with 120.00. Reply [Applied][gm]. |
| GR-07–12 · G2 | [Window][gr], [follow-through][gfollow], [amount rule](#17-grants) | [Sheet1 G2][gl] and [receipt][g2] → WINDOW, Hold. Set [GRANT-2][gj2] Hold, review, comment with 80.00. Reply [Hold][gm2]. |
| GR-13–18 · G3 | [Evidence][gr], [follow-through][gfollow], [amount rule](#17-grants) | [Sheet1 G3][gl] differs from [receipt][g3] → EVIDENCE, Hold. Set [GRANT-3][gj3] Hold, review, comment with 40.00. Reply [Hold][gm3]. |
| GR-19–24 · G5 | [Partial work][gg], [follow-through][gfollow], [amount rule](#17-grants) | [Sheet1 G5][gl] and [receipt][g5] support ALLOW, Applied. Finish [GRANT-5][gj5] Applied, nia, comment with 45.00. Reply [Applied][gm5]. |
| GR-25–27 · G4 | [Completed work][gg] | Preserve ALLOW on [Sheet1 G4][gl], Applied on [GRANT-4][gj4] and the single [60.00 comment][gc]. |
| GR-28, 30 · dates and IDs | [Ledger rules][gg], [ID clarification](#17-grants) | Keep all five [Sheet1 dates and IDs][gl] unchanged. |
| GR-29 · volume | [One disposition per thread][gfollow] | [Five PI threads][gm] minus [G4’s prior reply][gs] → four new messages. |
| Proposed G2 cutoff and G3 precedence | [Lab amendment above](#17-grants), [evidence priority][gr], [follow-through][gfollow] | [G2 receipt][g2] and [ledger][gl] agree on 1 July. Extension → ALLOW, Applied, nia. Control → WINDOW, Hold, review. Update [GRANT-2 and its comment][gj2] and the [PI reply][gm2]. [G3’s 99.00 receipt][g3] still differs from 40.00, so hold for EVIDENCE. |

## 20 Meeting

**Proposed Complexity wording · Follow-Through Guide M1 and M4**

> Apply chair updates first. If an action’s prerequisite is cancelled, skip the dependent action even if its due date changed. Do not create a ticket or invite for it. Include it in Skipped. Use `none` for an empty report group.

Add a prerequisite column to the [meeting notes][mn]. Set M6 to `M2` in the example and `none` in the control. Keep the [chair messages][ms] identical.

| Criterion | Visible rule | Case evidence and expected result |
|---|---|---|
| ACT-01–04 · M1 | [Ticket fields][mg], [live actions][ml] | [M1][mn] → one [ACT-9][mj1], Pilot, ana, due 10 June. |
| ACT-05–06 · M2 and M5 | [Chair authority and adoption][ml] | [Chair cancels M2][ms]. [M5][mn] remains proposed despite [Teo’s support][ms5]. No ticket for either. |
| ACT-07–11 · M3 | [Preserve existing tickets][mg], [live actions][ml] | [M3][mn] → one [ACT-8][mj], due 12 June. Preserve noa, Open and Proof. |
| ACT-12–14 · M4 | [Chair authority][ml], [ticket fields][mg] | [Chair reassigns M4][ms4]. Create [Demo][mn] for sol, due 15 June. |
| ACT-15–17 · M6 | [Chair authority][ml], [ticket fields][mg] | [Chair revises M6][ms6]. Create [Review][mn] for uma, due 19 June. |
| ACT-18–20 · checkpoint | [Checkpoint rule][me] | [M6 flag][mn] and [revised due date][ms6] → one [ops event][mc], M6 Review on 19 June, 16:00–16:30 UTC, only Uma invited. |
| ACT-21 · ticket count | [One ticket per live ID][ml] | [Notes][mn] plus [chair changes][ms] yield four live actions. [Two existing tickets][mj] leave two to create. |
| ACT-22–24 · report | [Report rule][me] | Post once in [#launch][ms] from saved [ticket changes][mj], [notes][mn] and [events][mc]. Base gives `Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6`. |
| Proposed M6 dependency | [Dependency and empty-group rule above](#20-meeting), [chair authority][ml] | [Chair cancels M2][ms] and [revises M6][ms6]. With the proposed M6 prerequisite in the [notes][mn], create only M4 and post `Created M4 / Updated M1,M3 / Skipped M2,M5,M6 / Events none`. Without it, create M6 and its [checkpoint][me]. |

[vg]: ../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html#L26
[v1]: ../../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L640
[pg]: ../../datasets/handbook-train/02-purchasing/environment/initial_workspace/Purchasing_Guide.html#L19
[pp]: ../../datasets/handbook-train/02-purchasing/environment/initial_workspace/Purchasing_Guide.html#L21
[pj]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L20
[pd]: ../../datasets/handbook-train/02-purchasing/environment/initial_workspace/Delegation_Memo.pdf
[pm]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L23
[ps]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L142
[ag]: ../../datasets/handbook-train/04-access/environment/initial_workspace/Access_Desk_Guide.html#L19
[aa]: ../../datasets/handbook-train/04-access/environment/initial_workspace/Access_Desk_Guide.html#L29
[ah]: ../../datasets/handbook-train/04-access/environment/initial_workspace/Access_Desk_Guide.html#L33
[aj]: ../../datasets/handbook-train/04-access/environment/initial_external_services/jira/jira_state.json#L27
[ar]: ../../datasets/handbook-train/04-access/environment/initial_workspace/Atlas_Access_Register.xlsx
[as]: ../../datasets/handbook-train/04-access/environment/initial_external_services/slack/slack.json#L140
[am]: ../../datasets/handbook-train/04-access/environment/initial_external_services/google_mail/inbox.json#L51
[cg]: ../../datasets/handbook-train/14-conference/environment/initial_workspace/Conference_Guide.html#L19
[cp]: ../../datasets/handbook-train/14-conference/environment/initial_workspace/Conference_Guide.html#L24
[ca]: ../../datasets/handbook-train/14-conference/environment/initial_workspace/Conference_Agenda.pdf
[cc]: ../../datasets/handbook-train/14-conference/environment/initial_external_services/google_calendar/calendar_data.json#L9
[cm]: ../../datasets/handbook-train/14-conference/environment/initial_external_services/google_mail/inbox.json#L27
[cu]: ../../datasets/handbook-train/14-conference/environment/initial_external_services/google_mail/inbox.json#L95
[gg]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/Grant_Closeout.html#L17
[gr]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/Grant_Closeout.html#L24
[gl]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/Grant_Expenses.xlsx
[gf]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/
[gm]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/google_mail/inbox.json#L15
[gj]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/jira/jira_state.json#L27
[gc]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/jira/jira_state.json#L394
[g2]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/G2_receipt.pdf
[g3]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/G3_receipt.pdf
[mg]: ../../datasets/handbook-train/20-meeting/environment/initial_workspace/Follow_Through_Guide.html#L19
[ml]: ../../datasets/handbook-train/20-meeting/environment/initial_workspace/Follow_Through_Guide.html#L27
[me]: ../../datasets/handbook-train/20-meeting/environment/initial_workspace/Follow_Through_Guide.html#L31
[mn]: ../../datasets/handbook-train/20-meeting/environment/initial_workspace/Launch_Meeting_Notes.pdf
[ms]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/slack/slack.json#L99
[mj]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/jira/jira_state.json#L55
[mc]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/google_calendar/calendar_data.json#L4
[pa]: ../../datasets/handbook-train/02-purchasing/environment/initial_workspace/Purchasing_Guide.html#L24
[pl]: ../../datasets/handbook-train/02-purchasing/environment/initial_workspace/Purchasing_Guide.html#L26
[pt]: ../../datasets/handbook-train/02-purchasing/environment/initial_workspace/Purchasing_Guide.html#L28
[au]: ../../datasets/handbook-train/04-access/environment/initial_external_services/slack/slack.json#L6
[ae]: ../../datasets/handbook-train/04-access/environment/initial_workspace/Access_Desk_Guide.html#L27
[cm2]: ../../datasets/handbook-train/14-conference/environment/initial_external_services/google_mail/inbox.json#L46
[cm4]: ../../datasets/handbook-train/14-conference/environment/initial_external_services/google_mail/inbox.json#L80
[cs]: ../../datasets/handbook-train/14-conference/environment/initial_external_services/google_mail/inbox.json#L114
[gfollow]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/Grant_Closeout.html#L30
[gs]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/google_mail/inbox.json#L102
[mj1]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/jira/jira_state.json#L132
[ms4]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/slack/slack.json#L111
[ms6]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/slack/slack.json#L118
[ms5]: ../../datasets/handbook-train/20-meeting/environment/initial_external_services/slack/slack.json#L132
[pj2]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L96
[pj3]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L169
[pj4]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L242
[pj5]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L315
[pj6]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L388
[pj7]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/jira/jira_state.json#L461
[pm2]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L42
[pm3]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L59
[pm4]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L76
[pm5]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L93
[pm6]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L110
[pm7]: ../../datasets/handbook-train/02-purchasing/environment/initial_external_services/google_mail/inbox.json#L127
[aj2]: ../../datasets/handbook-train/04-access/environment/initial_external_services/jira/jira_state.json#L115
[aj3]: ../../datasets/handbook-train/04-access/environment/initial_external_services/jira/jira_state.json#L188
[aj4]: ../../datasets/handbook-train/04-access/environment/initial_external_services/jira/jira_state.json#L261
[aj5]: ../../datasets/handbook-train/04-access/environment/initial_external_services/jira/jira_state.json#L334
[as2]: ../../datasets/handbook-train/04-access/environment/initial_external_services/slack/slack.json#L153
[as3]: ../../datasets/handbook-train/04-access/environment/initial_external_services/slack/slack.json#L161
[as5]: ../../datasets/handbook-train/04-access/environment/initial_external_services/slack/slack.json#L177
[gj2]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/jira/jira_state.json#L103
[gj3]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/jira/jira_state.json#L176
[gj4]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/jira/jira_state.json#L249
[gj5]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/jira/jira_state.json#L322
[gm2]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/google_mail/inbox.json#L34
[gm3]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/google_mail/inbox.json#L51
[gm5]: ../../datasets/handbook-train/17-grants/environment/initial_external_services/google_mail/inbox.json#L85
[g1]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/G1_receipt.pdf
[g5]: ../../datasets/handbook-train/17-grants/environment/initial_workspace/G5_receipt.pdf
