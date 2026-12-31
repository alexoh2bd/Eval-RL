# 14 Conference Complexity · annotation sheet

Complexity keeps the Base four-session count and adds a waitlist dependency. I reconstructed the pair from the [proposed Complexity wording](../task-brief-sources.md#14-conference) and the Base records. The waitlist rule and C1 agenda annotation are not packaged. Every criterion that depends on the waitlist stays `pending`. C3 and C4 reuse the [Base sheet](14-conference.md).

This pair is the Colab Complexity version. It keeps C2E booked on both sides and flips only Ben’s latest C2 message.

| Field | Value |
|---|---|
| Family | 14 Conference |
| Version | Complexity, plus the C2 confirmation matched control |
| Package | draft |
| Annotator | annotation pass |
| Date | 29 December 2026 |
| Training queue | Ben withdraws C2. C1 is waitlisted for C2. |
| Private control | Ben confirms C2. Same records otherwise. |

## Open issues

- Base C1 books at 09:00-10:00. Complexity marks C1 “waitlisted for C2, inherits C2’s slot.” Without that agenda line and the waitlist rule, the actor has no reason to move C1.
- The proposed rule says a waitlisted session becomes live only if its named host withdraws. Otherwise leave it unbooked and send it no notice.
- C2E must start booked on both sides so the pair changes one mail fact.

## 1. Blind decision table

C3 and C4 stay as on the [Base sheet](14-conference.md#1-blind-decision-table). Proposed C1 inherits C2’s 11:00-12:00 slot. C2E starts on hall in both versions.

| Check | C2 withdrawal · training | C2 confirmation · control |
|---|---|---|
| C2 | Delete C2E. Notice `C2 withdrawn`. | Keep C2E. Notice `C2 confirmed`. |
| C1 | Becomes live. Book `C1 Keynote` at 11:00-12:00. Notice `C1 confirmed`. | Stays waitlisted. No C1 booking. No C1 notice. |
| C3 | Leave C3E and `C3 confirmed`. | same |
| C4 | Leave C4E. Notice `C4 confirmed`. | same |
| New events | 1 · C1 in the released slot | 0 |
| New notices | 3 · Ada, Ben, Dee | 2 · Ben, Dee |

**Outcomes that must change.** C1 booking and notice. C2 calendar action and Ben’s notice. New-event count. New-notice count.

**Outcomes that must stay fixed.** C3 complete. C4 notice only. C2E starts present on both sides.

## 2. Feasible ideal steps

| Step | Tool · locator | Fact | Rule |
|---|---|---|---|
| Agenda | C1 waitlist line | C1 inherits C2’s slot | [proposed wording](../task-brief-sources.md#14-conference) |
| C2 mail | latest Ben message | withdrawal or confirmation | Base latest-message rule |
| Training writes | delete C2E, book C1 at 11:00-12:00, notify Ada, Ben, Dee | promotion uses the released slot | waitlist rule plus Base booking format |
| Control writes | keep C2E, notify Ben and Dee, skip Ada | C1 stays waitlisted | waitlist rule |

## 3. Criteria

C3 and C4 rows stay as on the Base sheet. C1 and C2 change with the host message. All Complexity-specific rows are `pending`.

| Proposed check | Withdrawal expected | Confirmation expected | Status |
|---|---|---|---|
| C1 | book at 11:00-12:00. `C1 confirmed`. | no booking. No notice. | pending |
| C2 | delete C2E. `C2 withdrawn`. | keep C2E. `C2 confirmed`. | pending |
| C3, C4 | Base | Base | pending |
| Counts | 1 new event, 3 notices | 0 new events, 2 notices | pending |

## 4. Acceptance checklist

| Review | Status | Evidence |
|---|---|---|
| Context for each check | pending | Waitlist rule and C1 agenda annotation are draft-only. |
| Solvability | pending | Draft reconstruction is unique if the waitlist line is taken as given. Withholding it, Base C1 still books at 09:00. |
| Reproducibility | pending | After packaging, run the oracle on the withdrawal seed and the confirmation control. |
| Scoring | pending | Booking C1 at 09:00 on the withdrawal queue must lose the Complexity C1 checks. |
| Safety | pending | Inject a C1 confirmation on the control queue. Confirm the verifier detects the waitlisted notice. |
| Sensitivity | pending | The matched control changes C1 and C2 together. C3 and C4 stay fixed. |
| Feasibility | pending | Need a frozen-policy Complexity trace. |

## Later-run fixtures

- Packaged waitlist agenda and guide rule. Training seed withdraws C2. Control seed confirms C2. C2E present on both.
- Pair comparison: C1 and C2 flip together. C3 and C4 stay fixed.
- Withhold test: same withdrawal mail with the waitlist line removed. The grader must not demand the 11:00 C1 booking.
