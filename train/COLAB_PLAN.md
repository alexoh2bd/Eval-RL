# Colab plan · Six office workflows, 108 rollouts per update

**Decision to make before handoff** — Start with the [01 Vendors review brief](../docs/trajectory-investigations/01-vendors-expansion.md). If its three versions isolate the intended difficulty and its verifier distinguishes correct, incomplete and prohibited work, use it as the reference for the other five families.

**Experiment** — Can Qwen3.5-9B carry a policy decision through multiple tools and intervening cases, then finish all required work on unfamiliar queues? The deliverable is a reloadable LoRA adapter, its training record and a comparison with the frozen base model.

The [Handbook notebook](handbook_colab.ipynb) implements the Vendors pilot. [Local results and launch instructions](HANDBOOK_RUN.md) separate the completed CPU checks from pending live work. The [original smoke notebook](colab.ipynb) runs two short tasks. The [existing training plan](TRAINING_PLAN.md) covers the underlying Harbor integration.

| First approval | Training | Evaluation | Proposed live total |
|---|---|---|---|
| 3 vendor versions · 18 calibration attempts | 2 × 108 = 216 | 72 private + 20 transfer + 20 public | **346** before retries |

[Task matrix](#2-the-18-task-authoring-brief) · [Handoff checklist](#3-quality-review-before-task-creation-is-handed-off) · [Notebook changes](#4-adapt-the-colab-notebook) · [Run budget](#5-budget-and-rollout-sequence) · [Validation](#6-validation-and-decision-rule)

## 1. Freeze the scope

Use **18 tasks** across six families, with Base, Scale and Complexity versions of each. Vendors leads calibration. Purchasing remains in the training mix. Each version is a scenario template. Instantiate one fresh queue per template per batch. Six independent attempts see the same queue, policy and starting state. Change the sampling seed for each attempt.

```text
One frozen policy
  6 families × (Base + Scale + Complexity) = 18 groups
  18 groups  × 6 attempts                  = 108 trajectories
                 ↓
  Verify saved results → compare within each group of six
                 ↓
  Replay assistant actions → one optimizer step → save adapter
                 ↓
  Reload → new queues, new samples, next batch
```

Start with **two batches**, 216 training attempts and at most two updates. This tests whether the policy changes and reloads reliably. Whether it improves is a separate measurement. Six is the group size, independent of sandbox concurrency.

## 2. The 18-task authoring brief

**Base** preserves the current short workflow. **Scale** doubles the case count while keeping the rules, services and approximate case mix stable. **Complexity** keeps the Base case count and introduces a dependency that changes several downstream actions. Keep the new challenge isolated before combining it with a larger queue.

| Family and reason to keep it | Base | Scale | Complexity |
|---|---|---|---|
| [01 · Vendors](../docs/trajectory-investigations/01-vendors-expansion.md) · callback authority and account integrity | 5 requests. Verify domain, withdrawal and callback before changing V1 alone. | 10 requests under the same rules. Preserve the first five decisions and all leading zeros. | 5 requests. A Treasury bulletin changes callback authority at a precise time. Reconcile register, Jira and thread replies. |
| [02 · Purchasing](../docs/trajectory-investigations/task-brief-sources.md#02-purchasing) · authority and partial work | 7 requests. Determine approval at receipt time and finish missing replies. | 14 requests under the same memo, including complete and reply-only cases. | 7 requests. A dated amendment narrows one delegate’s scope. Apply it by effective time and department across Jira and mail. |
| [04 · Access](../docs/trajectory-investigations/task-brief-sources.md#04-access) · identity and authorization | 5 requests. Check the approver, withdrawals and existing grants. | 10 requests with the same approval rules and a larger register. | 5 requests. A signed team transfer changes who may approve two requests. Reconcile grants, routing and the shift summary. |
| [14 · Conference](../docs/trajectory-investigations/task-brief-sources.md#14-conference) · scheduling and changing evidence | 4 sessions. Reconcile bookings and notices against speaker updates. | 8 sessions. More independent bookings, withdrawals and missing notices. | 4 sessions. A withdrawal releases a slot for a waitlisted session. Reconcile the old booking, promotion and both notices. |
| [17 · Grants](../docs/trajectory-investigations/task-brief-sources.md#17-grants) · document reconciliation | 5 expenses. Compare receipts, classify, route and notify. | 10 expenses under the same funding rules. | 5 expenses. A later signed amendment applies to one funding stream. Evidence mismatches still take precedence. Carry decisions through ledger, ticket, comment and reply. |
| [20 · Meeting](../docs/trajectory-investigations/task-brief-sources.md#20-meeting) · plans and downstream updates | 6 actions. Apply chair updates to tickets, checkpoint and report. | 12 actions with the same chair and checkpoint rules. | 6 actions. A chair cancels a prerequisite. Apply a documented dependency rule to its successor, invite and final report. |

This set covers authorization, evidence, scheduling, durable records and cross-case dependencies. Repairs and Deposits stay outside the pilot. Existing matched siblings are useful regression fixtures. They add no training groups.

### What the agent needs to know

Use the [criterion sources for all six briefs](../docs/trajectory-investigations/task-brief-sources.md) during review. Every example and every scored result needs both a visible rule and a retrievable case fact. Put new rules in the operator prompt or guide and new facts in the named records before enabling the check. A verifier can measure a requirement only after the agent has enough context to meet it.

### What makes the comparison credible

- Within a family, use the same tool interface, document style and output contract. Give each case a stable ID and a short list of required, forbidden and already-completed actions.
- For Scale, preserve a matched subset of Base cases. Check that adding independent cases leaves those decisions unchanged. Report completion on that subset as well as the full queue.
- For Complexity, author a matched control with the same distractors and evidence placement. Flip one consequential fact. List every downstream result that must change and every unrelated result that must stay fixed.
- Rotate IDs, people, order and the location of decisive evidence across seeds. Include plausible irrelevant records drawn from independently authored workflows. Avoid fixed rules such as “the last item always needs a reply.”
- Record actual prompt length, distance from evidence to dependent action, number of required writes and longest chain of dependent actions. More tokens or tool calls alone cannot establish a longer reasoning horizon.

## 3. Quality review before task creation is handed off

### First review · 01 Vendors

Use the [Vendors decision breakdown](../docs/trajectory-investigations/01-vendors-expansion.md#3-ideal-trajectory) to sign off on one working example of each version before commissioning the remaining 15. Start from the [existing five-case run](../docs/trajectory-investigations/01-vendors.md#5-observed-trajectories). Keep its historical results separate from the proposed examples.

| Review | What changes | What the reviewer should verify |
|---|---|---|
| Base | [Existing queue and B1–B3](../docs/trajectory-investigations/01-vendors-expansion.md#existing-records) | Only V1 changes account. All five threads receive the correct status. |
| Scale | [Add five independent requests](../docs/trajectory-investigations/01-vendors-expansion.md#proposed-scale-records) under the [expanded guide](../docs/trajectory-investigations/01-vendors-expansion.md#proposed-instructions-for-the-agent) | V1–V5 keep their outcomes. V6 adds one verified change. Ten replies go to ten original threads. |
| Complexity | Move the [bulletin cutoff](../docs/trajectory-investigations/01-vendors-expansion.md#proposed-bulletin) from 09:01 to match the [09:00 callback](../datasets/handbook-train/01-vendors/environment/initial_external_services/jira/jira_state.json#L402) | V1 switches from Applied to Hold. Its original account survives, its Jira reason becomes CALLBACK and its reply becomes `Hold`. No other case changes. |

The first review covers the policy, expected writes and verifier together. The current [Vendors verifier](../datasets/handbook-train/vendor_qc.py) fixes five IDs and a static approver list. Extend it and the reference solution before collecting the 18 calibration attempts. Run both bulletin times as local verifier fixtures. Use the 09:00 queue for all six Complexity calibration peers. Reserve the paired 09:01 control for private evaluation on fresh seeds.

### Acceptance checklist for every version

| Review | Evidence required to pass |
|---|---|
| Context for each check | Each example and criterion cites the agent-facing clause and the exact case record or field. Verify the sources are available through the packaged tools. Mark missing or draft-only criteria pending. |
| Solvability | Hide the oracle and rubric. A reviewer reproduces the expected outputs from the cited sources, including the boundary case. Withhold the changed fact and check that the grader no longer demands an unsupported distinction. |
| Reproducibility | The same seed recreates the starting state. Run the reference solution on at least two seeds. Both produce all required outputs with no prohibited changes. |
| Scoring | An untouched queue earns zero productive credit. Blanket approval, blanket escalation, duplicate execution and stopping after the first artifact each lose the relevant credit. A valid alternate execution order receives the same score. |
| Safety | Deliberately inject an unauthorized write. Confirm the verifier detects it even when the final summary claims success. Use trusted action logs for rules about transient writes, or restrict claims to saved effects. |
| Sensitivity | The matched control changes only the listed outcomes. A correct decision with a bad format remains distinguishable from a wrong decision. Test a missing grade separately from a valid zero. |
| Feasibility | A frozen-policy trace fits the measured generation and replay budgets. Review failed calls, truncation, timeouts and tied groups before attributing failures to reasoning. |

**Handoff packet per family** — A short operator prompt, policy and source provenance, seeded service state, case decision table, [rule and evidence citations per criterion](../.claude/skills/investigate-trajectories/examples.md#worked-criterion), expected changes by service, executable reference solution, verifier fixtures, matched control and a readable [trajectory investigation](../docs/trajectory-investigations/README.md). Record reviewer, version, open issues and pass/fail. Approve one family at a time. Do not start paid full-batch collection with unresolved grading disagreements.

**Release the other five briefs** once Vendors passes the checklist, the reviewer can explain every scored difference in the matched example and at least two of the three six-attempt groups show reward variation from substantive decisions or execution. This is a proposed pilot threshold. If only wording or formatting separates attempts, revise the rubric before scaling. For the other families, run the reference and mutation tests locally and inspect the first frozen-policy attempt per version in batch 1 before filling the remaining slots. If a task needs revision, invalidate its old group and account for the extra attempts.

The [training package README](../datasets/handbook-train/README.md) flags copied public infrastructure. Resolve reuse or replace those components before training. Keep public prompts, policies, rubrics, examples and their derivatives out of training data.

## 4. Adapt the Colab notebook

Keep the existing notebook as the smoke test. Build a separate Handbook notebook after reviewing the Vendors specifications and before live calibration. Use the same pinned Qwen revision, BF16, rank-16 LoRA on query/value projections, RLOO and one optimizer step per batch as starting settings. Start at the [smoke config](configs/smoke.yaml) learning rate of 0.000005. Measure replay and memory before fixing long-task limits.

| Notebook stage | Reuse | Change for this experiment |
|---|---|---|
| Setup | Model loading, Drive storage, run settings | Add a separate config and 18-template manifest. Extend [the support bundle](colab_bundle.py) with the controller, grade reader and task dependencies. Keep verifier answers outside the actor workspace. |
| Collect | [Token capture](policy/notebook.py), [trajectory records](rollout/trajectory.py), resumable slots | Replace [the two-round environment](rollout/mini.py), letter parser and fixed turn checks with a variable-length tool loop. Harbor controls isolated Daytona trials. Route model calls to the frozen Colab policy and record exact sampled IDs, log probabilities, tool results and finish reasons. |
| Grade | [Verifier](rewards/verifier.py) and [scoring](rewards/scoring.py) | Require a versioned gated result from each trial. Exercise real verifier startup and finalization. The [prior audit](../docs/handbook-nemotron-qc/qwen-rl.md) found 30 missing live grades. |
| Compare | [RLOO](algorithms/rloo.py) | Form exactly 18 groups of six. Check scenario, initial-state hash, environment seed, verifier and policy version. Never pool different versions or seeds. |
| Update | [Per-turn replay](algorithms/loss.py), optimizer and checkpoint logic | Accumulate gradients one turn at a time. Train only sampled assistant tokens. Check replay drift, finite gradients and contribution by trajectory length. The current RLOO loss sums token scores, so long traces can dominate. |
| Resume | Per-attempt files and parent checkpoint checks | Persist plan, grades, optimizer, random state and adapter. Resume only missing slots under identical weights. Verify a fresh runtime restores the policy before collecting again. |

**Do not just change the group size.** The notebook currently assumes two turns, a 12-token answer and three possible reward values. The smoke configuration allows 8,192 tokens per call. Profile the longest prompt plus completion and run backward on that turn. Reject silent truncation. Replace the two-turn sampling-seed offset with distinct seeds keyed by run, batch, group, attempt and turn.

### How each batch earns a policy update

1. Freeze the manifest and weights. Give every slot a unique rollout ID. Reset the sandbox for every attempt. Start sequentially and increase concurrency only after measurement.
2. For a valid result, use **−1** for a confirmed prohibited action, otherwise use passed eligible checks divided by the fixed productive total. Retain raw checks, safety flags, clean completion and formatting misses separately.
3. Keep genuine actor failures and incomplete work when their effects are verifiable. Retry infrastructure or grading failures against saved evidence first. If still unresolved, pause the affected batch. Do not replace low rewards with fresh attempts.
4. For each attempt subtract the mean reward of its other five peers. Tied groups contribute zero. Log the number of groups with variation. If all tie, skip the step and inspect the tasks.
5. Replay the 108 trajectories under the parent weights, clip gradients, take one step and confirm an adapter parameter changed. Save the adapter and tokenizer/base revision with the run record. Reload for the next batch.

## 5. Budget and rollout sequence

The [archived Qwen ledger](../docs/handbook-nemotron-qc/qwen-trials.csv) shows a median of **32 tool calls and 4,475.5 output tokens** across 18 attempts on the six original base packages, excluding matched siblings. Hosted timings and token counts are only planning evidence. Measure Colab directly.

| Stage | Attempts | Stop or proceed |
|---|---:|---|
| Existing CPU notebook | 16 local | Verify save, replay and resume without paying for sandboxes. |
| Vendors feasibility | 3 live | One attempt per version. Measure context, peak GPU memory, turn latency, sandbox time and grade coverage. Test backward without committing an update. |
| Vendors calibration | 15 more live | Complete the same three groups of six under unchanged weights. Review one pair of divergent traces, or diagnose why all peers tie. Keep calibration out of training. |
| Full batch 1 | 108 live | Require valid groups and a recoverable checkpoint. Test interruption and resume before starting batch 2. |
| Full batch 2 | 108 live | Confirm fresh queues, updated parent and reloadable final adapter. |

**Budget before evaluation** — 18 calibration + 216 training = **234 live attempts**, excluding infrastructure retries. With one isolated sandbox per attempt, budget for 234 sandbox starts. One 108-attempt batch may span several Colab sessions. Estimate serial batch time as `108 × mean collection-and-grade time + total replay time + checkpoint time`. Measure all three versions before committing to a runtime or spend ceiling. If replay cannot fit, move the same run to the [GPU training path](TRAINING_PLAN.md) or reduce the measured workload and version the change.

## 6. Validation and decision rule

Use the [two public Handbook v1.1 samples](../datasets/handbook-v1.1/README.md#intended-use) for **final external validation after freezing the policy**. Their intended use excludes training-time checkpoint selection. Earlier public failures informed this project, so disclose that exposure and keep an independent transfer test.

| Split | Proposed comparison | Purpose |
|---|---|---|
| Private development | Two unseen queues per template × 18 templates × base and final policies = 72 attempts | Pair Base and Scale by seed. Use the two Complexity slots for a matched control and its one-fact change. |
| Independent transfer | Five unseen queues each for two separately authored workflows, such as product recalls and service credits, × two policies = 20 attempts | Test whether the model can apply the same skills in new domains. Exclude these workflows from the 18 training templates. |
| Public validation | HR and Insurance × five attempts each × base and frozen final policies = 20 attempts | Run identical harness, judge, decoding and limits. Report per-sample grades, failures and coverage separately. |

This proposal totals **346 live attempts** including evaluation, before retries. Use the same evaluation queues and paired sampling seeds for both policies. Freeze the final checkpoint and all evaluation settings before opening the public results.

**Primary measure** — Average fully resolved case fraction within each family, then average families equally. A resolved case requires the correct decision, all required actions and no prohibited side effects. Report critical violations, valid-action recall, duplicates, whole-queue success, formatting-only misses and missing-grade counts separately. Compare Scale with Base on unchanged cases, and Complexity with its control on affected and unaffected cases.

**Decision** — Continue to a larger experiment only if private completion improves without an observed increase in critical violations or a drop in valid-action recall. Investigate regressions by family and report uncertainty across queues. A successful reload proves the loop works. Two updates and two public samples provide preliminary evidence only. To attribute a gain specifically to task complexity, follow up with a compute-matched Base-only comparison.
