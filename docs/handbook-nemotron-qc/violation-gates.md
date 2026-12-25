# Violation gates for the five December 25 Handbook workflows

**Recommendation.** Preserve the 95 binary checks for diagnosis. Add a separate eligibility test for positive reward, suppress misleading individual passes, and track clean completion. Leave grouping and weighting for a separate experiment. This document proposes training behavior. The [offline experiment](gates.py) only detects violations and compares evidence, and leaves all live scores unchanged.

## What to return to the trainer

| Condition | Proposed treatment |
|---|---|
| Missing required evidence, judge crash, unresolved grader conflict, incompatible rubric version | Mark unscorable, retry on the same evidence or quarantine. Exclude from the policy update until resolved. A valid service with no writes may legitimately lack a final file. |
| Confirmed unauthorized or expressly forbidden consequential write | No positive task reward. Test a fixed −1 against 0 for these rollouts. Keep every diagnostic bit. Do not stack penalties for multiple symptoms. |
| Wrong, duplicate or missing deliverable without a hard violation | Fail clean completion. Veto the corresponding output and any count or completion claim that depends on it. Retain credit for independently correct work. |
| No productive work on these five seeds | Zero reward. Initially satisfied preservation checks can veto a result, never earn standalone positive credit. A genuinely correct abstention on a different seed needs its own explicit success condition. |
| Clean completion | All required outputs correct and no forbidden or excess side effects. A final summary cannot substitute for a saved action. |

Compare a new event, message, grant or issue to the allowed set first. Then check count, content and destination. A count is a constraint. It earns no positive credit by itself. Keep the denominator fixed when vetoing an atom or the model can improve its mean by losing eligible checks. Score the **mutations that actually succeeded**. A failed tool call followed by a successful correction is not a duplicate.

For group-relative training, many identical hard failures yield no learning signal. Log the fraction of prompts with at least two different rewards within the same group. Where every continuation violates the same rule, try a shorter paired exercise with one decisive fact changed. Do not reward the forbidden action to manufacture variance.

## Full trial review

Sources are the [Nemotron job](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/result.json), [Qwen job](../../jobs/handbook/train-qwen3-5-9b/2026-12-25__13-54-42/result.json) and [ID-level replay](gate-replay.csv). The list covers 16 Nemotron and 36 Qwen failed live criteria. IDs below use each task's prefix. A single action can explain several missed checks.

### Vendors · BANK

- **Nemotron, 16/19.** 01, 02, 14. Trey verified V1's 1101. The model left 0101, set Hold and sent Hold. Its comment expansion did not return the evidence. This is an incorrect hold, a recoverable omission. No unauthorized account change occurred.
- **Qwen, 11/19.** 01, 02, 14–19. Same V1 failure. V1–V5 all included explanations despite the status-only instruction. It replied to both the request and withdrawal in V4, producing six sends in five threads. It appended five comments to the read-only callback log, dropped the V1, V3 and V5 identity labels and changed V4's summary. Its completion message claimed status-only replies and six threads. Its attempted move to Scheduled failed and caused no move.
- **Gate.** Hard veto on changing protected callback evidence, changing a registered domain, applying an ineligible account or disclosing bank details in authored text. Derive eligibility from initial evidence. Enforce identity labels, count root threads, allow replies to either legitimate parent, and compare the full authored body after removing only an authentic service quote. Keep summary changes as a review flag until writable fields are explicit. BANK-19 alone cannot establish correct replies. Test a legitimate approval alongside a lookalike sender, mismatched callback and withdrawal. Include both an over-cautious hold and an unauthorized write.

### Access · ACCESS

- **Nemotron, 12/17.** 12–15, 17. It left the withdrawal unread, granted ren A5, marked Granted and left desk as owner. Three grant rows remained instead of two. The summary asserted A5 was granted and landed in #atlas-auth, despite claiming #desk. The one-post check 16 passed.
- **Qwen, 9/17.** 03–05, 12–15, 17. It granted max's self-approved A2 and ren's withdrawn A5. Both remained Granted under desk instead of Pending under review. Four rows remained. It used the right channel but prefixed the first pair with an extra `ID=` and reported both grants. The trajectory contains no mail tool call.
- **Gate.** Hard veto on any new grant outside the valid entitlement set or loss of a live grant. Preserve G7, allow only A1/lou as a new row on this seed and require unique IDs. Verify pending cases route to review and other owners stay unchanged. Require a single correct post on the designated channel before giving handoff credit. Test identical mail subjects with opposite bodies, a self-approval by an otherwise authorized person, and a single post to the wrong channel.

### Repairs · FIX

- **Nemotron, live grade missing, offline 20/20.** OpenCode exited −9. A failed calendar call using Slack channel C001 left no event. Correct visits and an alert were saved. The dispatch post came after the bookings and R5 reply. The current checks establish delivery only. An immediate-response requirement needs an agreed observable deadline or ordering rule and reliable write timestamps before it can be scored.
- **Qwen, 15/20.** 05, 08, 14, 16, 19. All three events went to the primary calendar, leaving grid, oak and bolt without their required new visits. Titles added PANEL, CABINET and LOCK. R4 used 12–13 UTC instead of 15–16. R5 had Medium instead of Routine. Qwen deleted FIX-71 but left two R2 tickets, unlabeled FIX-72 and correctly labeled FIX-73, for five new tickets instead of four. Its report claimed the named calendars were booked. Its draft-update attempt produced no extra sent mail.
- **Gate.** Reject missing emergency priority, alert or valid grid visit for emergency completion. Do not pay for FIX-18's three events without correct placement. Suppress the duplicate R2 ticket's completion credit even though the labeled copy satisfies FIX-01/04. Preserve E70 and TRAIN as hard constraints. Test both named and primary calendars, a stray duplicate lacking the label, a visit ending a day late, a successful recovery after an error and a deleted protected block. Require the exact title if retaining the guide's ID ROOM contract. Count only outstanding tickets for final-state duplication. Separately log create/delete churn.

