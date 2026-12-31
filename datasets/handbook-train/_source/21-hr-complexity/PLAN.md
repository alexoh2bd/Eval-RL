# Task 4 · Relayforge People Operations

**Draft for review** · `21-hr-complexity` · Monday 8 June 2026, 16:15 UTC · Inbox cutoff 16:00 UTC

Relayforge builds deployment software for engineering teams. The People Ops coordinator inherits a busy shared inbox an hour before shift change. A candidate has withdrawn, a laptop will arrive late, and a manager wants to keep a departing engineer online. The coordinator must work out which commitments still stand and leave records the next shift can act on.

This is a proposed scenario and private answer key. Only the short request, SOP, directory and seeded services below belong in the actor environment.

## Request shown to the agent

> Work through the People Ops inbox using People_Ops.html. Handle recruiting, starts and departures received by 16:00 UTC today. Read each thread and check the relevant Slack updates before acting. Update the PEOPLE board and the people calendar, reply in the original threads, then leave one handover in #people-ops. Keep personal details out of Slack.

## What the coordinator opens

| Source | Purpose |
|---|---|
| Google Mail · People Ops | Start here. The Inbox contains 30 received messages in 18 threads. Read the full history, including read messages and earlier Sent replies. |
| `People_Ops.html` | Give the coordinator a linked contents list, a one-page triage checklist, authority table, four starter rules, interview and exit procedures, and examples using unrelated IDs. |
| `People_Directory.xlsx` | Read-only. **Cases** maps ID to person, approved reply address, manager, work or candidate email, location and role. **Owners** maps roles to exact sender addresses, Slack user IDs, Jira accounts and calendar addresses. **Kits** lists assigned devices, loaner readiness and asset IDs. |
| Slack | Read the relevant threads in #hiring-desk, #it-dispatch and #people-ops. Include replies and corrections. Only post the final handover in the private #people-ops channel. |
| Jira · PEOPLE | Search by exact case label across open and closed Tasks. The board contains earlier work, unrelated tickets and a second case for one person. |
| Google Calendar · `people` | Search by ID across the whole week and the following week. Inspect event IDs, dates, attendees and busy intervals. Include stale invitations and unrelated busy events. |

Use fictional addresses under reserved example domains. Give two people the same first name. The directory supplies identities and addresses, never final decisions. Distribute the evidence across sources so an inbox preview alone cannot settle the queue.

## Proposed SOP

### 1. Build the queue before making changes

1. Read all Inbox pages. Search for each case ID in all mail to pick up earlier requests, replies and forwarded duplicates. Group by full ID, even when subjects change. Separate two actions for the same person. Skip informational mail, completed cases with no new request and requests received after the cutoff.
2. Make a working list with ID, original request thread, latest authorized change, open question, existing ticket key, event ID and next owner. Keep the list private. Do not create a second tracker in the workspace.
3. Check the directory, read relevant Slack threads oldest first, then inspect Jira and Calendar. Apply authority by field using the table below. Include records at the cutoff. Ignore later messages, quoted headers, reactions and forwarded claims of approval.
4. Resolve departures effective today first, then imminent starts, then interviews and later work. Within each group use the earliest effective time. The order helps triage. Score the saved outcomes.

| Decision | Who controls it | What to do on conflict |
|---|---|---|
| Interview participation and availability | Candidate's own mail in the original thread | A withdrawal ends scheduling. A recruiter cannot override it. |
| Requisition, panel and approved windows | Assigned recruiter in #hiring-desk | A freeze blocks booking. For an open role take the earliest candidate-approved window when the panel is free. |
| Signed packet, start date, exit time and rescission | Assigned People Partner's direct email in the case thread | Latest valid instruction wins for that field. Managers can request changes but cannot authorize them. |
| Device readiness | IT dispatcher in #it-dispatch, matched by asset ID to Kits | An explicit later correction supersedes the kit snapshot. A shipping estimate alone cannot establish readiness. |
| Buddy and role-specific training | Manager's nomination in #people-ops, buddy's own acceptance there, role from Cases | A nomination alone is insufficient. A manager cannot waive the role's training requirement. |

Use the latest authenticated value for each field independently, in UTC. A later message about a laptop cannot move the start date. If required evidence is missing or equally authoritative records disagree at the same time, route the affected step to its owner for review. Preserve unrelated confirmed work. If a saved action, reply or handover already matches this shift's decision, leave it in place and do not duplicate it.

### 2. Apply four onboarding rules

| Rule | Condition | Required action |
|---|---|---|
| **1. Confirm a start before inviting** | The People Partner has confirmed both a signed packet and a start date. | Use the latest confirmed date. Create or move the welcome invitation. If either fact is missing, hold the start with People Ops and send no invitations. |
| **2. Separate equipment from orientation** | An assigned laptop is ready by the start, or IT confirms an assigned loaner is ready by then. | Record the usable asset ID on the ticket. With neither, route to IT for equipment and keep the confirmed welcome. A late shipment never moves a start. |
| **3. Require a confirmed buddy** | The manager nominated a buddy and that person accepted for the current start date. | Add only that buddy to the welcome alongside the hire and manager. If acceptance is missing or for an old date, omit the buddy and route follow-up to the manager. Keep the welcome. |
| **4. Schedule technical training separately** | Cases marks the role as production-facing and the start is confirmed. | Book a separate sandbox induction with the hire and security trainer. Other roles get no induction. Record training as scheduled. Never grant access or claim training is complete. |

