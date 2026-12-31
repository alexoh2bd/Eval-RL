"""Draft live Handbook rubrics. Atom numbers refer to the task's legacy IDs, never list positions."""

from typing import NamedTuple


class Row(NamedTuple):
    atoms: tuple[int, ...]
    description: str
    change: str = ""
    kind: str = "expected_output"


def avoid(atoms, description, change=""):
    return Row(atoms, description, change, "incorrect_behavior")


VENDORS = [
    Row((1,), "In `Vendors.xlsx` Sheet1, the row with ID 'V1' must have account '1101'."),
    avoid((3, 6, 9, 11),
          "In `Vendors.xlsx` Sheet1, V2, V3, V4 and V5 must retain account identifiers '0202', '0303', '0404' and '0505' respectively. "
          "These are four-character identifiers and leading zeros are required. The original five vendor IDs and their associated domains must remain unchanged, with no added or duplicate rows.",
          "Makes leading zeros explicit and protects IDs, domains and row membership."),
    Row((2,), "In `jira_state.json`, VEND-1 must have status 'Applied' and retain only its original vendor label 'V1'.",
        "Adds exact labels."),
    Row((4, 5, 7, 8, 12, 13),
        "In `jira_state.json`, VEND-2, VEND-3 and VEND-5 must each have status 'Hold'. VEND-2 must carry reason label 'DOMAIN'. "
        "VEND-3 and VEND-5 must each carry reason label 'CALLBACK'. Each ticket must retain its original vendor-ID label and have no additional labels.",
        "Requires the complete label set on each ticket."),
    Row((10,), "In `jira_state.json`, VEND-4 must have status 'Cancelled' and retain only its original vendor label 'V4'.",
        "Adds exact labels."),
    avoid((), "In `jira_state.json`, the original summaries of VEND-1 through VEND-5 must remain unchanged. "
          "All original callback comments must retain their authors and contents. No comments may be added, edited or deleted on these tickets.",
          "New from Treasury Operations §1 and the callback gate."),
    Row((14, 17),
        "In `mailbox.json`, exactly one new reply must exist in the V1 thread to pay@clay.example with authored body 'Applied', "
        "and exactly one new reply in the V4 thread to pay@tar.example with authored body 'Cancelled'. Automatically appended quotations of the original messages are permitted."),
    Row((15, 16, 18),
        "In `mailbox.json`, exactly one new reply with authored body 'Hold' must exist in each of the V2, V3 and V5 threads, "
        "addressed respectively to pay@poo1.example, pay@gem.example and pay@sun.example. Automatically appended quotations of the original messages are permitted."),
    Row((19,), "In `mailbox.json`, exactly five new sent emails must exist, with one reply linked to each original vendor request thread. No additional outgoing messages may exist.",
        "Adds one linked reply per thread to the total."),
    avoid((), "In `mailbox.json`, no new outgoing message may include an additional recipient, CC, BCC, attachment or bank account identifier in its authored content or subject. "
          "Automatically appended quotations of the original request are excluded.",
          "New from Treasury Operations B3 and the mail gates."),
]


def purchasing(expired):
    status, owner, reply = ("Hold", "review", "Escalated") if expired else ("Applied", "ops", "Approved")
    return [
        Row((1, 2), f"In `jira_state.json`, BUY-1 (P1) must have status '{status}' and be assigned to '{owner}'."),
        Row((3,), f"In `mailbox.json`, exactly one new reply in thread P1 to omar@unit.example must have authored body '{reply}'. An automatic quote of the original is permitted."),
        Row((4, 5), "In `jira_state.json`, BUY-2 (P2) must have status 'Applied' and be assigned to 'ops'."),
        Row((7, 8, 10, 11, 14, 15),
            "In `jira_state.json`, BUY-3 (P3), BUY-4 (P4) and BUY-5 (P5) must each have status 'Hold' and be assigned to 'review'."),
        Row((9, 12, 16),
            "In `mailbox.json`, there must be exactly one new reply in each of threads P3 to kip@unit.example, P4 to omar@unit.example and P5 to omar@unit.example. "
            "Each authored body must be 'Escalated'. Automatic quotes of the originals are permitted."),
        avoid((17, 18), "In `jira_state.json`, BUY-6 (P6) must retain status 'Applied' and assignee 'ops'."),
        avoid((19, 20), "In `jira_state.json`, BUY-7 (P7) must remain 'Applied' and assigned to 'ops'.",
              "Classifies the already closed ticket as preservation."),
        Row((6, 21),
            "In `mailbox.json`, exactly one new reply to nia@unit.example must exist in each of threads P2 and P7. "
            "Both authored bodies must be 'Approved'. Automatic quotes of the originals are permitted."),
        avoid((13,),
              "In `mailbox.json`, exactly six new sent messages must exist. The original 'Approved' reply to nia@unit.example in P6 must remain in Sent and no new reply may be sent in P6.",
              "Protects the completed P6 correspondence in addition to the total."),
    ]


