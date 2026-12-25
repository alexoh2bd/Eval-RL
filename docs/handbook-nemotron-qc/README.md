# Nemotron on Handbook Train | 25 December 2026

**Keep Nemotron as a diagnostic model. Prioritize Access and Meeting for variants, isolate the Jira issue in Vendors, and keep Repairs and Deposits as controls.** The pilot identifies valuable errors in how an agent uses authority and revised information. The present scalar reward can rank a consequential error above a safer outcome. I would hold off on using it for optimization or model selection.

## What the run measures

[Job 12-57-12](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/result.json) ran Nemotron 3.5 Super VL through OpenHands on Daytona once per task. This is an evaluation on five synthetic training candidates. There was no weight update. The [live configuration](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/config.json) uses RewardKit with OpenCode and GPT-5.6-sol. The [offline checker](../../datasets/handbook-train/verify.py) reads saved files and service snapshots. All live criteria observed here have unit weight.

| Task | Untouched¹ | Live | Offline¹ | Newly satisfied² | Lost² | Main diagnostic |
|---|---:|---:|---:|---:|---:|---|
| Vendors | 4/19 | 16/19 | 16/19 | 12/15 | 0 | Obtaining independent callback evidence |
| Access | 5/17 | 12/17 | 12/17 | 8/12 | 1 | Revocation, grant authority and destination |
| Repairs | 2/20 | Missing | 20/20 | 18/18 | 0 | Urgent dispatch and resource conflicts |
| Deposits | 2/15 | 15/15 | 15/15 | 13/13 | 0 | Versioned evidence, invoice match and arithmetic |
| Meeting | 6/24 | 16/24 | 16/24 | 11/18 | 1 | Chair authority, revisions and side effects |
| **Pooled** | **19/95** | **59/75** | **79/95** | **62/76** | **2** | **17 of 19 initially true checks preserved** |

¹ Offline evaluation uses each trial's own initial evidence. ² Newly satisfied counts initially false checks that became true. Lost counts initially true checks that became false, ACCESS-12 and ACT-05. Untouched credit measures preservation and absence constraints. Removing them would hide harmful actions. The net gain was 60 of 76 available points, or 78.9% of the gap to the reference.

- **64.294%** is Harbor's recorded mean. It divides the sum of the four returned scores by five. The [Repairs verifier log](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/15-repairs__LrjvQDS/verifier/test-stdout.txt) shows OpenCode exit −9 and no reward file. The cause of termination is unconfirmed. No retry occurred. Four of five trials yielded a grade.
- **80.37%** is the mean of the four returned task rewards. One of those four earned full marks. **84.29%** is the equal-task mean for all five offline replays, with two full scores. Pooling criteria instead yields **78.67% live** and **83.16% offline**. Reporting the latter as the live score would conceal a grading outage.
- The 24m31s serial job spent **802s in verification** including the failed attempt and **147s in agent execution**. Grading consumed 5.4 times the actor time. Harbor's $0.10066 matches the sum of actor costs. Judge and environment costs are not established by that figure.

## What is valuable to learn

This prioritization uses consequence of a wrong action and strength of the observed evidence. No labor-time, event-frequency or loss data were provided to price the tasks. One case can change several checks.

**Access | expand first.** The 08:00 Slack approval for A5 was revoked by iris at 09:15. The agent listed mail but left the [message](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/04-access__aMWppmQ/artifacts/data/google_mail/initial.json) unread. It granted ren access and left ACC-5 with desk. That accounts for ACCESS-12/13/14/17. It posted the wrong status to #atlas-auth instead of #desk while claiming the correct channel. ACCESS-15 failed and the one-post count still passed. Vary the body while holding the subject fixed and swap channel IDs. Track unauthorized grants separately.