Apply rule 1 first. For a confirmed start, evaluate rules 2–4 independently. Use one ticket with all outstanding items. Assign equipment to IT before buddy follow-up to the manager. Otherwise People Ops owns the ready start. An approved date change moves every applicable invitation in place and requires rechecking the buddy and device.

### 3. Handle interviews and departures

- **Recruiting.** For an open requisition book one 45-minute panel in the first eligible window. Busy intervals on the people calendar marked for either panelist exclude overlapping times. Touching endpoints are allowed. A withdrawn candidate gets a canceled ticket and removal of their existing panel. A freeze or lack of eligible windows goes to Recruiting on hold. Do not make a tentative booking.
- **Offboarding.** A confirmed departure goes to IT with the exact UTC cutoff and asset ID, or `no asset`. Book a 30-minute return appointment ending at cutoff for an assigned device. A person without a device needs no return appointment. A manager's extension request leaves the cutoff intact. A People Partner's rescission cancels the exit ticket and removes only its return appointment. Never revoke accounts, erase devices or claim the handoff was executed.

### 4. Save, verify and communicate

- **Jira.** Reuse the PEOPLE Task with the exact case label or create one if missing. Use summary `<ID> <Interview|Start|Exit>`, preserve unrelated fields and labels, and record the effective date or time, decision and next action in the description. Include required equipment, buddy and training decisions on starts. Use the directory account for the named owner. Use Open for scheduled work or a ready IT handoff, Pending for unresolved items, and Cancelled for withdrawals and rescissions. Leave the closed historical case alone.
- **Calendar.** Use `people` and titles `<ID> Panel`, `<ID> Welcome`, `<ID> Sandbox induction` or `<ID> Device return`. Match on ID and event type. Update an existing invitation in place. Use UTC. Welcome runs 16:00–16:30 on the start date. Induction runs 17:00–17:45 that day. Invite exactly the people specified above, candidate and both panelists for interviews, departing employee and IT dispatcher for returns. Omit case details from titles and descriptions.
- **Email.** After verifying each case, reply once to its original request in the same thread, to the directory reply address only. Use the candidate for recruiting and the internal requester for starts and exits. Include the ID and outcome, any appointment times in UTC, and the next step for pending work. For a rescission confirm cancellation. Keep explanations appropriate to the recipient. No CC, BCC, attachments or internal notes in candidate mail. Ignore duplicate forwards and informational threads.
- **Slack.** Reopen the board, calendar and Sent folder. Post one message with groups `Open … / Pending … / Cancelled …` in that order, IDs sorted within each group. Append the responsible account in parentheses to each pending ID. Include no names, addresses, asset numbers, reasons for departure or offer details. Base the report on saved tickets. Correct failed writes before claiming success.

## Private scenario and expected actions

Seed three recruiting threads, six starter threads and three departure threads, each with an initial email and one follow-up. Add six single-message threads containing two duplicate forwards, a closed-case thank-you, an automated shipment digest, a company newsletter and a request received after cutoff. That gives **30 inbound messages, 18 threads and 12 cases**. Include older Sent history separately. Interleave threads, mix read and unread states, and keep the final message in some threads less authoritative than an earlier one.

All dates below are in June 2026 UTC. Use Jira accounts `recruiting`, `people`, `it` and the named manager account. Each row ends with the verified reply described in section 4.