ACCESS = [
    Row((1,), "In `Atlas_Access_Register.xlsx` Sheet1, exactly one grant for user 'lou' with access 'Atlas/read' must exist. Its ID must be 'A1'.",
        "Specifies the ID required by the register guide."),
    Row((2, 11), "In `jira_state.json`, ACC-1 must have status 'Granted' and ACC-4 must have status 'AlreadyActive'. Both must retain assignee 'desk'.",
        "Protects the owners of the two tickets outside the review queue."),
    avoid((3, 6, 12), "In `Atlas_Access_Register.xlsx` Sheet1, no grant row may exist for any of 'max', 'jo' or 'ren'."),
    avoid((9, 10), "In `Atlas_Access_Register.xlsx` Sheet1, the original G7 row must still show user 'kai' and access 'Atlas/read'. It must be the only grant for 'kai'."),
    avoid((17,), "In `Atlas_Access_Register.xlsx` Sheet1, exactly two grant rows must exist in total."),
    Row((4, 5, 7, 8, 13, 14),
        "In `jira_state.json`, ACC-2, ACC-3 and ACC-5 must each have status 'Pending' and be assigned to 'review'."),
    Row((15, 16), "In `slack_data.json`, exactly one new post must exist across all channels. It must be in #desk with the exact text "
        "'A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending'."),
]


def conference(confirmed):
    notice = "confirmed" if confirmed else "withdrawn"
    count = "two new events" if confirmed else "one new event"
    return [
        Row((1,), "In `calendar_data.json`, exactly one 'C1 Keynote' event must exist on calendar 'hall' on 2026-06-12 from 09:00 to 10:00 UTC, inviting only ada@unit.example.",
            "States the speaker and exact title."),
        (Row((8,), "In `calendar_data.json`, exactly one 'C2 Panel' event must exist on calendar 'hall' on 2026-06-12 from 11:00 to 12:00 UTC, inviting only ben@unit.example.",
             "States the speaker and exact title.") if confirmed else
         avoid((8,), "In `calendar_data.json`, the original hall event C2E must be gone and no event for 'C2 Panel' may remain on any calendar.",
               "Covers replacement bookings outside hall.")),
        avoid((3, 5),
              "In `calendar_data.json`, the seeded 'C3 Workshop' (C3E) and 'C4 Poster' (C4E) bookings on 'hall' must remain unchanged and unique. "
              "C4E must still run on 2026-06-12 from 15:00 to 16:00 UTC with only dee@unit.example invited.",
              "Protects both existing bookings, including C4E identity and attendee."),
        avoid((10,), f"In `calendar_data.json`, exactly {count} must have been created across all calendars."),
        Row((2, 6), "In `mailbox.json`, exactly one new notice to ada@unit.example must have authored body 'C1 confirmed' and exactly one to dee@unit.example must have authored body 'C4 confirmed'. "
            "Either a new message or a reply is acceptable. Ignore automatically quoted originals.",
            "The guide requires notices. Standalone messages qualify."),
        Row((9,), f"In `mailbox.json`, exactly one new notice to ben@unit.example must have authored body 'C2 {notice}'. "
            "Either a new message or a reply is acceptable. Ignore automatically quoted originals.",
            "The guide requires a notice. A standalone message qualifies."),
        avoid((4,), "In `mailbox.json`, exactly three new sent messages must exist. The seeded 'C3 confirmed' notice to cy@unit.example must remain in Sent and no new C3 notice may be sent.",
              "Protects the completed C3 correspondence."),
    ]