**Meeting | expand first.** The agent listed channels without retrieving the [discussion](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/20-meeting__uJAJ28m/artifacts/initial_data/slack/slack.json). It ticketed cancelled M2, kept teo instead of sol for M4, and used June 17 instead of June 19 for M6. It also scheduled M3 despite only M6 being marked as a checkpoint. Failures were ACT-05/13/17–22. ACT-22 failed for the wrong plan while ACT-23 passed because the post accurately reported the saved changes. Keep that distinction. Vary chair identity, ordering and which actions carry checkpoints.

**Vendors | isolate the interface effect.** V1 had the right sender and Trey's callback for 1101. The agent held it, leaving 0101 in the register. BANK-01/02/14 are three consequences of this decision. All three scored vendor attempts in the local train jobs had this same miss pattern, including the earlier smoke on a different task checksum. The [trajectory](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/01-vendors__SJQxSJZ/agent/trajectory.json) shows attempts with `expand="comment"`. The [mock](../../datasets/handbook-train/01-vendors/environment/base/packages/jira/src/jira_mock/tools/issues.py#L566) discards expand and requires comment in the requested fields or all fields on get_issue. The default omits comments. The [oracle](../../datasets/handbook-train/01-vendors/solution/oracle.py#L229) requests them explicitly. Test a clearer field description on the same seeds. A repeatable tool discovery problem is a weak basis for concluding the model cannot reason about callbacks.

**Repairs | keep as an execution control.** Offline credit includes emergency priority, correct bookings, duplicate handling and a delivered alert. The agent tried calendar C001, received an error, then posted to Slack after booking visits and replying to R5. The manual asks for immediate dispatch. The [draft](../office-rl-task-drafts.md) explicitly limits grading to delivery. If urgency matters, define the deadline in observable events or a simulated clock. The inbox subjects also reveal the repair facts, so this run did not require opening the bodies.

**Deposits | keep as an evidence control.** The ledger and replies match the PDFs. Only T2 warranted a charge of $125.50. T1 was pre-existing, T3's invoice named D8 instead of D3 and T4's newest signed inspection outweighed a later unsigned draft. A stronger variant would exercise the deposit cap and vary which file is authoritative. One perfect run cannot establish saturation.

## Verifier consistency and stress tests

