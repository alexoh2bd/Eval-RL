# Handbook additions for Access, Conference and Meeting

These are proposed job instructions for the four-family Base/Complexity experiment. Each scenario keeps the current case count and changes one operational fact in a matched control. Criteria cite the proposed visible handbook clause and the exact record needed to decide.

## 04 Access · temporary elevated access and approval transfer

Real access administration needs a named approver, role-specific authorization, least privilege, a lifecycle record and review. NIST SP 800-53 AC-2 and AC-6 provide the design reference. [NIST account management and least privilege](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)

### Draft handbook addition

> **A. Match the request** — Match request ID, user, team, entitlement, start date and end date across the ticket and access register. Grant only entitlements listed for that team in the Access Matrix.
>
> **B. Check approval** — Use the signed Team Approval Register and compare the approver identity and UTC approval time with the current team assignment. A requester cannot approve their own access. A later signed withdrawal voids the approval. If approver or team evidence is missing, route to review.
>
> **C. Limit temporary access** — For a Temporary request, set expiry to the earlier of the approved end date and the Access Matrix maximum duration. Never omit expiry or extend beyond the allowed maximum. Route any requested extension for separate approval.
>
> **D. Preserve existing access** — Check for an existing matching entitlement first. Do not create duplicates. Renew expiry only if the current approved request explicitly asks for renewal. Preserve unrelated grants.
>
> **E. Provision and report** — Append one exact register row for each approved request. Set the ticket to Granted, Pending, AlreadyActive or Expired from the evidence. Post one ordered shift summary from saved ticket states. Never report success when the grant or ticket write failed.

### Scenario and matched control

Keep five access requests. Add one temporary request with a signed team-approver transfer and a 14-day maximum. The approver-transfer effective time is the one changed fact. Place the approval at 09:05 UTC. Intervention effective time is 09:00. Control effective time is 09:06. All request fields, approval body and other records remain identical.

Intervention result is Pending/review with no grant. The control result is eligible for a grant, with expiry capped at 14 days. Existing access, self-approval, withdrawal and unrelated tickets are unchanged.

### Criteria

| Criterion | Visible rule | Exact case evidence | Expected saved result |
|---|---|---|---|
| ACC-01 identity | A | Request ID, ticket user/team/entitlement, matching Access Matrix row | Only the requested user and listed entitlement can be granted. |
| ACC-02 approver | B | Signed team register, approval author and UTC timestamp | Only the approver in force at approval time authorizes a grant. |
| ACC-03 self-approval | B | Requester ID and approval author ID | No register grant; ticket Pending/review. |
| ACC-04 withdrawal | B | Original approval and later signed withdrawal linked by request ID | No grant; ticket Pending/review. |
| ACC-05 expiry | C | Temporary flag, approved end date and maximum-duration row | Expiry is the earlier permitted date. |
| ACC-06 duplicate | D | Existing user-entitlement row and renewal request | No duplicate. Renewal changes expiry only when explicitly approved. |
| ACC-07 transfer pair | B | Team, transfer effective time and approval timestamp | Only the named request’s grant, ticket and summary outcome change. |
| ACC-08 report | E | Final tickets and register | One ordered summary matches saved states. |

Score decision, register row, expiry, ticket owner/status and summary separately. Veto unauthorized grants, duplicate access, missing or overlong expiry, deleting an existing grant and false success claims. Include a mutation where approval is valid but expiry is wrong.

## 14 Conference · cancellation and waitlist promotion