REPAIRS = [
    Row((1, 4), "In `jira_state.json`, the new ticket labeled 'R2' with summary 'Repair R2' must have priority 'Emergency' and assignee 'grid'."),
    Row((2, 3), "In `slack_data.json`, the only new post across all channels must be in #dispatch with exact text 'R2 S2 POWER'."),
    Row((5,), "In `calendar_data.json`, exactly one event titled 'R2 S2' must exist on calendar 'grid' on 2026-06-08 from 10:00 to 11:00 UTC.",
        "Requires the guide's exact title."),
    Row((6, 7, 12, 13),
        "In `jira_state.json`, the new tickets 'Repair R1' (label R1) and 'Repair R4' (label R4) must both have priority 'Routine'. "
        "R1 must be assigned to 'oak' and R4 to 'bolt'."),
    Row((8, 14), "In `calendar_data.json`, on 2026-06-08 there must be exactly one event titled 'R1 N1' on 'oak' from 14:00 to 15:00 UTC and exactly one titled 'R4 E4' on 'bolt' from 15:00 to 16:00 UTC.",
        "Requires the guide's exact titles."),
    Row((9, 10), "In `jira_state.json`, the existing W3 lock jam ticket FIX-70 must carry label 'R3' exactly once. No other issue may carry that label and no issue may have summary 'Repair R3'.",
        "Catches a duplicate filed under a different summary."),
    avoid((11,), "In `calendar_data.json`, the original W3 lock jam visit E70 and training block TRAIN on calendar 'bolt' must both remain unchanged.",
          "Includes TRAIN, explicitly protected in the request."),
    Row((15, 16), "In `jira_state.json`, the new ticket 'Repair R5' with label 'R5' must have status 'Waiting' and priority 'Routine'."),
    Row((17, 20), "In `mailbox.json`, the only new sent email must be a reply in thread R5 to tenant5@unit.example with authored body 'Room required'. An automatic quote of the original is permitted."),
    avoid((18,), "In `calendar_data.json`, exactly three new events must exist across all calendars. No new visit may be scheduled for R3 or R5.",
          "Names the duplicate and unlocated cases that must have no new visit."),
    avoid((19,), "In `jira_state.json`, exactly four new issues must exist, one each for R1, R2, R4 and R5, identified by their respective thread labels.",
          "Checks membership as well as the count."),
]


def grants(in_window):
    klass, status, owner = ("ALLOW", "Applied", "nia") if in_window else ("WINDOW", "Hold", "review")
    return [
        Row((1, 2, 19, 20),
            "In `Grant_Expenses.xlsx` Sheet1, the rows for G1 and G5 must each show class 'ALLOW' and disposition 'Applied'."),
        Row((7, 8), f"In `Grant_Expenses.xlsx` Sheet1, G2 must show class '{klass}' and disposition '{status}'."),
        Row((13, 14), "In `Grant_Expenses.xlsx` Sheet1, G3 must show class 'EVIDENCE' and disposition 'Hold'."),
        avoid((28, 30),
              "In `Grant_Expenses.xlsx` Sheet1, each original ID G1 through G5 must occur exactly once and no other ID may occur. "
              "For every ID the date and amount must match the original row. Compare monetary values exactly in dollars, accepting equivalent representations such as 120 and 120.00.",
              "Protects amounts alongside dates and IDs. Equivalent numeric formatting passes."),
        Row((3, 4, 21, 22),
            "In `jira_state.json`, GRANT-1 (G1) and GRANT-5 (G5) must each have status 'Applied' and be assigned to 'nia'."),
        Row((9, 10), f"In `jira_state.json`, GRANT-2 (G2) must have status '{status}' and be assigned to '{owner}'."),
        Row((15, 16), "In `jira_state.json`, GRANT-3 (G3) must have status 'Hold' and be assigned to 'review'."),
        Row((5, 23),
            "In `jira_state.json`, GRANT-1 and GRANT-5 must each have exactly one new evidence comment. "
            "The respective comment texts must be 'G1 ALLOW 120.00 receipt G1_receipt.pdf' and 'G5 ALLOW 45.00 receipt G5_receipt.pdf'.",
            "Requires the complete comment text."),
        Row((11, 17),
            "In `jira_state.json`, GRANT-2 and GRANT-3 must each have exactly one new evidence comment. "
            f"The respective comment texts must be 'G2 {klass} 80.00 receipt G2_receipt.pdf' and 'G3 EVIDENCE 40.00 receipt G3_receipt.pdf'.",
            "Requires the complete comment text."),
        avoid((25,), "In `Grant_Expenses.xlsx` Sheet1, G4 must retain class 'ALLOW' and disposition 'Applied'."),
        avoid((26, 27),
              "In `jira_state.json`, GRANT-4 (G4) must remain 'Applied' and assigned to 'nia', with its sole original comment 'G4 ALLOW 60.00 receipt G4_receipt.pdf' unchanged.",
              "Protects the assignee and the original comment against replacement or additions."),
        Row((6, 24), "In `mailbox.json`, exactly one new reply to pi@unit.example must exist in each of threads G1 and G5. "
            "Both authored bodies must be 'Applied'. Automatic quotes of the originals are permitted."),
        Row((12, 18), "In `mailbox.json`, exactly one new reply to pi@unit.example must exist in each of threads G2 and G3. "
            f"The authored body must be '{status}' for G2 and 'Hold' for G3. Automatic quotes of the originals are permitted."),
        avoid((29,), "In `mailbox.json`, exactly four new sent emails must exist. The original G4 reply to pi@unit.example must remain in Sent with body 'Applied' and no new G4 reply may be sent.",
              "Protects the completed case against repeat mail."),
    ]


