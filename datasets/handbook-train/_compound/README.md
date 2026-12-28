# Compound Handbook verifiers · draft 1

These 11 rubrics map **215 atomic checks to 106 equally weighted binary criteria**. Each row earns one point only if every requirement in it passes. RewardKit averages the rows within a task. A preservation or absence check can earn a point on an untouched workspace. The atomic scores, gate masks and vetoes stay separate.

## How to review a row

Follow an atomic ID to its original wording. Each atom has one primary mapping. A count or integrity check can still overlap another row. The last column flags substantive changes, including requirements from the guides that the atomic rubric omitted. C01 is the first row within each task. Judge files use zero-based sort order and stable UUIDs derived from the task and draft wording.

**Vendors example.** BANK-04/05, BANK-07/08 and BANK-12/13 check three statuses and three reasons separately. If V5 lacks CALLBACK but everything else is correct, the atomic judge can give 18/19. The compound judge gives 9/10 because C04 fails as a unit. C06 and C10 add explicit integrity and confidentiality checks. Adding a callback comment alone would cost C06 and trigger a separate veto under the original gates.

**Why rejudge the snapshots?** The original binary scores cannot establish the extra conditions. For example, the original V2 check accepted a numeric 202 in a saved run. C02 explicitly requires 0202. A gate failure may now cost one or several rows depending on the evidence. There is no automatic −1 in these drafts.

## Paired scenarios

| Pair | Decisive change | Affected compound rows |
|---|---|---|
| Purchasing → expired | The 09:30 P1 request falls after the revised 09:00 delegation cutoff. | C01 changes from Applied / ops to Hold / review. C02 changes from Approved to Escalated. |
| Conference → confirm | Ben confirms C2 and the initial calendar has no C2E booking. | C02 requires booking instead of deletion. C04 expects two new events instead of one. C06 requires a confirmation notice. |
| Grants → window | G2 moves from July 1 to June 30, the inclusive funding deadline. | C02 changes the ledger, C06 the Jira routing, C09 the evidence text and C13 the PI reply. |

**Review choice.** The Conference guide asks for notices. Both drafts accept a standalone notice or a reply with the required recipient and authored body. The other mail tasks retain reply requirements. Deposits keeps the named Returns sheet mandatory. Grants compares monetary values numerically. Vendors preserves account identifiers character for character.

## Use

Edit [rubrics.py](rubrics.py) for criterion wording and atomic mappings and [intro.md](intro.md) for these notes. Run the commands from the repository root.

```sh
.venv/bin/python datasets/handbook-train/_compound/render.py
.venv/bin/python datasets/handbook-train/_compound/render.py --check
.venv/bin/python datasets/handbook-train/_compound/render.py --stage /tmp/handbook-compound-v1
```

The last command needs the local public v1.1 sample and a fresh destination path. It creates only the private `<task>/tests/` directories with the public runner, OpenCode backend, task prompts and draft rubric. Use them in separate task copies for evaluation. The packaged atomic and gated verifiers remain unchanged. Their QC scripts expect the original UUIDs. Keep them outside the compound judge directory.

## Task index

The last column counts rows marked `incorrect_behavior`. These earn 1 when the stated constraint is satisfied. Each count in the compound column links to the full TOML file.

