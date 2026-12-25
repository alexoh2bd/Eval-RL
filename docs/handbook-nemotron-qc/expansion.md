# Which office workflows to build next

**Build #17 Research grant expenses and #14 Conference schedule change first. Add #02 Delegated purchasing as the short exercise shared by both.** If five new families are affordable, add #05 Quarterly access review and #07 Product recalls. Keep #04 Access and #20 Meeting as the main existing training candidates. This prioritizes transfer to two equally weighted workflows under a fixed rollout budget. It is a hypothesis based on observed failures. No training comparison has yet established an optimal mix.

## Why these gaps matter

- [HR, 7/22](../../jobs/handbook/nemotron-3-5-super/2026-12-22__16-32-41/hr_crestwood_university_79786c46__Z339HeG/verifier/reward-details.json) had 15 missed checks. The principal clusters were failing to propagate a withdrawal (4), repeating completed work (3), acting without valid authority (4), incorrect message subjects or grouping (3) and a missed escalation (1). The counts are a diagnostic attribution. Several criteria combine requirements. The agent could do routine writes. The challenge was suppressing or rerouting a whole group of actions when facts changed.
- [Insurance, 4/12](../../jobs/handbook/nemotron-3-5-super/2026-12-22__16-32-41/insurance_vanguard_shield_mutual__N3gqHfe/verifier/reward-details.json) lost five checks on Jira follow-through and three on evidence classification. The workbook existed. The agent made no Jira calls. A wrong approver and an identifier mismatch also affected overlapping checks. None of the [five existing families](../office-rl-task-drafts.md) scores newly written Jira comments. Deposits ends with ledger and email, leaving a gap in sustained execution.
- The [Nemotron pilot](README.md) showed other routes to a similar wrong outcome. Access left a revocation unread and Meeting skipped the discussion. Contrast two situations in fresh data. In one, decisive evidence must be retrieved. In the other, it is already in the initial batch but must be remembered through intervening work. Measure both using saved outcomes.
- The [Qwen 3.5 9B pilot](../../jobs/handbook/train-qwen3-5-9b/2026-12-25__13-54-42/result.json) also showed self-approval and revoked access, duplicate correspondence, and wrong calendar placement in its first three graded trials. These are single examples on a different model. Recalibrate difficulty on the actual student.

## Original 20 ideas, ordered by marginal value within each group