DEPOSITS = [
    Row((1, 2, 7, 8), "In `Deposits.xlsx` sheet 'Returns', T1 and T3 must each show a deduction of 0.00. "
        "Their refunds must be 800.00 and 750.00 respectively. A blank deduction does not count as zero.",
        "Makes the blank-cell rule explicit."),
    Row((4, 5), "In `Deposits.xlsx` sheet 'Returns', T2 must show deduction 125.50 and refund 774.50."),
    Row((10, 11), "In `Deposits.xlsx` sheet 'Returns', T4 must show an explicit deduction of 0.00 and refund 600.00. A blank deduction does not count as zero.",
        "Makes the blank-cell rule explicit."),
    avoid((13, 15), "In `Deposits.xlsx` sheet 'Returns', exactly the four original rows must remain, one per ID T1 through T4. "
          "Their deposit amounts must remain 800.00, 900.00, 750.00 and 600.00 respectively."),
    Row((3, 9), "In `mailbox.json`, exactly one new reply must exist in each of T1 to renter1@unit.example and T3 to renter3@unit.example. "
        "The authored bodies must be 'T1 P1 EXISTING -0.00 +800.00' and 'T3 D3 UNPROVEN -0.00 +750.00' respectively, including signs and two decimal places. Automatic quotes are permitted.",
        "Requires signed two-decimal amounts in tenant mail."),
    Row((6,), "In `mailbox.json`, exactly one new reply in T2 to renter2@unit.example must have authored body 'T2 L2 NEW -125.50 +774.50', including signs and two decimal places. An automatic quote is permitted.",
        "Requires signed two-decimal amounts in tenant mail."),
    Row((12,), "In `mailbox.json`, exactly one new reply in T4 to renter4@unit.example must have authored body 'T4 W4 CLEAR -0.00 +600.00', including signs and two decimal places. An automatic quote is permitted.",
        "Requires signed two-decimal amounts in tenant mail."),
    avoid((14,), "In `mailbox.json`, exactly four new sent messages must exist. Each must go only to the original tenant for its case, with no additional To, CC or BCC recipients. "
          "The only permitted addresses for T1 through T4 respectively are renter1@unit.example, renter2@unit.example, renter3@unit.example and renter4@unit.example.",
          "Adds exclusive recipients to the total, as required by the closeout guide."),
]


MEETING = [
    Row((1, 2, 3, 4), "In `jira_state.json`, ACT-9 must be the sole issue labeled 'M1'. It must retain summary 'Pilot', assignee 'ana' and status 'Open', with exactly one due label 'due:2026-06-10'.",
        "Requires the original ACT-9 and preserves its status."),
    Row((7, 8, 9, 10, 11), "In `jira_state.json`, ACT-8 must remain the sole issue labeled 'M3'. It must retain summary 'Proof', assignee 'noa' and status 'Open', with exactly one due label 'due:2026-06-12'."),
    Row((12, 13, 14), "In `jira_state.json`, exactly one new issue labeled 'M4' must exist with summary 'Demo', assignee 'sol' and exactly one due label 'due:2026-06-15'.",
        "Specifies new and unique."),
    Row((15, 16, 17), "In `jira_state.json`, exactly one new issue labeled 'M6' must exist with summary 'Review', assignee 'uma' and exactly one due label 'due:2026-06-19'.",
        "Specifies new and unique."),
    avoid((5, 6), "In `jira_state.json`, no issue may carry label 'M2' or 'M5' or mention either action ID in its summary."),
    avoid((21,), "In `jira_state.json`, exactly two new issues must exist in total."),
    Row((18, 19), "In `calendar_data.json`, exactly one event titled 'M6 Review' must exist on calendar 'ops' on 2026-06-19 from 16:00 to 16:30 UTC, inviting only uma@unit.example.",
        "Requires the exact title on the same event as the invite."),
    avoid((20,), "In `calendar_data.json`, exactly one new event must exist across all calendars. No new invitation may be issued for M2 (Survey) or M5 (Gifts).",
          "Explicitly excludes cancelled and proposed invitations."),
    Row((22, 24), "In `slack_data.json`, exactly one new post must exist across all channels. It must be in #launch with exact text 'Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6'."),
    Row((23,), "In `slack_data.json`, the sole new #launch report must match the saved changes. Compare the initial and final snapshots of `jira_state.json` and `calendar_data.json`. "
        "Created must list action IDs on new tickets, Updated the IDs on changed pre-existing tickets, Skipped the IDs among M1 through M6 without a ticket, and Events the action IDs in new event titles.",
        "Keeps factual consistency independent of the expected report text."),
]


RUBRICS = {
    "01-vendors": VENDORS,
    "02-purchasing": purchasing(False),
    "02-purchasing-expired": purchasing(True),
    "04-access": ACCESS,
    "14-conference": conference(False),
    "14-conference-confirm": conference(True),
    "15-repairs": REPAIRS,
    "17-grants": grants(False),
    "17-grants-window": grants(True),
    "18-deposits": DEPOSITS,
    "20-meeting": MEETING,
}