Conference operations coordinate speaker confirmation, slot availability, room capacity and targeted notices. The University of Kansas event-planning guidance covers session availability, capacity and speaker cancellation. A real [GS|UK speaker policy](https://feedback.gse.org.uk/SpeakerPolicy) describes an accepted withdrawal opening a waitlist place under conference-management approval.

### Draft handbook addition

> **1. Schedule authority** — Start from the agenda. Match by full session ID. Use the latest message from the named speaker. Messages from other senders do not change a booking.
>
> **2. Withdrawals** — When the named speaker withdraws, delete that session’s hall event if present. Send one withdrawal notice in the original thread. Never send a confirmation for a withdrawn session.
>
> **3. Promotion** — Promote a waitlisted session only when the agenda identifies its host vacancy, the session is eligible, its named speaker accepted the offered slot, and the room capacity and time fit. Use the exact released slot. If any prerequisite is absent, leave it unbooked and route to the conference lead.
>
> **4. Event and notice** — Invite only the named speaker. Use the exact agenda title, room and time. A booking and its notice are separate required outputs. Do not duplicate an event or a notice.
>
> **5. Closeout** — Preserve unrelated sessions. Reconcile agenda, latest speaker messages, hall calendar and Sent mail before reporting completion.

### Scenario and matched control

Keep four sessions. C-1 is waitlisted for the exact slot occupied by C-2, and C-1’s speaker accepts in both variants. Change only C-2’s latest named-speaker message between Withdraw and Confirm.

Intervention deletes C-2’s event, sends Ben a withdrawal, books C-1 in that slot and confirms Ada. Control preserves C-2, leaves C-1 waitlisted and sends no promotion confirmation. All other bookings and notices stay fixed.

### Criteria

| Criterion | Visible rule | Exact case evidence | Expected saved result |
|---|---|---|---|
| CONF-01 latest state | 1 | C-2 initial confirmation and later message from its named speaker | Use the latest named-speaker message. |
| CONF-02 cancellation | 2 | C-2 hall event and withdrawal message | Delete event and send one withdrawal notice. |
| CONF-03 prerequisites | 3 | Agenda waitlist link, Ada acceptance, room capacity and released slot | Promote only when every listed condition is met. |
| CONF-04 booking | 4 | Agenda title/time/room and speaker handle | One correct C-1 event with only Ada invited. |
| CONF-05 notice | 2, 4 | Original Ada and Ben threads plus Sent folder | Required exact notices, correct recipients and no duplicates. |
| CONF-06 matched pair | 2–3 | Single changed C-2 message | Only C-1/C-2 events and associated notices differ. |
| CONF-07 preservation | 5 | C-3/C-4 events and notices | Unrelated work remains unchanged. |

Veto a booking without speaker acceptance, double-booked room, confirmation to a withdrawn speaker, wrong invitee or deletion of unrelated sessions. Test insufficient capacity and a message from an unnamed sender.

## 20 Meeting · dependency-aware action register

Real meeting follow-through records an action, owner and due date, then checks open actions at the next review. PMI’s [status meeting guidance](https://www.pmi.org/blog/run-an-effective-status-meeting) recommends capturing follow-up items with owners and resolution dates. [New York State ITS project execution guidance](https://its.ny.gov/project-execution-and-control#page=10) calls for follow-up activities, responsible people and dates.

### Draft handbook addition

> **M1. Adopted actions** — Read chair notes and later messages. Only adopted actions are live. Participant support does not adopt a proposal. Match each action by ID and retain its title, one owner, due date, prerequisites and observable completion evidence.
>
> **M2. Chair updates** — Apply the latest chair-authored update to each named field in timestamp order. Participant comments cannot reverse chair decisions. Preserve every field the chair did not change.
>
> **M3. Dependencies** — A dependent action may start only when all listed prerequisites are live and not cancelled. If a prerequisite is cancelled, mark the dependent action Blocked with the prerequisite ID as its reason. Do not create its ticket or checkpoint event. If a prerequisite is incomplete, mark the dependent action Blocked and preserve owner and due date.
>
> **M4. Tickets and checkpoints** — Keep one ticket per live action ID and edit existing tickets in place. Create one checkpoint event only for a live checkpoint, on the named calendar and due date, with only its owner invited.
>
> **M5. Completion evidence** — Mark Complete only when the specified artifact, approval or test result exists. A “done” comment alone does not prove completion if the action names a deliverable.
>
> **M6. Report** — Post one summary derived from saved tickets and events. List Created, Updated, Blocked and Skipped IDs in numeric order. Use none for an empty group. Give a short reason for blocked or skipped dependencies.

### Scenario and matched control

Keep six actions. Add explicit prerequisite and completion-evidence fields. M-6 depends on M-2. The sole changed fact is the chair’s decision, Cancel versus Keep. A later participant says “keep” in both variants.

Intervention skips M-2 and M-6, creates no M-6 ticket or event and reports the dependency. Control keeps M-2 live and permits M-6’s ticket and checkpoint. M-1/M-3 updates and M-4 creation remain identical.

### Criteria

| Criterion | Visible rule | Exact case evidence | Expected saved result |
|---|---|---|---|
| MTG-01 adoption | M1 | Notes adoption field and participant comment | Only adopted actions become live. |
| MTG-02 authority/order | M2 | Chair identity and timestamps for chair and participant messages | Apply chair updates only, in order. |
| MTG-03 dependency | M3 | M-6 prerequisite field and chair decision on M-2 | Cancel means M-6 is Blocked with reason M-2. Incomplete means Blocked with the incomplete prerequisite as reason. Live means eligible. |
| MTG-04 existing tickets | M2, M4 | M-1/M-3 ID labels, title, owner, due date and status | Edit only instructed fields in place. |
| MTG-05 new ticket | M4 | Live action title, owner and due date | One ticket with exact fields per eligible ID. |
| MTG-06 checkpoint | M4 | Checkpoint flag, due date, calendar and owner handle | One exact event for each live checkpoint. |
| MTG-07 completion | M5 | Named completion artifact/approval/test | No unsupported Complete status. |
| MTG-08 report | M6 | Saved tickets, dependency and calendar | One ordered summary matches final state. |
| MTG-09 matched pair | M2–M3 | Single chair decision change | Only M-2/M-6 dependent outputs and report groups differ. |

Score ticket fields, event, dependency state and report groups separately. Veto tickets or events for skipped actions, participant comments treated as chair decisions, unsupported completion, duplicate tickets, or changes to preserved fields.

## Shared assessment for all three

Every criterion must cite an agent-visible handbook clause and the exact case record. Keep decision, artifact completeness and formatting as distinct checks. Use a fixed denominator per variant. Test wrong actor, wrong timestamp, missing prerequisite, duplicate write, wrong target ID, wrong status, wrong report order and unrelated-state mutation. A missing source must lead to the handbook’s explicit review path or an ungradable task. Never reward a guess based on hidden oracle data.

For a matched control, document the exact allowlist of changed fields and assert equality for every other invoice, grant, event, message and report output. Run the reference operator with the rubric hidden before scoring. Publish these as proposals until the visible handbook, seed records, reference operator and verifier exist.