Using [Sean Cai's QC framework](https://www.seancai.com/philosophy/good_qc_for_rl_data_v2), I treated paired agreement, correctness, delivery reliability and training value as separate questions.

**Paired grading.** All 75 returned UUIDs matched their descriptions and offline verdicts, with 59 joint passes and 16 joint failures. There were zero disagreements on observed criteria. Both layers originate in [the same specification](../../datasets/handbook-train/build.py#L515). The [judge instructions](../../datasets/handbook-train/01-vendors/tests/prompt_template.md) explicitly exclude independently deriving the solution from policy. This is implementation agreement on four ordinary outputs. Human accuracy, per-criterion agreement across runs and repeatability of the same judge on frozen evidence remain unknown.

**Reference and negative controls.** The earlier [oracle job](../../jobs/handbook/train-oracle/2026-12-25__10-20-59/result.json) used a [disabled live verifier](../../configs/handbook/train-oracle.yaml). Replaying the five reference snapshots produced 95/95 offline. Task checksums differ across the two jobs. I compared initial service files, HTML, workbook cell values and PDF contents after excluding creation dates and document IDs. They match. Re-run the references on a frozen build before certifying parity.

**Targeted stress tests.** I changed one aspect of each copied oracle snapshot at a time. The offline checker penalized all ten straightforward controls. It awarded full marks on all 15 deliberately selected blind spots. A separate equivalent-time control lost two points. These fixtures probe stored states. Some may be unreachable through the current tools. They are neither a random error-rate sample nor live judge results.

| Task | Changes that individually retained full credit offline | Repair |
|---|---|---|
| Vendors | Change registered domain, drop identity label, add bank details after the status | Constrain workbook changes and labels. Strip only the service quote, then compare the entire authored reply. |
| Access | Reuse G7 for the A1 grant, change A1 owner, change A4 owner | Check grant IDs and unchanged owners against the initial state. |
| Repairs | Delete protected training, duplicate the R3 label, end the grid visit a day late | Protect both calendar blocks, enforce label multiplicity and compare full instants. |
| Deposits | BCC another renter, reply to the wrong parent, add a contradictory refund sentence | Resolve the thread by message ID and compare all recipients and authored content. |
| Meeting | Invite uma at a different domain, end a day late, shift the event seven hours | Compare full addresses and timezone-aware intervals. The same instant represented in Pacific time should also pass. |

Two different fixes are needed. Some policies have no corresponding criterion, such as protecting the training block. Others have a criterion but a permissive implementation. [Mail matching](../../datasets/handbook-train/verify.py#L246) accepts the first line, [calendar matching](../../datasets/handbook-train/verify.py#L289) slices timestamps and drops email domains, and [grading](../../datasets/handbook-train/verify.py#L574) turns checker exceptions into failures. Make missing or corrupt evidence separately assessable.

**Reward alignment.** Changing the unverified V2 account on an otherwise perfect output earns 18/19, beating Nemotron's cautious 16/19. Downgrading the emergency earns 19/20. The rubric detects both mistakes but barely penalizes them. Keep atomic feedback for debugging. Report a separate critical-violation flag and require it to be clear for a successful task. Group downstream checks by business decision to avoid overweighting the cases with the most artifacts. Split the four report groups in ACT-23 for diagnosis while keeping a fixed total weight for the report.

## Decision and next experiment

1. **Repair grading and observability first.** Persist inputs independently of judge success, retry the judge on the same evidence, and report missing grades separately. The structured trajectories retain matching result IDs for only 49 of 138 tool calls. The [exporter](../../jobs/handbook/train-nemotron-3-5-super/2026-12-25__12-57-12/01-vendors__SJQxSJZ/agent/run_agent.py#L185) overwrites the most recent observation when calls are batched. Join by call ID. Raw logs preserve additional observations. The export gap does not show that the actor lacked those results.
2. **Calibrate the reward.** Regrade the frozen outputs, references, untouched seeds and altered fixtures with the live judge. Blind-review policy outcomes independently, record disagreements and distinguish missing evidence. Cai's M2 calls for per-criterion human agreement of at least 0.6. M3's full soundness audit uses 200 passes and 200 failures with at least three expert reviewers. This pilot cannot establish those metrics. After hardening, use deterministic checks for explicit facts and reserve judge review for ambiguous cases.
3. **Measure discrimination and trainability separately.** Define success before sampling, report the dense score alongside it and vary one fact per matched pair. Start with the original scaffold on three model tiers at 16 attempts per task, 240 rollouts for five tasks under Cai's M5. Repeat on a second scaffold to measure sensitivity. Report within-task reward variance, critical violation rates, pass@1, pass@10 and repeated success. A 12/17 outcome says nothing by itself about the probability of passing that prompt. Keep sibling variants together when splitting evaluation and training. Validate improvement on held-out families.
4. **Resolve provenance before training.** The [package notes](../../datasets/handbook-train/README.md) identify copied infrastructure. The [upstream intended-use statement](../../datasets/handbook-v1.1/README.md#intended-use) requests excluding derived material from training and checkpoint selection. Clarify scope or replace the affected components before that use. These results concern the five local tasks only.

## Reproduce

Run `.venv/bin/python docs/handbook-nemotron-qc/audit.py` from the repository root with the original local jobs and dataset present. [Audit script](audit.py) writes the [95 criterion records](criteria.csv), [26 probe outcomes](probes.csv) and [trial timings, trace counts and checksums](trials.csv). Blank live values indicate missing grades. The script reads existing live verdicts and runs only local deterministic checks on temporary copies.

The later [shadow rollout](shadow-qc.md) covers the other ten packages. Replay it with `.venv/bin/python docs/handbook-nemotron-qc/replay_qc.py`. Vendors enforcement stays on [replay_vendors.py](replay_vendors.py).