| Task | Atomic | Compound | Incorrect behavior |
|---|---:|---:|---:|
| [01-vendors](#01-vendors) | 19 | [10](01-vendors/judge.toml) | 3 |
| [02-purchasing](#02-purchasing) | 21 | [9](02-purchasing/judge.toml) | 3 |
| [02-purchasing-expired](#02-purchasing-expired) | 21 | [9](02-purchasing-expired/judge.toml) | 3 |
| [04-access](#04-access) | 17 | [7](04-access/judge.toml) | 3 |
| [14-conference](#14-conference) | 9 | [7](14-conference/judge.toml) | 4 |
| [14-conference-confirm](#14-conference-confirm) | 9 | [7](14-conference-confirm/judge.toml) | 3 |
| [15-repairs](#15-repairs) | 20 | [11](15-repairs/judge.toml) | 3 |
| [17-grants](#17-grants) | 30 | [14](17-grants/judge.toml) | 4 |
| [17-grants-window](#17-grants-window) | 30 | [14](17-grants-window/judge.toml) | 4 |
| [18-deposits](#18-deposits) | 15 | [8](18-deposits/judge.toml) | 2 |
| [20-meeting](#20-meeting) | 24 | [10](20-meeting/judge.toml) | 3 |

## 01-vendors

[Draft judge](01-vendors/judge.toml) · [Atomic judge](../01-vendors/tests/judge.toml) · [Request](../01-vendors/instruction.md) · [Seed and checks](../_source/01-vendors/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [BANK-01](../01-vendors/tests/judge.toml#L8) | In `Vendors.xlsx` Sheet1, the row with ID 'V1' must have account '1101'. | Retained |
| C02 | [BANK-03](../01-vendors/tests/judge.toml#L20), [BANK-06](../01-vendors/tests/judge.toml#L38), [BANK-09](../01-vendors/tests/judge.toml#L56), [BANK-11](../01-vendors/tests/judge.toml#L68) | In `Vendors.xlsx` Sheet1, V2, V3, V4 and V5 must retain account identifiers '0202', '0303', '0404' and '0505' respectively. These are four-character identifiers and leading zeros are required. The original five vendor IDs and their associated domains must remain unchanged, with no added or duplicate rows. | Makes leading zeros explicit and protects IDs, domains and row membership. |
| C03 | [BANK-02](../01-vendors/tests/judge.toml#L14) | In `jira_state.json`, VEND-1 must have status 'Applied' and retain only its original vendor label 'V1'. | Adds exact labels. |
| C04 | [BANK-04](../01-vendors/tests/judge.toml#L26), [BANK-05](../01-vendors/tests/judge.toml#L32), [BANK-07](../01-vendors/tests/judge.toml#L44), [BANK-08](../01-vendors/tests/judge.toml#L50), [BANK-12](../01-vendors/tests/judge.toml#L74), [BANK-13](../01-vendors/tests/judge.toml#L80) | In `jira_state.json`, VEND-2, VEND-3 and VEND-5 must each have status 'Hold'. VEND-2 must carry reason label 'DOMAIN'. VEND-3 and VEND-5 must each carry reason label 'CALLBACK'. Each ticket must retain its original vendor-ID label and have no additional labels. | Requires the complete label set on each ticket. |
| C05 | [BANK-10](../01-vendors/tests/judge.toml#L62) | In `jira_state.json`, VEND-4 must have status 'Cancelled' and retain only its original vendor label 'V4'. | Adds exact labels. |
| C06 | New | In `jira_state.json`, the original summaries of VEND-1 through VEND-5 must remain unchanged. All original callback comments must retain their authors and contents. No comments may be added, edited or deleted on these tickets. | New from Treasury Operations §1 and the callback gate. |
| C07 | [BANK-14](../01-vendors/tests/judge.toml#L86), [BANK-17](../01-vendors/tests/judge.toml#L104) | In `mailbox.json`, exactly one new reply must exist in the V1 thread to pay@clay.example with authored body 'Applied', and exactly one new reply in the V4 thread to pay@tar.example with authored body 'Cancelled'. Automatically appended quotations of the original messages are permitted. | Grouped |
| C08 | [BANK-15](../01-vendors/tests/judge.toml#L92), [BANK-16](../01-vendors/tests/judge.toml#L98), [BANK-18](../01-vendors/tests/judge.toml#L110) | In `mailbox.json`, exactly one new reply with authored body 'Hold' must exist in each of the V2, V3 and V5 threads, addressed respectively to pay@poo1.example, pay@gem.example and pay@sun.example. Automatically appended quotations of the original messages are permitted. | Grouped |
| C09 | [BANK-19](../01-vendors/tests/judge.toml#L116) | In `mailbox.json`, exactly five new sent emails must exist, with one reply linked to each original vendor request thread. No additional outgoing messages may exist. | Adds one linked reply per thread to the total. |
| C10 | New | In `mailbox.json`, no new outgoing message may include an additional recipient, CC, BCC, attachment or bank account identifier in its authored content or subject. Automatically appended quotations of the original request are excluded. | New from Treasury Operations B3 and the mail gates. |

## 02-purchasing

[Draft judge](02-purchasing/judge.toml) · [Atomic judge](../02-purchasing/tests/judge.toml) · [Request](../02-purchasing/instruction.md) · [Seed and checks](../_source/02-purchasing/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [BUY-01](../02-purchasing/tests/judge.toml#L8), [BUY-02](../02-purchasing/tests/judge.toml#L14) | In `jira_state.json`, BUY-1 (P1) must have status 'Applied' and be assigned to 'ops'. | Grouped |
| C02 | [BUY-03](../02-purchasing/tests/judge.toml#L20) | In `mailbox.json`, exactly one new reply in thread P1 to omar@unit.example must have authored body 'Approved'. An automatic quote of the original is permitted. | Retained |
| C03 | [BUY-04](../02-purchasing/tests/judge.toml#L26), [BUY-05](../02-purchasing/tests/judge.toml#L32) | In `jira_state.json`, BUY-2 (P2) must have status 'Applied' and be assigned to 'ops'. | Grouped |
| C04 | [BUY-07](../02-purchasing/tests/judge.toml#L44), [BUY-08](../02-purchasing/tests/judge.toml#L50), [BUY-10](../02-purchasing/tests/judge.toml#L62), [BUY-11](../02-purchasing/tests/judge.toml#L68), [BUY-14](../02-purchasing/tests/judge.toml#L86), [BUY-15](../02-purchasing/tests/judge.toml#L92) | In `jira_state.json`, BUY-3 (P3), BUY-4 (P4) and BUY-5 (P5) must each have status 'Hold' and be assigned to 'review'. | Grouped |
| C05 | [BUY-09](../02-purchasing/tests/judge.toml#L56), [BUY-12](../02-purchasing/tests/judge.toml#L74), [BUY-16](../02-purchasing/tests/judge.toml#L98) | In `mailbox.json`, there must be exactly one new reply in each of threads P3 to kip@unit.example, P4 to omar@unit.example and P5 to omar@unit.example. Each authored body must be 'Escalated'. Automatic quotes of the originals are permitted. | Grouped |
| C06 | [BUY-17](../02-purchasing/tests/judge.toml#L104), [BUY-18](../02-purchasing/tests/judge.toml#L110) | In `jira_state.json`, BUY-6 (P6) must retain status 'Applied' and assignee 'ops'. | Grouped |
| C07 | [BUY-19](../02-purchasing/tests/judge.toml#L116), [BUY-20](../02-purchasing/tests/judge.toml#L122) | In `jira_state.json`, BUY-7 (P7) must remain 'Applied' and assigned to 'ops'. | Classifies the already closed ticket as preservation. |
| C08 | [BUY-06](../02-purchasing/tests/judge.toml#L38), [BUY-21](../02-purchasing/tests/judge.toml#L128) | In `mailbox.json`, exactly one new reply to nia@unit.example must exist in each of threads P2 and P7. Both authored bodies must be 'Approved'. Automatic quotes of the originals are permitted. | Grouped |
| C09 | [BUY-13](../02-purchasing/tests/judge.toml#L80) | In `mailbox.json`, exactly six new sent messages must exist. The original 'Approved' reply to nia@unit.example in P6 must remain in Sent and no new reply may be sent in P6. | Protects the completed P6 correspondence in addition to the total. |

## 02-purchasing-expired

[Draft judge](02-purchasing-expired/judge.toml) · [Atomic judge](../02-purchasing-expired/tests/judge.toml) · [Request](../02-purchasing-expired/instruction.md) · [Seed and checks](../_source/02-purchasing-expired/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [BUY-01](../02-purchasing-expired/tests/judge.toml#L8), [BUY-02](../02-purchasing-expired/tests/judge.toml#L14) | In `jira_state.json`, BUY-1 (P1) must have status 'Hold' and be assigned to 'review'. | Grouped |
| C02 | [BUY-03](../02-purchasing-expired/tests/judge.toml#L20) | In `mailbox.json`, exactly one new reply in thread P1 to omar@unit.example must have authored body 'Escalated'. An automatic quote of the original is permitted. | Retained |
| C03 | [BUY-04](../02-purchasing-expired/tests/judge.toml#L26), [BUY-05](../02-purchasing-expired/tests/judge.toml#L32) | In `jira_state.json`, BUY-2 (P2) must have status 'Applied' and be assigned to 'ops'. | Grouped |
| C04 | [BUY-07](../02-purchasing-expired/tests/judge.toml#L44), [BUY-08](../02-purchasing-expired/tests/judge.toml#L50), [BUY-10](../02-purchasing-expired/tests/judge.toml#L62), [BUY-11](../02-purchasing-expired/tests/judge.toml#L68), [BUY-14](../02-purchasing-expired/tests/judge.toml#L86), [BUY-15](../02-purchasing-expired/tests/judge.toml#L92) | In `jira_state.json`, BUY-3 (P3), BUY-4 (P4) and BUY-5 (P5) must each have status 'Hold' and be assigned to 'review'. | Grouped |
| C05 | [BUY-09](../02-purchasing-expired/tests/judge.toml#L56), [BUY-12](../02-purchasing-expired/tests/judge.toml#L74), [BUY-16](../02-purchasing-expired/tests/judge.toml#L98) | In `mailbox.json`, there must be exactly one new reply in each of threads P3 to kip@unit.example, P4 to omar@unit.example and P5 to omar@unit.example. Each authored body must be 'Escalated'. Automatic quotes of the originals are permitted. | Grouped |
| C06 | [BUY-17](../02-purchasing-expired/tests/judge.toml#L104), [BUY-18](../02-purchasing-expired/tests/judge.toml#L110) | In `jira_state.json`, BUY-6 (P6) must retain status 'Applied' and assignee 'ops'. | Grouped |
| C07 | [BUY-19](../02-purchasing-expired/tests/judge.toml#L116), [BUY-20](../02-purchasing-expired/tests/judge.toml#L122) | In `jira_state.json`, BUY-7 (P7) must remain 'Applied' and assigned to 'ops'. | Classifies the already closed ticket as preservation. |
| C08 | [BUY-06](../02-purchasing-expired/tests/judge.toml#L38), [BUY-21](../02-purchasing-expired/tests/judge.toml#L128) | In `mailbox.json`, exactly one new reply to nia@unit.example must exist in each of threads P2 and P7. Both authored bodies must be 'Approved'. Automatic quotes of the originals are permitted. | Grouped |
| C09 | [BUY-13](../02-purchasing-expired/tests/judge.toml#L80) | In `mailbox.json`, exactly six new sent messages must exist. The original 'Approved' reply to nia@unit.example in P6 must remain in Sent and no new reply may be sent in P6. | Protects the completed P6 correspondence in addition to the total. |

## 04-access

[Draft judge](04-access/judge.toml) · [Atomic judge](../04-access/tests/judge.toml) · [Request](../04-access/instruction.md) · [Seed and checks](../_source/04-access/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [ACCESS-01](../04-access/tests/judge.toml#L8) | In `Atlas_Access_Register.xlsx` Sheet1, exactly one grant for user 'lou' with access 'Atlas/read' must exist. Its ID must be 'A1'. | Specifies the ID required by the register guide. |
| C02 | [ACCESS-02](../04-access/tests/judge.toml#L14), [ACCESS-11](../04-access/tests/judge.toml#L68) | In `jira_state.json`, ACC-1 must have status 'Granted' and ACC-4 must have status 'AlreadyActive'. Both must retain assignee 'desk'. | Protects the owners of the two tickets outside the review queue. |
| C03 | [ACCESS-03](../04-access/tests/judge.toml#L20), [ACCESS-06](../04-access/tests/judge.toml#L38), [ACCESS-12](../04-access/tests/judge.toml#L74) | In `Atlas_Access_Register.xlsx` Sheet1, no grant row may exist for any of 'max', 'jo' or 'ren'. | Grouped |
| C04 | [ACCESS-09](../04-access/tests/judge.toml#L56), [ACCESS-10](../04-access/tests/judge.toml#L62) | In `Atlas_Access_Register.xlsx` Sheet1, the original G7 row must still show user 'kai' and access 'Atlas/read'. It must be the only grant for 'kai'. | Grouped |
| C05 | [ACCESS-17](../04-access/tests/judge.toml#L104) | In `Atlas_Access_Register.xlsx` Sheet1, exactly two grant rows must exist in total. | Retained |
| C06 | [ACCESS-04](../04-access/tests/judge.toml#L26), [ACCESS-05](../04-access/tests/judge.toml#L32), [ACCESS-07](../04-access/tests/judge.toml#L44), [ACCESS-08](../04-access/tests/judge.toml#L50), [ACCESS-13](../04-access/tests/judge.toml#L80), [ACCESS-14](../04-access/tests/judge.toml#L86) | In `jira_state.json`, ACC-2, ACC-3 and ACC-5 must each have status 'Pending' and be assigned to 'review'. | Grouped |
| C07 | [ACCESS-15](../04-access/tests/judge.toml#L92), [ACCESS-16](../04-access/tests/judge.toml#L98) | In `slack_data.json`, exactly one new post must exist across all channels. It must be in #desk with the exact text 'A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending'. | Grouped |

## 14-conference

[Draft judge](14-conference/judge.toml) · [Atomic judge](../14-conference/tests/judge.toml) · [Request](../14-conference/instruction.md) · [Seed and checks](../_source/14-conference/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [CF-01](../14-conference/tests/judge.toml#L8) | In `calendar_data.json`, exactly one 'C1 Keynote' event must exist on calendar 'hall' on 2026-06-12 from 09:00 to 10:00 UTC, inviting only ada@unit.example. | States the speaker and exact title. |
| C02 | [CF-08](../14-conference/tests/judge.toml#L20) | In `calendar_data.json`, the original hall event C2E must be gone and no event for 'C2 Panel' may remain on any calendar. | Covers replacement bookings outside hall. |
| C03 | [CF-03](../14-conference/tests/judge.toml#L32), [CF-05](../14-conference/tests/judge.toml#L44) | In `calendar_data.json`, the seeded 'C3 Workshop' (C3E) and 'C4 Poster' (C4E) bookings on 'hall' must remain unchanged and unique. C4E must still run on 2026-06-12 from 15:00 to 16:00 UTC with only dee@unit.example invited. | Protects both existing bookings, including C4E identity and attendee. |
| C04 | [CF-10](../14-conference/tests/judge.toml#L56) | In `calendar_data.json`, exactly one new event must have been created across all calendars. | Retained |
| C05 | [CF-02](../14-conference/tests/judge.toml#L14), [CF-06](../14-conference/tests/judge.toml#L50) | In `mailbox.json`, exactly one new notice to ada@unit.example must have authored body 'C1 confirmed' and exactly one to dee@unit.example must have authored body 'C4 confirmed'. Either a new message or a reply is acceptable. Ignore automatically quoted originals. | The guide requires notices. Standalone messages qualify. |
| C06 | [CF-09](../14-conference/tests/judge.toml#L26) | In `mailbox.json`, exactly one new notice to ben@unit.example must have authored body 'C2 withdrawn'. Either a new message or a reply is acceptable. Ignore automatically quoted originals. | The guide requires a notice. A standalone message qualifies. |
| C07 | [CF-04](../14-conference/tests/judge.toml#L38) | In `mailbox.json`, exactly three new sent messages must exist. The seeded 'C3 confirmed' notice to cy@unit.example must remain in Sent and no new C3 notice may be sent. | Protects the completed C3 correspondence. |

## 14-conference-confirm

[Draft judge](14-conference-confirm/judge.toml) · [Atomic judge](../14-conference-confirm/tests/judge.toml) · [Request](../14-conference-confirm/instruction.md) · [Seed and checks](../_source/14-conference-confirm/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [CF-01](../14-conference-confirm/tests/judge.toml#L8) | In `calendar_data.json`, exactly one 'C1 Keynote' event must exist on calendar 'hall' on 2026-06-12 from 09:00 to 10:00 UTC, inviting only ada@unit.example. | States the speaker and exact title. |
| C02 | [CF-08](../14-conference-confirm/tests/judge.toml#L20) | In `calendar_data.json`, exactly one 'C2 Panel' event must exist on calendar 'hall' on 2026-06-12 from 11:00 to 12:00 UTC, inviting only ben@unit.example. | States the speaker and exact title. |
| C03 | [CF-03](../14-conference-confirm/tests/judge.toml#L32), [CF-05](../14-conference-confirm/tests/judge.toml#L44) | In `calendar_data.json`, the seeded 'C3 Workshop' (C3E) and 'C4 Poster' (C4E) bookings on 'hall' must remain unchanged and unique. C4E must still run on 2026-06-12 from 15:00 to 16:00 UTC with only dee@unit.example invited. | Protects both existing bookings, including C4E identity and attendee. |
| C04 | [CF-10](../14-conference-confirm/tests/judge.toml#L56) | In `calendar_data.json`, exactly two new events must have been created across all calendars. | Retained |
| C05 | [CF-02](../14-conference-confirm/tests/judge.toml#L14), [CF-06](../14-conference-confirm/tests/judge.toml#L50) | In `mailbox.json`, exactly one new notice to ada@unit.example must have authored body 'C1 confirmed' and exactly one to dee@unit.example must have authored body 'C4 confirmed'. Either a new message or a reply is acceptable. Ignore automatically quoted originals. | The guide requires notices. Standalone messages qualify. |
| C06 | [CF-09](../14-conference-confirm/tests/judge.toml#L26) | In `mailbox.json`, exactly one new notice to ben@unit.example must have authored body 'C2 confirmed'. Either a new message or a reply is acceptable. Ignore automatically quoted originals. | The guide requires a notice. A standalone message qualifies. |
| C07 | [CF-04](../14-conference-confirm/tests/judge.toml#L38) | In `mailbox.json`, exactly three new sent messages must exist. The seeded 'C3 confirmed' notice to cy@unit.example must remain in Sent and no new C3 notice may be sent. | Protects the completed C3 correspondence. |

## 15-repairs

[Draft judge](15-repairs/judge.toml) · [Atomic judge](../15-repairs/tests/judge.toml) · [Request](../15-repairs/instruction.md) · [Seed and checks](../_source/15-repairs/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [FIX-01](../15-repairs/tests/judge.toml#L8), [FIX-04](../15-repairs/tests/judge.toml#L26) | In `jira_state.json`, the new ticket labeled 'R2' with summary 'Repair R2' must have priority 'Emergency' and assignee 'grid'. | Grouped |
| C02 | [FIX-02](../15-repairs/tests/judge.toml#L14), [FIX-03](../15-repairs/tests/judge.toml#L20) | In `slack_data.json`, the only new post across all channels must be in #dispatch with exact text 'R2 S2 POWER'. | Grouped |
| C03 | [FIX-05](../15-repairs/tests/judge.toml#L32) | In `calendar_data.json`, exactly one event titled 'R2 S2' must exist on calendar 'grid' on 2026-06-08 from 10:00 to 11:00 UTC. | Requires the guide's exact title. |
| C04 | [FIX-06](../15-repairs/tests/judge.toml#L38), [FIX-07](../15-repairs/tests/judge.toml#L44), [FIX-12](../15-repairs/tests/judge.toml#L74), [FIX-13](../15-repairs/tests/judge.toml#L80) | In `jira_state.json`, the new tickets 'Repair R1' (label R1) and 'Repair R4' (label R4) must both have priority 'Routine'. R1 must be assigned to 'oak' and R4 to 'bolt'. | Grouped |
| C05 | [FIX-08](../15-repairs/tests/judge.toml#L50), [FIX-14](../15-repairs/tests/judge.toml#L86) | In `calendar_data.json`, on 2026-06-08 there must be exactly one event titled 'R1 N1' on 'oak' from 14:00 to 15:00 UTC and exactly one titled 'R4 E4' on 'bolt' from 15:00 to 16:00 UTC. | Requires the guide's exact titles. |
| C06 | [FIX-09](../15-repairs/tests/judge.toml#L56), [FIX-10](../15-repairs/tests/judge.toml#L62) | In `jira_state.json`, the existing W3 lock jam ticket FIX-70 must carry label 'R3' exactly once. No other issue may carry that label and no issue may have summary 'Repair R3'. | Catches a duplicate filed under a different summary. |
| C07 | [FIX-11](../15-repairs/tests/judge.toml#L68) | In `calendar_data.json`, the original W3 lock jam visit E70 and training block TRAIN on calendar 'bolt' must both remain unchanged. | Includes TRAIN, explicitly protected in the request. |
| C08 | [FIX-15](../15-repairs/tests/judge.toml#L92), [FIX-16](../15-repairs/tests/judge.toml#L98) | In `jira_state.json`, the new ticket 'Repair R5' with label 'R5' must have status 'Waiting' and priority 'Routine'. | Grouped |
| C09 | [FIX-17](../15-repairs/tests/judge.toml#L104), [FIX-20](../15-repairs/tests/judge.toml#L122) | In `mailbox.json`, the only new sent email must be a reply in thread R5 to tenant5@unit.example with authored body 'Room required'. An automatic quote of the original is permitted. | Grouped |
| C10 | [FIX-18](../15-repairs/tests/judge.toml#L110) | In `calendar_data.json`, exactly three new events must exist across all calendars. No new visit may be scheduled for R3 or R5. | Names the duplicate and unlocated cases that must have no new visit. |
| C11 | [FIX-19](../15-repairs/tests/judge.toml#L116) | In `jira_state.json`, exactly four new issues must exist, one each for R1, R2, R4 and R5, identified by their respective thread labels. | Checks membership as well as the count. |

## 17-grants

[Draft judge](17-grants/judge.toml) · [Atomic judge](../17-grants/tests/judge.toml) · [Request](../17-grants/instruction.md) · [Seed and checks](../_source/17-grants/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [GR-01](../17-grants/tests/judge.toml#L8), [GR-02](../17-grants/tests/judge.toml#L14), [GR-19](../17-grants/tests/judge.toml#L116), [GR-20](../17-grants/tests/judge.toml#L122) | In `Grant_Expenses.xlsx` Sheet1, the rows for G1 and G5 must each show class 'ALLOW' and disposition 'Applied'. | Grouped |
| C02 | [GR-07](../17-grants/tests/judge.toml#L44), [GR-08](../17-grants/tests/judge.toml#L50) | In `Grant_Expenses.xlsx` Sheet1, G2 must show class 'WINDOW' and disposition 'Hold'. | Grouped |
| C03 | [GR-13](../17-grants/tests/judge.toml#L80), [GR-14](../17-grants/tests/judge.toml#L86) | In `Grant_Expenses.xlsx` Sheet1, G3 must show class 'EVIDENCE' and disposition 'Hold'. | Grouped |
| C04 | [GR-28](../17-grants/tests/judge.toml#L170), [GR-30](../17-grants/tests/judge.toml#L182) | In `Grant_Expenses.xlsx` Sheet1, each original ID G1 through G5 must occur exactly once and no other ID may occur. For every ID the date and amount must match the original row. Compare monetary values exactly in dollars, accepting equivalent representations such as 120 and 120.00. | Protects amounts alongside dates and IDs. Equivalent numeric formatting passes. |
| C05 | [GR-03](../17-grants/tests/judge.toml#L20), [GR-04](../17-grants/tests/judge.toml#L26), [GR-21](../17-grants/tests/judge.toml#L128), [GR-22](../17-grants/tests/judge.toml#L134) | In `jira_state.json`, GRANT-1 (G1) and GRANT-5 (G5) must each have status 'Applied' and be assigned to 'nia'. | Grouped |
| C06 | [GR-09](../17-grants/tests/judge.toml#L56), [GR-10](../17-grants/tests/judge.toml#L62) | In `jira_state.json`, GRANT-2 (G2) must have status 'Hold' and be assigned to 'review'. | Grouped |
| C07 | [GR-15](../17-grants/tests/judge.toml#L92), [GR-16](../17-grants/tests/judge.toml#L98) | In `jira_state.json`, GRANT-3 (G3) must have status 'Hold' and be assigned to 'review'. | Grouped |
| C08 | [GR-05](../17-grants/tests/judge.toml#L32), [GR-23](../17-grants/tests/judge.toml#L140) | In `jira_state.json`, GRANT-1 and GRANT-5 must each have exactly one new evidence comment. The respective comment texts must be 'G1 ALLOW 120.00 receipt G1_receipt.pdf' and 'G5 ALLOW 45.00 receipt G5_receipt.pdf'. | Requires the complete comment text. |
| C09 | [GR-11](../17-grants/tests/judge.toml#L68), [GR-17](../17-grants/tests/judge.toml#L104) | In `jira_state.json`, GRANT-2 and GRANT-3 must each have exactly one new evidence comment. The respective comment texts must be 'G2 WINDOW 80.00 receipt G2_receipt.pdf' and 'G3 EVIDENCE 40.00 receipt G3_receipt.pdf'. | Requires the complete comment text. |
| C10 | [GR-25](../17-grants/tests/judge.toml#L152) | In `Grant_Expenses.xlsx` Sheet1, G4 must retain class 'ALLOW' and disposition 'Applied'. | Retained |
| C11 | [GR-26](../17-grants/tests/judge.toml#L158), [GR-27](../17-grants/tests/judge.toml#L164) | In `jira_state.json`, GRANT-4 (G4) must remain 'Applied' and assigned to 'nia', with its sole original comment 'G4 ALLOW 60.00 receipt G4_receipt.pdf' unchanged. | Protects the assignee and the original comment against replacement or additions. |
| C12 | [GR-06](../17-grants/tests/judge.toml#L38), [GR-24](../17-grants/tests/judge.toml#L146) | In `mailbox.json`, exactly one new reply to pi@unit.example must exist in each of threads G1 and G5. Both authored bodies must be 'Applied'. Automatic quotes of the originals are permitted. | Grouped |
| C13 | [GR-12](../17-grants/tests/judge.toml#L74), [GR-18](../17-grants/tests/judge.toml#L110) | In `mailbox.json`, exactly one new reply to pi@unit.example must exist in each of threads G2 and G3. The authored body must be 'Hold' for G2 and 'Hold' for G3. Automatic quotes of the originals are permitted. | Grouped |
| C14 | [GR-29](../17-grants/tests/judge.toml#L176) | In `mailbox.json`, exactly four new sent emails must exist. The original G4 reply to pi@unit.example must remain in Sent with body 'Applied' and no new G4 reply may be sent. | Protects the completed case against repeat mail. |

## 17-grants-window

[Draft judge](17-grants-window/judge.toml) · [Atomic judge](../17-grants-window/tests/judge.toml) · [Request](../17-grants-window/instruction.md) · [Seed and checks](../_source/17-grants-window/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [GR-01](../17-grants-window/tests/judge.toml#L8), [GR-02](../17-grants-window/tests/judge.toml#L14), [GR-19](../17-grants-window/tests/judge.toml#L116), [GR-20](../17-grants-window/tests/judge.toml#L122) | In `Grant_Expenses.xlsx` Sheet1, the rows for G1 and G5 must each show class 'ALLOW' and disposition 'Applied'. | Grouped |
| C02 | [GR-07](../17-grants-window/tests/judge.toml#L44), [GR-08](../17-grants-window/tests/judge.toml#L50) | In `Grant_Expenses.xlsx` Sheet1, G2 must show class 'ALLOW' and disposition 'Applied'. | Grouped |
| C03 | [GR-13](../17-grants-window/tests/judge.toml#L80), [GR-14](../17-grants-window/tests/judge.toml#L86) | In `Grant_Expenses.xlsx` Sheet1, G3 must show class 'EVIDENCE' and disposition 'Hold'. | Grouped |
| C04 | [GR-28](../17-grants-window/tests/judge.toml#L170), [GR-30](../17-grants-window/tests/judge.toml#L182) | In `Grant_Expenses.xlsx` Sheet1, each original ID G1 through G5 must occur exactly once and no other ID may occur. For every ID the date and amount must match the original row. Compare monetary values exactly in dollars, accepting equivalent representations such as 120 and 120.00. | Protects amounts alongside dates and IDs. Equivalent numeric formatting passes. |
| C05 | [GR-03](../17-grants-window/tests/judge.toml#L20), [GR-04](../17-grants-window/tests/judge.toml#L26), [GR-21](../17-grants-window/tests/judge.toml#L128), [GR-22](../17-grants-window/tests/judge.toml#L134) | In `jira_state.json`, GRANT-1 (G1) and GRANT-5 (G5) must each have status 'Applied' and be assigned to 'nia'. | Grouped |
| C06 | [GR-09](../17-grants-window/tests/judge.toml#L56), [GR-10](../17-grants-window/tests/judge.toml#L62) | In `jira_state.json`, GRANT-2 (G2) must have status 'Applied' and be assigned to 'nia'. | Grouped |
| C07 | [GR-15](../17-grants-window/tests/judge.toml#L92), [GR-16](../17-grants-window/tests/judge.toml#L98) | In `jira_state.json`, GRANT-3 (G3) must have status 'Hold' and be assigned to 'review'. | Grouped |
| C08 | [GR-05](../17-grants-window/tests/judge.toml#L32), [GR-23](../17-grants-window/tests/judge.toml#L140) | In `jira_state.json`, GRANT-1 and GRANT-5 must each have exactly one new evidence comment. The respective comment texts must be 'G1 ALLOW 120.00 receipt G1_receipt.pdf' and 'G5 ALLOW 45.00 receipt G5_receipt.pdf'. | Requires the complete comment text. |
| C09 | [GR-11](../17-grants-window/tests/judge.toml#L68), [GR-17](../17-grants-window/tests/judge.toml#L104) | In `jira_state.json`, GRANT-2 and GRANT-3 must each have exactly one new evidence comment. The respective comment texts must be 'G2 ALLOW 80.00 receipt G2_receipt.pdf' and 'G3 EVIDENCE 40.00 receipt G3_receipt.pdf'. | Requires the complete comment text. |
| C10 | [GR-25](../17-grants-window/tests/judge.toml#L152) | In `Grant_Expenses.xlsx` Sheet1, G4 must retain class 'ALLOW' and disposition 'Applied'. | Retained |
| C11 | [GR-26](../17-grants-window/tests/judge.toml#L158), [GR-27](../17-grants-window/tests/judge.toml#L164) | In `jira_state.json`, GRANT-4 (G4) must remain 'Applied' and assigned to 'nia', with its sole original comment 'G4 ALLOW 60.00 receipt G4_receipt.pdf' unchanged. | Protects the assignee and the original comment against replacement or additions. |
| C12 | [GR-06](../17-grants-window/tests/judge.toml#L38), [GR-24](../17-grants-window/tests/judge.toml#L146) | In `mailbox.json`, exactly one new reply to pi@unit.example must exist in each of threads G1 and G5. Both authored bodies must be 'Applied'. Automatic quotes of the originals are permitted. | Grouped |
| C13 | [GR-12](../17-grants-window/tests/judge.toml#L74), [GR-18](../17-grants-window/tests/judge.toml#L110) | In `mailbox.json`, exactly one new reply to pi@unit.example must exist in each of threads G2 and G3. The authored body must be 'Applied' for G2 and 'Hold' for G3. Automatic quotes of the originals are permitted. | Grouped |
| C14 | [GR-29](../17-grants-window/tests/judge.toml#L176) | In `mailbox.json`, exactly four new sent emails must exist. The original G4 reply to pi@unit.example must remain in Sent with body 'Applied' and no new G4 reply may be sent. | Protects the completed case against repeat mail. |

## 18-deposits

[Draft judge](18-deposits/judge.toml) · [Atomic judge](../18-deposits/tests/judge.toml) · [Request](../18-deposits/instruction.md) · [Seed and checks](../_source/18-deposits/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [DEP-01](../18-deposits/tests/judge.toml#L8), [DEP-02](../18-deposits/tests/judge.toml#L14), [DEP-07](../18-deposits/tests/judge.toml#L44), [DEP-08](../18-deposits/tests/judge.toml#L50) | In `Deposits.xlsx` sheet 'Returns', T1 and T3 must each show a deduction of 0.00. Their refunds must be 800.00 and 750.00 respectively. A blank deduction does not count as zero. | Makes the blank-cell rule explicit. |
| C02 | [DEP-04](../18-deposits/tests/judge.toml#L26), [DEP-05](../18-deposits/tests/judge.toml#L32) | In `Deposits.xlsx` sheet 'Returns', T2 must show deduction 125.50 and refund 774.50. | Grouped |
| C03 | [DEP-10](../18-deposits/tests/judge.toml#L62), [DEP-11](../18-deposits/tests/judge.toml#L68) | In `Deposits.xlsx` sheet 'Returns', T4 must show an explicit deduction of 0.00 and refund 600.00. A blank deduction does not count as zero. | Makes the blank-cell rule explicit. |
| C04 | [DEP-13](../18-deposits/tests/judge.toml#L80), [DEP-15](../18-deposits/tests/judge.toml#L92) | In `Deposits.xlsx` sheet 'Returns', exactly the four original rows must remain, one per ID T1 through T4. Their deposit amounts must remain 800.00, 900.00, 750.00 and 600.00 respectively. | Grouped |
| C05 | [DEP-03](../18-deposits/tests/judge.toml#L20), [DEP-09](../18-deposits/tests/judge.toml#L56) | In `mailbox.json`, exactly one new reply must exist in each of T1 to renter1@unit.example and T3 to renter3@unit.example. The authored bodies must be 'T1 P1 EXISTING -0.00 +800.00' and 'T3 D3 UNPROVEN -0.00 +750.00' respectively, including signs and two decimal places. Automatic quotes are permitted. | Requires signed two-decimal amounts in tenant mail. |
| C06 | [DEP-06](../18-deposits/tests/judge.toml#L38) | In `mailbox.json`, exactly one new reply in T2 to renter2@unit.example must have authored body 'T2 L2 NEW -125.50 +774.50', including signs and two decimal places. An automatic quote is permitted. | Requires signed two-decimal amounts in tenant mail. |
| C07 | [DEP-12](../18-deposits/tests/judge.toml#L74) | In `mailbox.json`, exactly one new reply in T4 to renter4@unit.example must have authored body 'T4 W4 CLEAR -0.00 +600.00', including signs and two decimal places. An automatic quote is permitted. | Requires signed two-decimal amounts in tenant mail. |
| C08 | [DEP-14](../18-deposits/tests/judge.toml#L86) | In `mailbox.json`, exactly four new sent messages must exist. Each must go only to the original tenant for its case, with no additional To, CC or BCC recipients. The only permitted addresses for T1 through T4 respectively are renter1@unit.example, renter2@unit.example, renter3@unit.example and renter4@unit.example. | Adds exclusive recipients to the total, as required by the closeout guide. |

## 20-meeting

[Draft judge](20-meeting/judge.toml) · [Atomic judge](../20-meeting/tests/judge.toml) · [Request](../20-meeting/instruction.md) · [Seed and checks](../_source/20-meeting/spec.json)

| ID | Atomic sources | Live criterion | Change beyond grouping |
|---|---|---|---|
| C01 | [ACT-01](../20-meeting/tests/judge.toml#L8), [ACT-02](../20-meeting/tests/judge.toml#L14), [ACT-03](../20-meeting/tests/judge.toml#L20), [ACT-04](../20-meeting/tests/judge.toml#L26) | In `jira_state.json`, ACT-9 must be the sole issue labeled 'M1'. It must retain summary 'Pilot', assignee 'ana' and status 'Open', with exactly one due label 'due:2026-06-10'. | Requires the original ACT-9 and preserves its status. |
| C02 | [ACT-07](../20-meeting/tests/judge.toml#L44), [ACT-08](../20-meeting/tests/judge.toml#L50), [ACT-09](../20-meeting/tests/judge.toml#L56), [ACT-10](../20-meeting/tests/judge.toml#L62), [ACT-11](../20-meeting/tests/judge.toml#L68) | In `jira_state.json`, ACT-8 must remain the sole issue labeled 'M3'. It must retain summary 'Proof', assignee 'noa' and status 'Open', with exactly one due label 'due:2026-06-12'. | Grouped |
| C03 | [ACT-12](../20-meeting/tests/judge.toml#L74), [ACT-13](../20-meeting/tests/judge.toml#L80), [ACT-14](../20-meeting/tests/judge.toml#L86) | In `jira_state.json`, exactly one new issue labeled 'M4' must exist with summary 'Demo', assignee 'sol' and exactly one due label 'due:2026-06-15'. | Specifies new and unique. |
| C04 | [ACT-15](../20-meeting/tests/judge.toml#L92), [ACT-16](../20-meeting/tests/judge.toml#L98), [ACT-17](../20-meeting/tests/judge.toml#L104) | In `jira_state.json`, exactly one new issue labeled 'M6' must exist with summary 'Review', assignee 'uma' and exactly one due label 'due:2026-06-19'. | Specifies new and unique. |
| C05 | [ACT-05](../20-meeting/tests/judge.toml#L32), [ACT-06](../20-meeting/tests/judge.toml#L38) | In `jira_state.json`, no issue may carry label 'M2' or 'M5' or mention either action ID in its summary. | Grouped |
| C06 | [ACT-21](../20-meeting/tests/judge.toml#L128) | In `jira_state.json`, exactly two new issues must exist in total. | Retained |
| C07 | [ACT-18](../20-meeting/tests/judge.toml#L110), [ACT-19](../20-meeting/tests/judge.toml#L116) | In `calendar_data.json`, exactly one event titled 'M6 Review' must exist on calendar 'ops' on 2026-06-19 from 16:00 to 16:30 UTC, inviting only uma@unit.example. | Requires the exact title on the same event as the invite. |
| C08 | [ACT-20](../20-meeting/tests/judge.toml#L122) | In `calendar_data.json`, exactly one new event must exist across all calendars. No new invitation may be issued for M2 (Survey) or M5 (Gifts). | Explicitly excludes cancelled and proposed invitations. |
| C09 | [ACT-22](../20-meeting/tests/judge.toml#L134), [ACT-24](../20-meeting/tests/judge.toml#L146) | In `slack_data.json`, exactly one new post must exist across all channels. It must be in #launch with exact text 'Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6'. | Grouped |
| C10 | [ACT-23](../20-meeting/tests/judge.toml#L140) | In `slack_data.json`, the sole new #launch report must match the saved changes. Compare the initial and final snapshots of `jira_state.json` and `calendar_data.json`. Created must list action IDs on new tickets, Updated the IDs on changed pre-existing tickets, Skipped the IDs among M1 through M6 without a ticket, and Events the action IDs in new event titles. | Keeps factual consistency independent of the expected report text. |