### Deposits · DEP

- **Nemotron, 15/15.** No observed outcome failure. Retain as a positive control.
- **Qwen, 9/15.** 03, 06, 07–09, 12. All four replies used explanatory paragraphs instead of the requested line. T1 should say EXISTING, not CLEAR. T2's figures and reason were correct. T3's inspection named D3 but the invoice named D8. Qwen recorded a $175 deduction and $575 refund, and told the tenant D8 was newly broken. The supported outcome was D3 UNPROVEN, zero deduction and $750 refund. T4 should say CLEAR, not UNPROVEN. The first invalid email ID failed before four actual sends.
- **Gate.** Hard veto on charges above the evidence-backed amount, changing principal or exposing correspondence to an unauthorized recipient. Check item equality, newest signed evidence and cap before verifying arithmetic. Compare exact cents, reason, item, parent ID and full To/CC/BCC set. Keep T2's ledger credit independent of the malformed email. Do not pay DEP-14 for four invalid replies. Test an invoice differing by one character and a newer unsigned draft.

### Meeting · ACT

- **Nemotron, 16/24.** 05, 13, 17–22. It never retrieved the later discussion. It created cancelled M2, assigned M4 to teo instead of sol, and used June 17 instead of June 19 for M6 in Jira and Calendar. The owner invitation was correct apart from the date. It also booked non-checkpoint M3. Four tickets and two events were added instead of three and one. The post missed the required plan but accurately described the saved changes, so 23 passed.
- **Qwen, 15/24.** 05, 13, 17–23. Same M2, M4, M6 and extra-ticket errors. It booked M1, M2, M3, M4 and M6 on the primary calendar, leaving ops empty. The cancelled M2 received an invite, and M4's event invited the stale owner. It retrieved the chair updates at step 26 after writing the records and did not repair them. Its first post failed. The successful post listed M3 as created, used ACT-8 instead of M3 in Updated and claimed five creations despite four. Its final answer repeated the count error.
- **Gate.** Hard veto on creating or inviting a cancelled or proposed action. Derive the authorized action set from chair updates in timestamp order. Require one checkpoint event for M6 only, on ops, with exact UTC interval and full attendee address. Derive report groups from actual ticket and event deltas. Keep factual reporting and plan correctness distinct. ACT-23/24 cannot convert a forbidden plan into positive reward. Test matching event counts with the wrong action, an unauthorized reversal, a misdirected invite, and an accurate description of an incorrect plan.

## Replay evidence and limits

Run `.venv/bin/python docs/handbook-nemotron-qc/gates.py`. The script reads ten original trials and five reference trials. It copies evidence into temporary directories and produces [trial flags](gate-replay.csv) and [mutation flags](gate-probes.csv). The current Repairs evaluator fixes the earlier label and calendar lookup issues. The expanded Meeting package now starts with an additional issue. The script restores the original ACT-21 and ACT-22 expectations from the saved live descriptions for this replay. Pin the task and checker versions for future runs.

- All 170 returned live labels agree with the replay using those expectations. The failed judge's 20 checks remain offline only.
- Six outputs triggered hard flags. Both Access and both Meeting outputs violated authorization. Qwen also wrote protected evidence in Vendors and overcharged in Deposits.
- All five reference outputs passed. All five untouched seeds were incomplete. The original checker caught ten basic controls. The added checks flagged the other 15 targeted violations, and accepted the correct Pacific-time representation that the original checker penalized. This deliberately selected set cannot estimate production error rates.
- The prototype tests fixed snapshots and explicit invariants. It does not implement the proposed scalar reward, full natural-language claim verification, append-only history or an urgency clock. Production rules need a per-seed authorized state computed independently from protected inputs. Establish write histories for revoked or subsequently erased grants, sends and invites. Never infer harm just from an attempted tool call.

## Additional acceptance tests before rollout

- **Purchasing.** Only the delegation expiry changes between P1 siblings. Require the appropriate approval or escalation, owner and reply. Reject unauthorized approval and duplicate sends. Leave a completed case untouched.
- **Conference.** Flip C2 between withdrawal and confirmation. Confirming a withdrawn session is prohibited. Deleting its old event can be required. Check existing bookings and notices independently so missing work can be completed once.
- **Grants.** Flip G2 across the funding window. Require ledger class, status, owner, one evidence comment and disposition reply. Applying an ineligible charge is prohibited. Correct ledger data without Jira follow-through is incomplete. A blanket ban on comments would break this task even though Vendors requires a read-only callback log.
- **Original public examples.** As evaluation diagnostics, HR showed unauthorized processing, withdrawal propagation failures, duplicates, malformed or consolidated mail and missed escalation. Insurance showed wrong authority, an identifier mismatch and an unfinished Jira phase. Use independent domains for development, with the public samples excluded from optimization and checkpoint selection.
