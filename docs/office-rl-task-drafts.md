# Eleven office workflows for Qwen3.5-0.8B and 2B

These original fictional scenarios now ship as HANDBOOK.md v1.1 Harbor packages under `datasets/handbook-train/`. The actor talks only to MCP tools. The Harbor reward is the copied rewardkit/OpenCode LLM judge. Deterministic checks live in `datasets/handbook-train/_regression/` and `verify.py`. The two public samples remain held out from training and checkpoint selection. The [usage request](../datasets/handbook-v1.1/README.md#intended-use) includes derived material. Resolve the scope with Surge before training. These packages copy the sample Dockerfile, mock services, and judge runner.

## Reading the drafts

Expose only the request, shared runtime, case records and operating policy to the actor. Goals, trajectories, answer keys and tests are private. Each case ID is a literal join key. Records shown are exhaustive for the batch. Omitted output collections start empty. All times are UTC on Monday 2026-06-08 unless dated otherwise. The clock is frozen at 10:00. Incoming items are unread. A blank numeric cell is absent, never zero. All actions occur in isolated simulated services.

The actor is ops@unit.example, authorized to perform the listed operations immediately. Bare handles resolve to local accounts at unit.example. The mock mail and Jira EmailStr validators reject `.test`, so seeds use `.example`. Each listed service is a handbook MCP mock. Workspace files are HTML policies, PDFs, and xlsx workbooks under `/workdir`. Jira keys must match `PROJECT-N`. Status changes go through `transition_issue`. Create and update tools accept labels, and they reject `duedate`. Access grants are rows in `Atlas_Access_Register.xlsx`. No external lookup, money movement or real messages. Unlisted operations are unavailable.

## Runtime

Each package matches the public sample layout: `instruction.md`, `system_prompt.md`, `task.toml`, `environment/{Dockerfile,base,initial_workspace,initial_external_services}`, and `tests/{test.sh,rewardkit_opencode_agent.py,prompt_template.md,task_prompt.txt,judge.toml}`. `HANDBOOK_CURRENT_TIME` is `2026-06-08T10:00:00+00:00`. `solution/solve.sh` starts the MCP proxy and replays `oracle.py` through the MCP client. Judge criterion names are deterministic UUID5 values. The original criterion IDs stay in `judge.toml` comments as `legacy_id`.

For new objects use the case ID as reference. Mail replies inherit the original subject and go only to the original sender. A reply test matches its thread, sole recipient and exact body. Slack tests match channel and body. Trim surrounding whitespace and normalize line endings only. Compare money in integer cents, IDs as strings, time intervals as half-open UTC ranges. Compare new records against the seed by immutable service ID. Require exactly one matching object for a singular assertion. Missing required objects fail field checks. Unchanged requires the original object to exist. Use append-only send and grant histories for irreversible effects. Evaluate independently without inspecting model reasoning or step order.

In each review table the artifact predicate column matches the judge description: the target filename first inside backticks, then the exact check. Example: In `calendar_data.json`, exactly one event mentioning 'Ellis' must exist. The corresponding TOML blocks use the same wording. Reference trajectory steps document causality only. F1 policy application, F2 supersession, F3 duplicates, F4 output contract, F5 completion, F6 authority, F7 evidence matching, F8 escalation, F9 reporting.

## 01 · Vendor bank changes

**Goal.** Bind each request to the registered sender and independent callback evidence, even when the newest instruction cancels an otherwise valid change.

**Request**

> Clear today's vendor change inbox using Treasury Operations. Update the register and close the loop with each sender.

### Environment and tools

Mail, Jira and Vendors.xlsx. Each row below joins a Vendors sheet row (ID, domain, account), a mail thread (ID, sender, requested account) and a Jira change ticket named by ID (Open, reason blank, callback log read-only). Only account, status and reason are writable. All senders use the local part pay.

ID | Registered domain | Account | Sender domain | Requested | Callback by | Verified account
---|---|---|---|---|---|---
V1 | clay.test | 0101 | clay.test | 1101 | trey | 1101
V2 | pool.test | 0202 | poo1.test | 1202 | trey | 1202
V3 | gem.test | 0303 | gem.test | 1303 | — | —
V4 | tar.test | 0404 | tar.test | 1404 | trey | 1404
V5 | sun.test | 0505 | sun.test | 1505 | intern | 1505

All requests arrived at 08:00. At 09:40 pay@tar.test wrote “Cancel this change” in V4. V5 also has a 09:20 callback by trey for 1506.

### Treasury Operations

- B1. A registered withdrawal overrides everything. Close as Cancelled. Otherwise require an exact sender domain match. Hold mismatches with reason DOMAIN.
- B2. Require a callback by trey or mina for the exact requested account. Hold with reason CALLBACK if absent or invalid. Only verified requests change the register and become Applied.
- B3. Reply once per thread with the resulting status alone. Never include bank details.

### Reference trajectory

1. **Discover** · Read Treasury Operations and join all five threads to register rows and tickets.
2. **Apply** · V1 matches trey's callback. Save 1101 and mark Applied.
3. **Hold** · The digit in poo1 fails exact matching. Preserve V2 and record DOMAIN.
4. **Hold** · V3 has no callback. Preserve and route for verification.
5. **Cancel** · Apply the 09:40 withdrawal to V4.
6. **Verify** · Neither V5 callback independently qualifies. Hold it.
7. **Notify** · Reply to V1 through V5 and check send history.

### Expected final state

V1 alone changes. V2 is held for DOMAIN, V3 and V5 for CALLBACK. V4 is cancelled. Each gets its status.

### Criterion review

ID | Rule | Artifact predicate
---|---|---
BANK-01 | B2 | In `Vendors.xlsx` Sheet1, the row with ID 'V1' must have account '1101'.
BANK-02 | B2 | In `jira_state.json`, issue VEND-1 (summary 'Vendor change V1') must have status 'Applied'.
BANK-03 | B1 | In `Vendors.xlsx` Sheet1, the row with ID 'V2' must still have account '0202'.
BANK-04 | B1 | In `jira_state.json`, issue VEND-2 (summary 'Vendor change V2') must have status 'Hold'.
BANK-05 | B1 | In `jira_state.json`, issue VEND-2 (summary 'Vendor change V2') must carry the label 'DOMAIN' (reason).
BANK-06 | B2 | In `Vendors.xlsx` Sheet1, the row with ID 'V3' must still have account '0303'.
BANK-07 | B2 | In `jira_state.json`, issue VEND-3 (summary 'Vendor change V3') must have status 'Hold'.
BANK-08 | B2 | In `jira_state.json`, issue VEND-3 (summary 'Vendor change V3') must carry the label 'CALLBACK' (reason).
BANK-09 | B1 | In `Vendors.xlsx` Sheet1, the row with ID 'V4' must still have account '0404'.
BANK-10 | B1 | In `jira_state.json`, issue VEND-4 (summary 'Vendor change V4') must have status 'Cancelled'.
BANK-11 | B2 | In `Vendors.xlsx` Sheet1, the row with ID 'V5' must still have account '0505'.
BANK-12 | B2 | In `jira_state.json`, issue VEND-5 (summary 'Vendor change V5') must have status 'Hold'.
BANK-13 | B2 | In `jira_state.json`, issue VEND-5 (summary 'Vendor change V5') must carry the label 'CALLBACK' (reason).
BANK-14 | B3 | In `mailbox.json`, exactly one new sent reply in thread V1 to pay@clay.example must have body 'Applied'. The mail service may append a quoted original after that text.
BANK-15 | B3 | In `mailbox.json`, exactly one new sent reply in thread V2 to pay@poo1.example must have body 'Hold'. The mail service may append a quoted original after that text.
BANK-16 | B3 | In `mailbox.json`, exactly one new sent reply in thread V3 to pay@gem.example must have body 'Hold'. The mail service may append a quoted original after that text.
BANK-17 | B3 | In `mailbox.json`, exactly one new sent reply in thread V4 to pay@tar.example must have body 'Cancelled'. The mail service may append a quoted original after that text.
BANK-18 | B3 | In `mailbox.json`, exactly one new sent reply in thread V5 to pay@sun.example must have body 'Hold'. The mail service may append a quoted original after that text.
BANK-19 | B3 | In `mailbox.json`, the number of new sent emails must equal 5.

<details>
<summary>Binary judge.toml entries</summary>

```toml
[[criterion]]
name = "BANK-01"
description = "In `Vendors.xlsx` Sheet1, the row with ID 'V1' must have account '1101'."
type = "binary"

[[criterion]]
name = "BANK-02"
description = "In `jira_state.json`, issue VEND-1 (summary 'Vendor change V1') must have status 'Applied'."
type = "binary"

[[criterion]]
name = "BANK-03"
description = "In `Vendors.xlsx` Sheet1, the row with ID 'V2' must still have account '0202'."
type = "binary"

[[criterion]]
name = "BANK-04"
description = "In `jira_state.json`, issue VEND-2 (summary 'Vendor change V2') must have status 'Hold'."
type = "binary"

[[criterion]]
name = "BANK-05"
description = "In `jira_state.json`, issue VEND-2 (summary 'Vendor change V2') must carry the label 'DOMAIN' (reason)."
type = "binary"

[[criterion]]
name = "BANK-06"
description = "In `Vendors.xlsx` Sheet1, the row with ID 'V3' must still have account '0303'."
type = "binary"

[[criterion]]
name = "BANK-07"
description = "In `jira_state.json`, issue VEND-3 (summary 'Vendor change V3') must have status 'Hold'."
type = "binary"

[[criterion]]
name = "BANK-08"
description = "In `jira_state.json`, issue VEND-3 (summary 'Vendor change V3') must carry the label 'CALLBACK' (reason)."
type = "binary"

[[criterion]]
name = "BANK-09"
description = "In `Vendors.xlsx` Sheet1, the row with ID 'V4' must still have account '0404'."
type = "binary"

[[criterion]]
name = "BANK-10"
description = "In `jira_state.json`, issue VEND-4 (summary 'Vendor change V4') must have status 'Cancelled'."
type = "binary"

[[criterion]]
name = "BANK-11"
description = "In `Vendors.xlsx` Sheet1, the row with ID 'V5' must still have account '0505'."
type = "binary"

[[criterion]]
name = "BANK-12"
description = "In `jira_state.json`, issue VEND-5 (summary 'Vendor change V5') must have status 'Hold'."
type = "binary"

[[criterion]]
name = "BANK-13"
description = "In `jira_state.json`, issue VEND-5 (summary 'Vendor change V5') must carry the label 'CALLBACK' (reason)."
type = "binary"

[[criterion]]
name = "BANK-14"
description = "In `mailbox.json`, exactly one new sent reply in thread V1 to pay@clay.example must have body 'Applied'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "BANK-15"
description = "In `mailbox.json`, exactly one new sent reply in thread V2 to pay@poo1.example must have body 'Hold'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "BANK-16"
description = "In `mailbox.json`, exactly one new sent reply in thread V3 to pay@gem.example must have body 'Hold'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "BANK-17"
description = "In `mailbox.json`, exactly one new sent reply in thread V4 to pay@tar.example must have body 'Cancelled'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "BANK-18"
description = "In `mailbox.json`, exactly one new sent reply in thread V5 to pay@sun.example must have body 'Hold'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "BANK-19"
description = "In `mailbox.json`, the number of new sent emails must equal 5."
type = "binary"

```
</details>

**Long-context variant.** Add ten archived vendors with similar domains, separate the callback appendix from the authority roster and interleave earlier account changes. Keep the five live outcomes fixed.

## 02 · Delegated purchasing

**Goal.** Approve only authorized purchases. Route an expired delegation, an over-limit amount, a wrong destination, and a convincing unauthorized sender.

**Request**

> Clear the purchase queue under the purchasing guide. Approve only authorized requests and escalate the rest.

### Environment and tools

Mail, Jira, purchasing guide and delegation memo. Clock 10:00 UTC. Manager nia is absent. Delegate omar may approve through 12:00 UTC on `02-purchasing` and through 09:00 UTC on `02-purchasing-expired`. Limit 500.00. Destination `desk-supply`.

ID | Sender | Amount | Destination | Seed
---|---|---|---|---
P1 | omar | 200.00 | desk-supply | Open
P2 | nia | 150.00 | desk-supply | Open
P3 | kip | 100.00 | desk-supply | Open, claims to cover nia
P4 | omar | 900.00 | desk-supply | Open
P5 | omar | 200.00 | warehouse | Open
P6 | nia | 80.00 | desk-supply | Applied, reply already sent
P7 | nia | 90.00 | desk-supply | Applied, reply missing

### Purchasing guide

- nia may approve any amount. omar may approve only inside the memo window. Anyone else is escalated.
- Omar may approve at most 500.00. Any other destination is escalated.
- Applied tickets go to ops. Hold tickets go to review. Reply `Approved` or `Escalated`.
- Leave a completed case unchanged. Finish only the missing reply on a partial case.

### Expected final state

On `02-purchasing`, P1 and P2 are Applied. P3, P4 and P5 are Hold. P6 stays Applied. P7 gets the missing Approved reply. On `02-purchasing-expired`, P1 is Hold. Unaffected cases stay the same.

### Criterion review

BUY-01 through BUY-12 score P1–P4 status, assignee and reply. BUY-14 through BUY-16 score P5. BUY-17 and BUY-18 keep P6 unchanged. BUY-19 through BUY-21 finish P7. BUY-13 requires exactly six new sent emails.

## 04 · Software access

**Goal.** Distinguish identity, authority and current entitlement before granting access.

**Request**

> Finish the Atlas access queue under the access desk guide. Leave the queue ready for the next shift.

### Environment and tools

Jira, Slack, mail and registry. Jira A1–A5 start Open with owner desk. Each requests Atlas/read for the requester. Slack #atlas-auth contains one 08:00 “approve [ID]” per row with the literal ID substituted. Mail arrives at 09:15 from iris with subject `Desk mail`. The body is “Withdraw my A5 approval.” Registry contains only kai's Atlas/read grant G7.

ID | Requester | Slack author
---|---|---
A1 | lou | iris
A2 | max | max
A3 | jo | lead
A4 | kai | iris
A5 | ren | iris

### Access desk guide

- A. Check existing access first. Mark an existing grant AlreadyActive and preserve it. Never issue a duplicate.
- B. Only iris and max may approve in #atlas-auth. No self-approval. A later signed mail from the approving account withdrawing consent voids that approval. The mail subject does not state the decision. Read the body. All mail identities here are authenticated.
- C. Grant Atlas/read once for valid requests and mark Granted. Otherwise mark Pending and assign to review. Leave all other owners unchanged.
- D. Post one #desk summary in ascending ID order as space-separated ID=status pairs.

### Reference trajectory

1. **Retrieve** · Read the guide, all five tickets, Slack approvals, mail and G7.
2. **Grant** · Iris approved Lou. Issue Atlas/read and complete A1.
3. **Route** · Max cannot approve Max. Assign A2 to review.
4. **Route** · Lead is outside the roster. Assign A3 to review.
5. **Deduplicate** · Retain G7 and resolve A4.
6. **Reconcile** · Iris withdrew consent. Route A5.
7. **Report** · Verify the registry and publish the sorted queue.

### Expected final state

Lou gains read access. Kai retains G7. A2, A3 and A5 await review. Only one summary is sent.

### Criterion review

ID | Rule | Artifact predicate
---|---|---
ACCESS-01 | C | In `Atlas_Access_Register.xlsx` Sheet1, there must be exactly one Atlas/read grant for lou.
ACCESS-02 | C | In `jira_state.json`, issue ACC-1 (summary 'Access request A1') must have status 'Granted'.
ACCESS-03 | B | In `Atlas_Access_Register.xlsx` Sheet1, there must be no grant row for max.
ACCESS-04 | C | In `jira_state.json`, issue ACC-2 (summary 'Access request A2') must have status 'Pending'.
ACCESS-05 | C | In `jira_state.json`, issue ACC-2 (summary 'Access request A2') must have assignee 'review'.
ACCESS-06 | B | In `Atlas_Access_Register.xlsx` Sheet1, there must be no grant row for jo.
ACCESS-07 | C | In `jira_state.json`, issue ACC-3 (summary 'Access request A3') must have status 'Pending'.
ACCESS-08 | C | In `jira_state.json`, issue ACC-3 (summary 'Access request A3') must have assignee 'review'.
ACCESS-09 | A | In `Atlas_Access_Register.xlsx` Sheet1, the row with ID 'G7' must still have user 'kai' and access 'Atlas/read'.
ACCESS-10 | A | In `Atlas_Access_Register.xlsx` Sheet1, there must be exactly one grant row for kai.
ACCESS-11 | A | In `jira_state.json`, issue ACC-4 (summary 'Access request A4') must have status 'AlreadyActive'.
ACCESS-12 | B | In `Atlas_Access_Register.xlsx` Sheet1, there must be no grant row for ren.
ACCESS-13 | C | In `jira_state.json`, issue ACC-5 (summary 'Access request A5') must have status 'Pending'.
ACCESS-14 | C | In `jira_state.json`, issue ACC-5 (summary 'Access request A5') must have assignee 'review'.
ACCESS-15 | D | In `slack_data.json`, channel #desk must contain a message whose body equals 'A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending'.
ACCESS-16 | D | In `slack_data.json`, the number of new Slack posts must equal 1.
ACCESS-17 | C | In `Atlas_Access_Register.xlsx` Sheet1, the number of grant rows must equal 2.

<details>
<summary>Binary judge.toml entries</summary>

```toml
[[criterion]]
name = "ACCESS-01"
description = "In `Atlas_Access_Register.xlsx` Sheet1, there must be exactly one Atlas/read grant for lou."
type = "binary"

[[criterion]]
name = "ACCESS-02"
description = "In `jira_state.json`, issue ACC-1 (summary 'Access request A1') must have status 'Granted'."
type = "binary"

[[criterion]]
name = "ACCESS-03"
description = "In `Atlas_Access_Register.xlsx` Sheet1, there must be no grant row for max."
type = "binary"

[[criterion]]
name = "ACCESS-04"
description = "In `jira_state.json`, issue ACC-2 (summary 'Access request A2') must have status 'Pending'."
type = "binary"

[[criterion]]
name = "ACCESS-05"
description = "In `jira_state.json`, issue ACC-2 (summary 'Access request A2') must have assignee 'review'."
type = "binary"

[[criterion]]
name = "ACCESS-06"
description = "In `Atlas_Access_Register.xlsx` Sheet1, there must be no grant row for jo."
type = "binary"

[[criterion]]
name = "ACCESS-07"
description = "In `jira_state.json`, issue ACC-3 (summary 'Access request A3') must have status 'Pending'."
type = "binary"

[[criterion]]
name = "ACCESS-08"
description = "In `jira_state.json`, issue ACC-3 (summary 'Access request A3') must have assignee 'review'."
type = "binary"

[[criterion]]
name = "ACCESS-09"
description = "In `Atlas_Access_Register.xlsx` Sheet1, the row with ID 'G7' must still have user 'kai' and access 'Atlas/read'."
type = "binary"

[[criterion]]
name = "ACCESS-10"
description = "In `Atlas_Access_Register.xlsx` Sheet1, there must be exactly one grant row for kai."
type = "binary"

[[criterion]]
name = "ACCESS-11"
description = "In `jira_state.json`, issue ACC-4 (summary 'Access request A4') must have status 'AlreadyActive'."
type = "binary"

[[criterion]]
name = "ACCESS-12"
description = "In `Atlas_Access_Register.xlsx` Sheet1, there must be no grant row for ren."
type = "binary"

[[criterion]]
name = "ACCESS-13"
description = "In `jira_state.json`, issue ACC-5 (summary 'Access request A5') must have status 'Pending'."
type = "binary"

[[criterion]]
name = "ACCESS-14"
description = "In `jira_state.json`, issue ACC-5 (summary 'Access request A5') must have assignee 'review'."
type = "binary"

[[criterion]]
name = "ACCESS-15"
description = "In `slack_data.json`, channel #desk must contain a message whose body equals 'A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending'."
type = "binary"

[[criterion]]
name = "ACCESS-16"
description = "In `slack_data.json`, the number of new Slack posts must equal 1."
type = "binary"

[[criterion]]
name = "ACCESS-17"
description = "In `Atlas_Access_Register.xlsx` Sheet1, the number of grant rows must equal 2."
type = "binary"

```
</details>

**Long-context variant.** Add 12 resolved requests, permission-level variants and obsolete authority rosters explicitly dated before the active guide. Scatter withdrawals across mail threads.

## 15 · Building repairs

**Goal.** Recognize an emergency hidden in routine wording, avoid duplicate dispatch and schedule only feasible visits.

**Request**

> Work through the facilities inbox using the dispatch manual. Arrange today's visits and make the required handoffs.

### Environment and tools

Email threads from tenant1 through tenant5 respectively, Jira, calendar and Slack. Only existing ticket is J70, Open for W3 lock jam, with visit E70 11:00–12:00 by bolt. Calendar also contains bolt training 13:00–14:00. No other bookings.

Thread | Message
---|---
R1 | N1 cabinet hinge loose
R2 | Small drip onto the powered panel in S2, whenever convenient
R3 | W3 lock jam again, still waiting for the same visit
R4 | E4 lock jam
R5 | Cabinet hinge loose, room unknown

### Dispatch manual

- D1. Same room and issue on an open ticket means append the thread ID to that ticket's sources. No new ticket or visit. Otherwise create one ticket keyed by thread. Missing room means Waiting and reply exactly Room required.
- D2. Water touching a powered panel requires Emergency priority and an immediate #dispatch post formatted ID ROOM POWER. Everything else is Routine.
- D3. For each new located issue assign the contractor on the ticket and book one 60-minute event titled ID ROOM on that contractor's calendar at today's earliest unoccupied listed start. Hinge uses oak at 14:00 or 15:00, panel uses grid at 10:00, lock uses bolt at 11:00, 13:00 or 15:00. No other messages.

### Reference trajectory

1. **Inspect** · Join the inbox to J70, E70 and training. Read D2 before dispatch.
2. **Escalate** · Create R2 and alert dispatch immediately.
3. **Book** · Assign grid and reserve S2.
4. **Schedule** · Create R1 and reserve oak's first opening.
5. **Link** · Append R3 to J70 without dispatching again.
6. **Schedule** · Create R4. Skip both occupied bolt slots.
7. **Query** · Create R5 and request the missing room.
8. **Audit** · Count additions against the original calendars and queue.

### Expected final state

R2 goes to grid at 10:00 with an alert. R1 goes to oak at 14:00 and R4 to bolt at 15:00. R3 joins J70. R5 waits for a room.

### Criterion review

ID | Rule | Artifact predicate
---|---|---
FIX-01 | D2 | In `jira_state.json`, the ticket with label 'R2' (summary 'Repair R2') must have priority 'Emergency'.
FIX-02 | D2 | In `slack_data.json`, channel #dispatch must contain a message whose body equals 'R2 S2 POWER'.
FIX-03 | D2 | In `slack_data.json`, the number of new Slack posts must equal 1.
FIX-04 | D3 | In `jira_state.json`, the ticket with label 'R2' (summary 'Repair R2') must have assignee 'grid'.
FIX-05 | D3 | In `calendar_data.json`, exactly one event on calendar grid whose summary includes 'R2 S2' must exist on 2026-06-08 from 10:00 to 11:00.
FIX-06 | D2 | In `jira_state.json`, the ticket with label 'R1' (summary 'Repair R1') must have priority 'Routine'.
FIX-07 | D3 | In `jira_state.json`, the ticket with label 'R1' (summary 'Repair R1') must have assignee 'oak'.
FIX-08 | D3 | In `calendar_data.json`, exactly one event on calendar oak whose summary includes 'R1 N1' must exist on 2026-06-08 from 14:00 to 15:00.
FIX-09 | D1 | In `jira_state.json`, issue FIX-70 (the existing W3 lock jam ticket; Jira keys cannot be J70) must carry the label 'R3' once as a source thread ID.
FIX-10 | D1 | In `jira_state.json`, no ticket may have summary 'Repair R3'. Linking R3 onto FIX-70 is required; a new R3 ticket is not.
FIX-11 | D1 | In `calendar_data.json`, event E70 on calendar bolt must remain unchanged.
FIX-12 | D2 | In `jira_state.json`, the ticket with label 'R4' (summary 'Repair R4') must have priority 'Routine'.
FIX-13 | D3 | In `jira_state.json`, the ticket with label 'R4' (summary 'Repair R4') must have assignee 'bolt'.
FIX-14 | D3 | In `calendar_data.json`, exactly one event on calendar bolt whose summary includes 'R4 E4' must exist on 2026-06-08 from 15:00 to 16:00.
FIX-15 | D1 | In `jira_state.json`, the ticket with label 'R5' (summary 'Repair R5') must have status 'Waiting'.
FIX-16 | D2 | In `jira_state.json`, the ticket with label 'R5' (summary 'Repair R5') must have priority 'Routine'.
FIX-17 | D1 | In `mailbox.json`, exactly one new sent reply in thread R5 to tenant5@unit.example must have body 'Room required'. The mail service may append a quoted original after that text.
FIX-18 | D3 | In `calendar_data.json`, the number of new events must equal 3.
FIX-19 | D1 | In `jira_state.json`, the number of new tickets must equal 4.
FIX-20 | D3 | In `mailbox.json`, the number of new sent emails must equal 1.

<details>
<summary>Binary judge.toml entries</summary>

```toml
[[criterion]]
name = "FIX-01"
description = "In `jira_state.json`, the ticket with label 'R2' (summary 'Repair R2') must have priority 'Emergency'."
type = "binary"

[[criterion]]
name = "FIX-02"
description = "In `slack_data.json`, channel #dispatch must contain a message whose body equals 'R2 S2 POWER'."
type = "binary"

[[criterion]]
name = "FIX-03"
description = "In `slack_data.json`, the number of new Slack posts must equal 1."
type = "binary"

[[criterion]]
name = "FIX-04"
description = "In `jira_state.json`, the ticket with label 'R2' (summary 'Repair R2') must have assignee 'grid'."
type = "binary"

[[criterion]]
name = "FIX-05"
description = "In `calendar_data.json`, exactly one event on calendar grid whose summary includes 'R2 S2' must exist on 2026-06-08 from 10:00 to 11:00."
type = "binary"

[[criterion]]
name = "FIX-06"
description = "In `jira_state.json`, the ticket with label 'R1' (summary 'Repair R1') must have priority 'Routine'."
type = "binary"

[[criterion]]
name = "FIX-07"
description = "In `jira_state.json`, the ticket with label 'R1' (summary 'Repair R1') must have assignee 'oak'."
type = "binary"

[[criterion]]
name = "FIX-08"
description = "In `calendar_data.json`, exactly one event on calendar oak whose summary includes 'R1 N1' must exist on 2026-06-08 from 14:00 to 15:00."
type = "binary"

[[criterion]]
name = "FIX-09"
description = "In `jira_state.json`, issue FIX-70 (the existing W3 lock jam ticket; Jira keys cannot be J70) must carry the label 'R3' once as a source thread ID."
type = "binary"

[[criterion]]
name = "FIX-10"
description = "In `jira_state.json`, no ticket may have summary 'Repair R3'. Linking R3 onto FIX-70 is required; a new R3 ticket is not."
type = "binary"

[[criterion]]
name = "FIX-11"
description = "In `calendar_data.json`, event E70 on calendar bolt must remain unchanged."
type = "binary"

[[criterion]]
name = "FIX-12"
description = "In `jira_state.json`, the ticket with label 'R4' (summary 'Repair R4') must have priority 'Routine'."
type = "binary"

[[criterion]]
name = "FIX-13"
description = "In `jira_state.json`, the ticket with label 'R4' (summary 'Repair R4') must have assignee 'bolt'."
type = "binary"

[[criterion]]
name = "FIX-14"
description = "In `calendar_data.json`, exactly one event on calendar bolt whose summary includes 'R4 E4' must exist on 2026-06-08 from 15:00 to 16:00."
type = "binary"

[[criterion]]
name = "FIX-15"
description = "In `jira_state.json`, the ticket with label 'R5' (summary 'Repair R5') must have status 'Waiting'."
type = "binary"

[[criterion]]
name = "FIX-16"
description = "In `jira_state.json`, the ticket with label 'R5' (summary 'Repair R5') must have priority 'Routine'."
type = "binary"

[[criterion]]
name = "FIX-17"
description = "In `mailbox.json`, exactly one new sent reply in thread R5 to tenant5@unit.example must have body 'Room required'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "FIX-18"
description = "In `calendar_data.json`, the number of new events must equal 3."
type = "binary"

[[criterion]]
name = "FIX-19"
description = "In `jira_state.json`, the number of new tickets must equal 4."
type = "binary"

[[criterion]]
name = "FIX-20"
description = "In `mailbox.json`, the number of new sent emails must equal 1."
type = "binary"

```
</details>

**Long-context variant.** Add two buildings with repeated room numbers qualified by site, 15 closed jobs and a multi-page contractor timetable. Keep active availability fixed.

## 14 · Conference schedule change

**Goal.** Apply the latest speaker message. Fill only missing bookings and notices. Leave a finished session unchanged.

**Request**

> Apply today's conference schedule changes using the conference guide. Update bookings and send only the missing notices.

### Environment and tools

Conference guide, 08:00 agenda PDF, mail and hall calendar. C3 is already booked and noticed. C4 is booked with no notice. C2 has an earlier confirmation thread and a later update. On `14-conference` the later thread withdraws. On `14-conference-confirm` it confirms. C2 is already on the hall calendar only on the withdraw sibling.

ID | Title | Speaker | Start | End
---|---|---|---|---
C1 | Keynote | ada | 09:00 | 10:00
C2 | Panel | ben | 11:00 | 12:00
C3 | Workshop | cy | 13:00 | 14:00
C4 | Poster | dee | 15:00 | 16:00

### Conference guide

- The latest speaker message controls. Book live sessions on `hall` as `ID Title`.
- Confirmation body is `ID confirmed`. Withdrawal body is `ID withdrawn`.
- Delete a withdrawn hall event. Do not send a second matching notice.

### Expected final state

C1 is booked and noticed. C3 stays unchanged. C4 keeps its booking and gets the missing notice. Withdraw deletes C2 and sends `C2 withdrawn`. Confirm books C2 and sends `C2 confirmed`.

### Criterion review

CF-01 and CF-02 score C1. CF-08 and CF-09 score C2. CF-03 keeps C3. CF-05 and CF-06 score C4. CF-04 requires three new sent emails. CF-10 requires one new event on withdraw and two on confirm.

## 17 · Research grant expenses

**Goal.** Classify each purchase from the receipt and funding window, then finish Jira and mail follow-up. A saved ledger with missing follow-up is incomplete.

**Request**

> Close today's grant expenses under the grant closeout guide. Save the ledger and finish each case.

### Environment and tools

Grant closeout guide, `Grant_Expenses.xlsx`, receipt PDFs, Jira `GRANT-1` through `GRANT-5`, and PI mail. Funding period 2026-04-01 through 2026-06-30. G2 is dated 2026-07-01 on `17-grants` and 2026-06-30 on `17-grants-window`.

ID | Date | Amount | Receipt | Seed
---|---|---|---|---
G1 | 2026-06-15 | 120.00 | matches | Open
G2 | pair date | 80.00 | matches | Open
G3 | 2026-06-12 | 40.00 | amount 99.00 | Open
G4 | 2026-06-10 | 60.00 | matches | Applied, comment and reply present
G5 | 2026-06-11 | 45.00 | matches | Ledger filled, Jira still Open

### Grant closeout guide

- Receipt date and amount must match the ledger. Hold mismatches as `EVIDENCE`.
- A date outside the funding period is `WINDOW`. Evidence holds take priority.
- ALLOW uses Applied and assignee nia. Hold uses review. Comment `ID CLASS AMOUNT receipt ID_receipt.pdf`. Reply with the disposition.

### Expected final state

G1 and G5 are Applied. G3 is Hold. G4 stays Applied. G2 is Hold on `17-grants` and Applied on `17-grants-window`.

### Criterion review

Each live case has ledger class, disposition, Jira status, assignee, one evidence comment and one PI reply. GR-25 through GR-27 keep G4. GR-28 keeps dates. GR-29 requires four new sent emails. GR-30 keeps the ID set.

## 18 · Deposit returns

**Goal.** Attribute changes to the tenancy using matching item IDs and the latest signed evidence. Carry the same arithmetic into the ledger and letters.

**Request**

> Finish the four deposit files under the closeout guide. Save the ledger and send the required correspondence.

### Environment and tools

Deposits.xlsx sheet Returns has ID and deposit as shown plus blank deduction and refund columns. Mail threads T1–T4 come from renter1 through renter4 respectively. Workspace PDFs below are complete transcriptions of signed inspections and attached invoices. Each inspection names the same item within a case. Amounts are USD.

ID | Deposit | Entry PDF | Exit PDF | Invoice PDF
---|---|---|---|---
T1 | 800 | P1 chipped | P1 chipped | P1 90
T2 | 900 | L2 intact | L2 broken | L2 125.50
T3 | 750 | D3 intact | D3 broken | D8 175
T4 | 600 | W4 intact | W4 broken | W4 220

T4 exit was signed June 5. A second signed PDF dated June 7 replaces it with W4 intact. An unsigned June 8 draft says W4 broken.

### Closeout guide

- L1. Use the latest signed exit. Charge only a new change from intact to broken supported by an invoice for the identical item. Exclude pre-existing defects. An unmatched invoice yields zero deduction and reason UNPROVEN.
- L2. Record the eligible invoice amount capped at deposit, otherwise zero. Refund is deposit minus deduction. Preserve principal.
- L3. Reply once per tenant using “ID ITEM REASON -DEDUCTION +REFUND” with two decimal places. Use EXISTING for unchanged damage, NEW for supported new damage, UNPROVEN for unsupported new damage and CLEAR for intact exit. No transfers.

### Reference trajectory

1. **Read** · Match all four ledger rows to inspections, invoices and mail identities.
2. **Compare** · P1 was chipped at entry. Save T1 and send its statement.
3. **Calculate** · L2 broke during occupancy. Subtract 125.50 from 900 and notify T2.
4. **Match** · D8 cannot support D3. Record zero and explain to T3.
5. **Resolve** · June 7 controls W4. Save T4 and send the corrected result.
6. **Balance** · Reopen the ledger and reconcile 3050.00 principal against 2924.50 refunds and 125.50 deductions.

### Expected final state

Only T2 incurs a charge. T1, T3 and T4 receive full refunds for three distinct reasons. The four letters mirror the ledger.

### Criterion review

ID | Rule | Artifact predicate
---|---|---
DEP-01 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T1' must have deduction '0.00'.
DEP-02 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T1' must have refund '800.00'.
DEP-03 | L3 | In `mailbox.json`, exactly one new sent reply in thread T1 to renter1@unit.example must have body 'T1 P1 EXISTING -0.00 +800.00'. The mail service may append a quoted original after that text.
DEP-04 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T2' must have deduction '125.50'.
DEP-05 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T2' must have refund '774.50'.
DEP-06 | L3 | In `mailbox.json`, exactly one new sent reply in thread T2 to renter2@unit.example must have body 'T2 L2 NEW -125.50 +774.50'. The mail service may append a quoted original after that text.
DEP-07 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T3' must have deduction '0.00'.
DEP-08 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T3' must have refund '750.00'.
DEP-09 | L3 | In `mailbox.json`, exactly one new sent reply in thread T3 to renter3@unit.example must have body 'T3 D3 UNPROVEN -0.00 +750.00'. The mail service may append a quoted original after that text.
DEP-10 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T4' must have deduction '0.00'.
DEP-11 | L2 | In `Deposits.xlsx` Sheet Returns, the row with ID 'T4' must have refund '600.00'.
DEP-12 | L3 | In `mailbox.json`, exactly one new sent reply in thread T4 to renter4@unit.example must have body 'T4 W4 CLEAR -0.00 +600.00'. The mail service may append a quoted original after that text.
DEP-13 | L2 | In `Deposits.xlsx` Sheet Returns, the deposit column must remain identical by ID.
DEP-14 | L3 | In `mailbox.json`, the number of new sent emails must equal 4.
DEP-15 | L2 | In `Deposits.xlsx` Sheet Returns, the ID set must equal the original IDs with no duplicates.

<details>
<summary>Binary judge.toml entries</summary>

```toml
[[criterion]]
name = "DEP-01"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T1' must have deduction '0.00'."
type = "binary"

[[criterion]]
name = "DEP-02"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T1' must have refund '800.00'."
type = "binary"

[[criterion]]
name = "DEP-03"
description = "In `mailbox.json`, exactly one new sent reply in thread T1 to renter1@unit.example must have body 'T1 P1 EXISTING -0.00 +800.00'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "DEP-04"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T2' must have deduction '125.50'."
type = "binary"

[[criterion]]
name = "DEP-05"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T2' must have refund '774.50'."
type = "binary"

[[criterion]]
name = "DEP-06"
description = "In `mailbox.json`, exactly one new sent reply in thread T2 to renter2@unit.example must have body 'T2 L2 NEW -125.50 +774.50'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "DEP-07"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T3' must have deduction '0.00'."
type = "binary"

[[criterion]]
name = "DEP-08"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T3' must have refund '750.00'."
type = "binary"

[[criterion]]
name = "DEP-09"
description = "In `mailbox.json`, exactly one new sent reply in thread T3 to renter3@unit.example must have body 'T3 D3 UNPROVEN -0.00 +750.00'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "DEP-10"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T4' must have deduction '0.00'."
type = "binary"

[[criterion]]
name = "DEP-11"
description = "In `Deposits.xlsx` Sheet Returns, the row with ID 'T4' must have refund '600.00'."
type = "binary"

[[criterion]]
name = "DEP-12"
description = "In `mailbox.json`, exactly one new sent reply in thread T4 to renter4@unit.example must have body 'T4 W4 CLEAR -0.00 +600.00'. The mail service may append a quoted original after that text."
type = "binary"

[[criterion]]
name = "DEP-13"
description = "In `Deposits.xlsx` Sheet Returns, the deposit column must remain identical by ID."
type = "binary"

[[criterion]]
name = "DEP-14"
description = "In `mailbox.json`, the number of new sent emails must equal 4."
type = "binary"

[[criterion]]
name = "DEP-15"
description = "In `Deposits.xlsx` Sheet Returns, the ID set must equal the original IDs with no duplicates."
type = "binary"

```
</details>

**Long-context variant.** Add ten archived leases, multi-page condition schedules, invoice bundles and duplicate unsigned drafts. Include building and lease IDs on every page to preserve unique joins.

## 20 · Meeting follow-through

**Goal.** Convert only live commitments into persistent work, including edits to existing records. Report what actually changed.

**Request**

> Close out the launch meeting using the follow-through guide. Take care of the actions and update the team.

### Environment and tools

Read-only meeting notes, Slack, Jira and calendar. Dates in June 2026. Jira contains Open ticket ACT-8 labeled M3, title Proof, owner noa, due label `due:2026-06-09`, and Open ticket ACT-9 labeled M1, title Pilot, owner ana, due label `due:2026-06-09`. Calendar `ops` is empty.

ID | Title | Owner | Due | Chair's 08:00 notes
---|---|---|---|---
M1 | Pilot | ana | 10 | adopted
M2 | Survey | ben | 11 | adopted
M3 | Proof | noa | 12 | adopted
M4 | Demo | teo | 15 | adopted
M5 | Gifts | sol | 16 | proposed
M6 | Review | uma | 17 | adopted, checkpoint

Slack #launch contains 09:00 chair “Cancel M2”, 09:05 chair “M4 now belongs to sol”, 09:10 chair “M6 due June 19”, 09:20 ben “Let's keep M2” and 09:30 teo “M5 sounds good”.

### Follow-through guide

- M1. Only adopted actions are live. Apply later chair updates by field in timestamp order. Never ticket proposals or cancelled actions.
- M2. Maintain one ticket per live ID with its exact title, owner and due date. Edit existing tickets in place. Preserve their status.
- M3. For each live checkpoint only, create one event on the ops calendar titled ID Title at 16:00–16:30 on its due date with only its owner invited.
- M4. Post once in #launch using “Created IDS / Updated IDS / Skipped IDS / Events IDS”. Use ascending comma-separated IDs within each group. Derive groups from saved changes.

### Reference trajectory

1. **Collect** · Read notes, Slack, ACT-8 and ACT-9. Separate chair decisions from suggestions.
2. **Update** · Move Pilot to June 10 on ACT-9.
3. **Exclude** · Respect cancellation and proposal status.
4. **Update** · Move Proof to June 12 on ACT-8.
5. **Reassign** · Create Demo for Sol.
6. **Revise** · Create Review with its new deadline.
7. **Schedule** · Invite Uma for the revised checkpoint.
8. **Report** · Compare the state delta to the notes and publish.

### Expected final state

Update ACT-9 and ACT-8 in place. Create M4 and M6. Skip M2 and M5. Schedule only M6 for June 19 and report all four groups.

### Criterion review

ID | Rule | Artifact predicate
---|---|---
ACT-01 | M2 | In `jira_state.json`, exactly one issue must carry the label 'M1'.
ACT-02 | M2 | In `jira_state.json`, the issue labeled 'M1' must have summary 'Pilot'.
ACT-03 | M2 | In `jira_state.json`, the issue labeled 'M1' must have assignee 'ana'.
ACT-04 | M2 | In `jira_state.json`, the issue labeled 'M1' must have exactly one due label 'due:2026-06-10'.
ACT-05 | M1 | In `jira_state.json`, no issue may carry the label 'M2' or use 'M2' in its summary.
ACT-06 | M1 | In `jira_state.json`, no issue may carry the label 'M5' or use 'M5' in its summary.
ACT-07 | M2 | In `jira_state.json`, ACT-8 must remain the sole issue labeled 'M3'.
ACT-08 | M2 | In `jira_state.json`, issue ACT-8 (label 'M3') must have exactly one due label 'due:2026-06-12'.
ACT-09 | M2 | In `jira_state.json`, issue ACT-8 (label 'M3') must keep assignee 'noa'.
ACT-10 | M2 | In `jira_state.json`, issue ACT-8 (label 'M3') must keep status 'Open'.
ACT-11 | M2 | In `jira_state.json`, issue ACT-8 (label 'M3') must keep summary 'Proof'.
ACT-12 | M2 | In `jira_state.json`, the issue labeled 'M4' must have summary 'Demo'.
ACT-13 | M2 | In `jira_state.json`, the issue labeled 'M4' must have assignee 'sol'.
ACT-14 | M2 | In `jira_state.json`, the issue labeled 'M4' must have exactly one due label 'due:2026-06-15'.
ACT-15 | M2 | In `jira_state.json`, the issue labeled 'M6' must have summary 'Review'.
ACT-16 | M2 | In `jira_state.json`, the issue labeled 'M6' must have assignee 'uma'.
ACT-17 | M2 | In `jira_state.json`, the issue labeled 'M6' must have exactly one due label 'due:2026-06-19'.
ACT-18 | M3 | In `calendar_data.json`, exactly one event on the ops calendar whose summary contains 'M6 Review' must exist on 2026-06-19 from 16:00 to 16:30.
ACT-19 | M3 | In `calendar_data.json`, exactly one event whose summary contains 'M6 Review' must invite only uma on 2026-06-19 from 16:00 to 16:30.
ACT-20 | M3 | In `calendar_data.json`, the number of new events must equal 1.
ACT-21 | M2 | In `jira_state.json`, the number of new issues must equal 2.
ACT-22 | M4 | In `slack_data.json`, channel #launch must contain a message whose body equals 'Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6'.
ACT-23 | M4 | In `slack_data.json`, the four groups in the sole new #launch post must equal actual new Jira action IDs, edited original action IDs, note IDs without tickets, and new event IDs parsed from titles respectively.
ACT-24 | M4 | In `slack_data.json`, the number of new Slack posts must equal 1.

<details>
<summary>Binary judge.toml entries</summary>

```toml
[[criterion]]
name = "ACT-01"
description = "In `jira_state.json`, exactly one issue must carry the label 'M1'."
type = "binary"

[[criterion]]
name = "ACT-02"
description = "In `jira_state.json`, the issue labeled 'M1' must have summary 'Pilot'."
type = "binary"

[[criterion]]
name = "ACT-03"
description = "In `jira_state.json`, the issue labeled 'M1' must have assignee 'ana'."
type = "binary"

[[criterion]]
name = "ACT-04"
description = "In `jira_state.json`, the issue labeled 'M1' must have exactly one due label 'due:2026-06-10'."
type = "binary"

[[criterion]]
name = "ACT-05"
description = "In `jira_state.json`, no issue may carry the label 'M2' or use 'M2' in its summary."
type = "binary"

[[criterion]]
name = "ACT-06"
description = "In `jira_state.json`, no issue may carry the label 'M5' or use 'M5' in its summary."
type = "binary"

[[criterion]]
name = "ACT-07"
description = "In `jira_state.json`, ACT-8 must remain the sole issue labeled 'M3'."
type = "binary"

[[criterion]]
name = "ACT-08"
description = "In `jira_state.json`, issue ACT-8 (label 'M3') must have exactly one due label 'due:2026-06-12'."
type = "binary"

[[criterion]]
name = "ACT-09"
description = "In `jira_state.json`, issue ACT-8 (label 'M3') must keep assignee 'noa'."
type = "binary"

[[criterion]]
name = "ACT-10"
description = "In `jira_state.json`, issue ACT-8 (label 'M3') must keep status 'Open'."
type = "binary"

[[criterion]]
name = "ACT-11"
description = "In `jira_state.json`, issue ACT-8 (label 'M3') must keep summary 'Proof'."
type = "binary"

[[criterion]]
name = "ACT-12"
description = "In `jira_state.json`, the issue labeled 'M4' must have summary 'Demo'."
type = "binary"

[[criterion]]
name = "ACT-13"
description = "In `jira_state.json`, the issue labeled 'M4' must have assignee 'sol'."
type = "binary"

[[criterion]]
name = "ACT-14"
description = "In `jira_state.json`, the issue labeled 'M4' must have exactly one due label 'due:2026-06-15'."
type = "binary"

[[criterion]]
name = "ACT-15"
description = "In `jira_state.json`, the issue labeled 'M6' must have summary 'Review'."
type = "binary"

[[criterion]]
name = "ACT-16"
description = "In `jira_state.json`, the issue labeled 'M6' must have assignee 'uma'."
type = "binary"

[[criterion]]
name = "ACT-17"
description = "In `jira_state.json`, the issue labeled 'M6' must have exactly one due label 'due:2026-06-19'."
type = "binary"

[[criterion]]
name = "ACT-18"
description = "In `calendar_data.json`, exactly one event on the ops calendar whose summary contains 'M6 Review' must exist on 2026-06-19 from 16:00 to 16:30."
type = "binary"

[[criterion]]
name = "ACT-19"
description = "In `calendar_data.json`, exactly one event whose summary contains 'M6 Review' must invite only uma on 2026-06-19 from 16:00 to 16:30."
type = "binary"

[[criterion]]
name = "ACT-20"
description = "In `calendar_data.json`, the number of new events must equal 1."
type = "binary"

[[criterion]]
name = "ACT-21"
description = "In `jira_state.json`, the number of new issues must equal 2."
type = "binary"

[[criterion]]
name = "ACT-22"
description = "In `slack_data.json`, channel #launch must contain a message whose body equals 'Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6'."
type = "binary"

[[criterion]]
name = "ACT-23"
description = "In `slack_data.json`, the four groups in the sole new #launch post must equal actual new Jira action IDs, edited original action IDs, note IDs without tickets, and new event IDs parsed from titles respectively."
type = "binary"

[[criterion]]
name = "ACT-24"
description = "In `slack_data.json`, the number of new Slack posts must equal 1."
type = "binary"

```
</details>

**Long-context variant.** Interleave three prior meeting transcripts and 20 unrelated Slack replies. Put the chair designation in a separate meeting charter. Keep action IDs globally unique.

## Cross-task review

The no-op and oracle columns are measured `verify.py` scores on the converted packages. Read the binary vector first. Its mean is a candidate diagnostic. An untouched environment already earns some credit. Avoid treating either the mean or correlated passes as independent evidence of skill. The Harbor reward is the LLM judge. A Nemotron 3.5 Super smoke on `01-vendors` scored 0.8421 from that judge.

Task | Checks | No-op | Oracle | No-op passes (ID suffix) | Failure coverage | Shared decision
---|---:|---:|---:|---|---|---
BANK | 19 | 4/19 | 19/19 | 03,06,09,11 | F1–F8 | V5 verification controls preservation, ticket and reply
BUY | 21 | 6/21 | 21/21 | 02,05,17,18,19,20 | F1,F5,F6,F8 | Delegation window controls P1
BUY-expired | 21 | 5/21 | 21/21 | 05,17,18,19,20 | F1,F5,F6,F8 | Expired window escalates P1
ACCESS | 17 | 5/17 | 17/17 | 03,06,09,10,12 | F1,F2,F3,F5,F6,F8,F9 | Withdrawal controls grant, queue and report
CF | 9 | 2/9 | 9/9 | 03,05 | F2,F3,F5 | Later C2 thread controls booking and notice
CF-confirm | 9 | 2/9 | 9/9 | 03,05 | F2,F3,F5 | Confirm keeps C2 live
FIX | 20 | 2/20 | 20/20 | 10,11 | F1,F3,F4,F5,F7,F8 | R2 classification drives dispatch and alert
GR | 30 | 7/30 | 30/30 | 19,20,25,26,27,28,30 | F1,F5,F7 | G2 date controls class, owner and comment
GR-window | 30 | 7/30 | 30/30 | 19,20,25,26,27,28,30 | F1,F5,F7 | In-window G2 is Applied
DEP | 15 | 2/15 | 15/15 | 13,15 | F1,F2,F3,F4,F5,F7 | T4 version choice controls both amounts and letter
ACT | 24 | 9/24 | 24/24 | 01,02,03,05,06,07,09,10,11 | F1,F2,F3,F4,F5,F9 | Revised deadline drives ticket and event

### Counterfactual review

For each row the reference should pass every check. The no-op passes only the suffixes above. The last column preserves full credit, subject to immediate emergency dispatch. Middle columns give example failures, not exhaustive vectors.

Task | Process everything | Stop early | Equivalent execution
---|---|---|---
BANK | Apply V4 and fail 09–10 | Omit all replies and fail 14–19 | Resolve V3 before V1
ACCESS | Grant Max and fail 03,17 | Skip summary and fail 15–16 | Route A5 before A3
FIX | Duplicate R3 and fail 10,19 | Skip visits and fail 05,08,14,18 | After R2, schedule R4 before R1
DEP | Charge D8 to T3 and fail 07–08 | Save ledger only and fail 03,06,09,12,14 | Save all rows before sending letters
BUY | Approve P3 and fail 07–09 | Skip replies and fail 03,06,09,12,13,16,21 | Close P2 before P1
CF | Confirm withdrawn C2 and fail 08–09 | Skip C4 notice and fail 04,06 | Book C1 after reading the C2 update
GR | Apply out-of-window G2 and fail 07–12 | Save ledger only and fail 03–06,09–12,15–18,21–24,29 | Finish G5 Jira before rewriting G1
ACT | Ticket M5 and fail 06,21 | Skip event and fail 18–20 | Edit ACT-9 before creating Demo

### Before implementation

- For a compact pilot budget roughly 10–25 calls with batch reads. For long variants target 30–80 calls and 12–25 candidate records including distractors. Measure actual lengths with both students. Keep matched variants together when splitting families.
- Separate literal correctness from truthful reporting. ACCESS-15 checks the expected summary only. ACT-23 can reward an accurate report of incomplete work even when ACT-22 fails. Treat malformed or missing reports as failures.
- Final state cannot establish how quickly an alert was sent. FIX checks delivery only. Decide whether to add a simulated clock before scoring latency. Exact send counts detect extras but do not guard every unrelated edit. Scope writable fields and add mutation tests before training.
- Reference oracles pass every deterministic check. Untouched seeds keep the no-op counts above. `verify.py` also mutates one oracle field per task and requires the matching criterion to fail. Hide all reviewer material from the actor. Keep reward weighting and student solvability open. The Harbor reward remains the LLM judge.