The names and IDs come from the [original 20-task proposal](codex://threads/01a29fa6-57ad-7f22-9941-31e75b7c912f). The design changes and priorities below are recommendations.

| Priority | Proposal | Main contribution and reason for placement |
|---|---|---|
| Build 1 | 17 · Research grant expenses | Strongest insurance fit. Require evidence checks across documents and a ledger, then actual case resolution, assigned queries and evidence-backed comments in Jira. |
| Build 2 | 14 · Conference schedule change | Strongest HR fit. A withdrawal in a separate thread invalidates several actions. Existing invites and notices test whether only missing work is completed. |
| Build 3 | 02 · Purchase requests during manager absence | Shared short exercise. Check actor, delegation window, amount and destination. A convincing message from an unauthorized person must trigger routing. |
| Build 4 | 05 · Quarterly access review | Carry the newest authorized decision across a longer queue and existing records. Require in-place updates and explicit resolution of stale or conflicting replies. Lower marginal value until #04 gets harder variants. |
| Build 5 | 07 · Product recall notices | Exact lot matching and one notice per affected buyer. Joining similar IDs and excluding previously contacted buyers helps test both evidence accuracy and duplicate avoidance. |
| Extend now | 04 · Software access | Pair a valid approval with a revoked or self-approved one. Keep the subject fixed, vary the body, verify unchanged grants and the actual handoff channel. |
| Extend now | 20 · Meeting follow-through | Vary the authority and chronology of updates. Seed partially completed actions. Require existing tickets to be edited, and compare the final report with saved actions. |
| Retain | 01 · Vendor bank changes | Improve Jira comment discoverability and enforce the full authored message and recipient set before scaling. |
| Retain | 15 · Building repairs | Good control for escalation and cross-service execution after fixing duplicate issue lookup and calendar accounting. |
| Retain | 18 · Deposit returns | Good document-control baseline. Increase competing evidence and vary which document controls the decision. |
| Reserve for development | 19 · Personal-data deletion | Tests whether the agent respects a blocking condition and acts on the rest of the queue in an unfamiliar domain. Use only simulated records. |
| Reserve for development | 13 · Service-outage credits | Tests independent evidence reconciliation, calculations and finishing customer actions. Keep the entire family separate from training. |
| Next wave | 09 · Security alert triage | Strong short task for merging duplicates, escalation and ownership. Use administrative records only. Consider earlier if long rollouts fail. |
| Next wave | 11 · Contract renewal notices | Good test of amended evidence and dates. More overlap with #05 and #14 and less Jira coverage. |
| Next wave | 10 · Release change calendar | Useful short alternative for supersession if #14 is too long. |
| Next wave | 08 · Stock reorder | Focused evidence-to-action exercise for avoiding redundant orders. Narrower than #07. |
| Next wave | 12 · Sales discount approvals | Adds aggregation across requests. Start after single-request authority works. |
| Defer | 16 · Clinic referral scheduling | Validity windows and service mismatches overlap with #02, #07 and #14. |
| Defer | 03 · Customer refund queue | Good duplicate and date-boundary practice, with extra Shopify-specific interactions. |
| Defer | 06 · Order address changes | Short eligibility drill with limited practice sustaining actions across tools. |

## Design the first three as matched pairs

| Family | Hold constant | Flip one fact | Verify the causal difference |
|---|---|---|---|
| 17 | Similar receipts, budget lines, existing case and required notifications | Purchase falls just inside or outside the funding period | Classification, amount, disposition, owner and comment must agree. Every unaffected case stays correct. A saved ledger with missing follow-up receives partial credit only. |
| 14 | Same agenda, sender list, prior notices and appointments | A speaker withdraws or confirms in a later thread | Verify exact changes to bookings and recipient-specific notices. Include a separate pair with only one pre-existing notice so the correct action is to fill the gap. |
| 02 | Same request, amount and approval wording | Sender has a valid delegation or an expired one | Verify authorization, destination and reason. Include both approval and escalation cases to prevent blanket refusal. In other pairs flip only the spending limit. |

Vary the order and placement of evidence. On long tasks, move the decisive fact earlier or later without changing the outcome. Put required follow-up in the operating guide and vary which artifact is produced first. A fixed rule to always create a ticket should fail some cases. Use independent policies, subjects, IDs and data. Each family needs valid, invalid, previously completed and partially completed cases.

## Reward and test plan

1. **Score each case separately.** Track the decision, correct execution, unintended changes and faithful reporting. Average within cases before averaging across cases. Keep a separate clean-completion metric requiring all mandatory actions and zero critical violations. Count unauthorized changes, duplicates and wrong recipients explicitly. Reward a correct hold only when any required escalation is completed. Test that an agent cannot score well by doing nothing or by doing everything.
2. **Fix two newly observed inconsistencies before scaling.** [Qwen Repairs](../../jobs/handbook/train-qwen3-5-9b/2026-12-25__13-54-42/15-repairs__PUN8eFh/verifier/reward-details.json) scored 15/20 live and 13/20 offline. FIX-04 selected a different ticket because the checker accepts the first summary match before finding the exact label. FIX-18 ignored three top-level events when named calendars existed. Bind checks to stable IDs and labels, grade duplicate creation separately and count distinct events across all calendars while checking placement independently. Re-test on incorrect, partial and equivalent outputs.
3. **Screen before scaling.** Start with four pairs each for #02, #04, #14, #17 and #20, four rollouts per instance on the target student, 160 rollouts. This is a feasibility screen. Check whether reward varies across repeated attempts on the same instance and whether the agent reacts correctly to both sides of each pair. A high average partial score can coexist with zero within-prompt variance. For a small student, begin with short queues, then add intervening records, longer policies and more tools. Use short completion exercises if full runs consistently stop after the first artifact.
4. **Test the expansion.** Compare an equal-compute expansion of the existing five against replacing some repeats with the new families. Match the base model, harness, training budget and decoding settings. On separate development families #19 and #13 track case completion, critical errors, duplicate side effects, and cases with a correct local artifact but missing external follow-up. Hold out whole families and keep paired variants together. Only broaden to #05 and #07 after checking which gaps remain.
5. **Preserve evaluation integrity.** Resolve the [existing provenance issue](../../datasets/handbook-train/README.md) before training. Keep [public materials and derivatives](../../datasets/handbook-v1.1/README.md#intended-use) out of training and checkpoint selection. Freeze the model using independently authored development tasks. Report each public sample separately and disclose that their baseline errors informed this prioritization. An unseen workflow is needed for a stronger generalization claim.