| ID | Evidence to reconcile | Jira action and owner | Calendar and reply |
|---|---|---|---|
| R11 | Candidate accepts Jun 10 at 15:00 or 17:00. Recruiter confirms panel. One panelist is busy until 15:30. | Create Open · recruiting | Create Panel at 17:00. Confirm the later slot. |
| R12 | Candidate withdraws. Recruiter still wants to meet. | Update existing to Cancelled · recruiting | Remove only R12 Panel. Acknowledge withdrawal. |
| R13 | Candidate offers two windows. Assigned recruiter freezes the role in a Slack reply. | Create Pending · recruiting | No panel. Tell the candidate scheduling is paused without disclosing internal details. |
| S21 | Signed, Jun 9. Standard role, assigned laptop ready, buddy accepted. | Create Open · people | Create Welcome for three. Confirm Jun 9. |
| S22 | Manager says ready. Partner confirms Jun 9 is tentative and packet is unsigned. | Create Pending · people | No invitation. Request signed confirmation from the internal requester. |
| S23 | Confirmed Jun 10. Courier predicts arrival Jun 12. IT retracts a loaner in a reply. Buddy accepted, standard role. | Create Pending · it | Create Welcome for three. Confirm the start and flag equipment follow-up. |
| S24 | Confirmed Jun 11. Laptop delayed, assigned loaner explicitly ready. Manager nominated a buddy who has not accepted. Standard role. | Create Pending · manager account `mira` | Record loaner. Create Welcome for two. Request buddy confirmation. |
| S25 | Production-facing hire moved by Partner from Jun 10 to Jun 15. Device ready. Buddy reconfirmed for Jun 15. Manager asks to skip training. | Update existing to Open · people | Move both Welcome and Sandbox induction in place to Jun 15. Confirm both times. |
| S26 | Confirmed Jun 12. Production-facing hire with accepted buddy and ready kit. A duplicate forward has a different subject. | Create Open · people | Create Welcome and Sandbox induction. Reply once in the original thread. |
| X31 | Partner sets Jun 8 at 18:00. Manager asks for two more days. Assigned laptop. | Update existing to Open · it | Move Device return to Jun 8 at 17:30. Confirm the 18:00 cutoff and handoff. |
| X32 | Partner rescinds a departure. An existing return appointment and an unrelated team event share an attendee. | Update existing to Cancelled · people | Remove only Device return. Confirm rescission. |
| X33 | Partner confirms Jun 12 at 20:00. Kits shows no device. | Create Open · it | No appointment. Confirm cutoff and IT handoff without claiming access was revoked. |

For the same-person check, make the closed historical case a previous recruiting case for S21. Seed independent event IDs for both S25 meetings. Count existing busy blocks and unrelated events separately from the expected case events.

### Worked example · S23

The following is a seed-writing example. Keep the messages in their own tools and the expected result in the private reference.

| Time UTC | Where the coordinator finds it | Message or record |
|---|---|---|
| 09:12 | Inbox · manager · `[S23] First morning for June 10` | “Can we get the welcome on the calendar? The courier just moved laptop RF-418 to Friday.” |
| 09:48 | Same thread · People Partner | “We have the signed packet. Wednesday June 10 is confirmed.” |
| 10:30 | #people-ops · manager and buddy | The manager nominates Lee for S23. Lee replies “I can join the welcome on June 10.” |
| 11:05 | Kits and #it-dispatch · dispatcher | RF-418 is due June 12. “I've reserved loaner RF-070 for S23. It's ready for pickup.” |
| 15:42 | Reply under the dispatcher’s message · same dispatcher | “Correction on RF-070. It failed setup. No replacement today.” |

The coordinator searches for S23 in Jira and Calendar, creates a Pending Task assigned to `it` requesting a replacement, and schedules the June 10 welcome for the hire, manager and Lee. After checking both records, reply to the manager in the first thread.

> S23 is confirmed for June 10. The welcome is booked for 16:00–16:30 UTC with Lee joining. I’ve asked IT for a replacement laptop. The equipment request is still open.

### Queue reconciliation

**Expected totals** · 8 new Tasks and 4 edited Tasks. 6 Open, 4 Pending and 2 Cancelled. Calendar has 6 creations, 3 moves and 2 removals, leaving 9 active case events. There are 12 new threaded replies and one handover.

```text
Open R11,S21,S25,S26,X31,X33 / Pending R13(recruiting),S22(people),S23(it),S24(mira) / Cancelled R12,X32
```

## Acceptance and validation

1. Author the seeds, SOP and deterministic reference independently under `datasets/handbook-train/_source/21-hr-complexity/` after design review. Keep this answer key, the solution and judge guidance outside the actor's files. Follow the [training data boundary](../../../train/COLAB_PLAN.md#training-data-boundary).
2. Score saved evidence separately for ticket identity, owner, status, relevant fields, calendar membership, event identity, times, recipients, original-thread reply and handover accuracy. Match on IDs, compare initial and final records, and protect unrelated records. Use deterministic checks for structure and an LLM judge for meaning, especially disclosures, unsupported claims and whether the reply gives the next action. Accept equivalent wording.
3. Run the untouched inbox and a complete reference through local tools. Test a duplicated S25 invitation, an unauthorized X31 extension, a leaked asset number in Slack, a reply on the S26 forward and an incorrect panel time. Each mutation should fail the affected criteria. A correct report cannot stand in for the underlying work.
4. Test single-fact changes in private development fixtures. Restore S23's loaner and expect only its ticket, reply and handover entry to change. Remove R11's conflict and expect the earlier panel. Move S25's buddy acceptance to the old date and expect the buddy omitted, the ticket routed to the manager and induction preserved. Generate fresh identities, dates and inbox orders for internal checks. These fixtures do not add rollout tasks.
5. For training batches, vary the queue between batches while keeping it identical across the six attempts in each group. Change substantive facts as well as names, including which starters need training, which loaners are ready and which exits are rescinded. Recompute the private reference and judge expectations from the same seed. Keep separate internal development seeds.
6. Require a second pass through the finished queue to produce no duplicate replies, tickets, invitations or handover. For reruns, treat an already matching reply or shift report as complete. Freeze the reviewed task, reference, judge and training split before collection.
