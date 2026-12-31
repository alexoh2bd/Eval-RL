# Google Colab plan · Four complexity tasks

## Current experiment

Train on four independently authored workplace queues. The initial check uses one attempt per task. A subsequent batch has six independent attempts per task under one frozen policy.

| Training task | What the queue tests | Check | Batch |
|---|---|---:|---:|
| `01-vendors-complexity` | Vendor callbacks, ledger reconciliation and threaded replies | 1 | 6 |
| `04-access-complexity` | Timestamped authority, register decisions and Jira handoffs | 1 | 6 |
| `20-meeting-complexity` | Chair updates, dependencies and invitations | 1 | 6 |
| [`21-hr-complexity`](../datasets/handbook-train/_source/21-hr-complexity/PLAN.md) | Recruiting, onboarding and departures at Relayforge | 1 | 6 |
| **Total** | | **4** | **24** |

The HR package is compiled. Wait for the data review below before launching either job. Conference and all Base runs are retired from this experiment. Retain historical runs separately for reproducibility. Exclude their attempts from training and comparisons.

## Training data boundary

Reserve **HR Crestwood** for final external validation after freezing the adapter, prompts, tools and evaluation protocol. Use independently authored development queues to make all training and checkpoint decisions. The [published intended use](../datasets/handbook-v1.1/README.md#intended-use) also excludes derived material from training.

- Design Relayforge from ordinary workplace operations. Keep public scenarios, handbooks, messages, supporting files, solutions, rubrics, outputs and paraphrases out of authoring inputs, demonstrations, retrieval indexes, rewards and training traces. A different company name or a few edited rules would still risk leakage.
- Audit all four packages before collection. The current [builder](../datasets/handbook-train/build.py) reads the sample Dockerfile, base environment, runner and prompt template from the Crestwood directory. Inventory those dependencies, establish independent or permitted sources for shared tooling and replace any sample-derived content before training. Document provenance for the actual runtime, fixtures, prompts and graders. The current packages have not passed this review.
- Allowlist the four training IDs and their reviewed file hashes. Inspect actor-visible files and tool responses for unexpected fixtures. Keep private answers and grader inputs outside actor context. Reject traces of unknown origin. Keep validation storage, logs and credentials separate from the collector.
- Run Crestwood only after the freeze. Report validation scores separately. Do not feed its traces, errors or grades into tuning, selection or subsequent training batches.

## Subagent execution in Colab

Use a dedicated subagent for the Harbor jobs. The [subagent handoff](HANDBOOK_SUBAGENT.md) contains the exact allowlist, commands, stop points, and reporting format. The subagent may run the four-task check after provenance review is approved. It must return the four results and deterministic reports for review before starting the rollout batch. Start the 24-attempt batch only after the task files, verifier and policy are frozen and the user approves that stage. Keep credentials in Colab secrets and all outputs in the private Drive folder.

The notebook is a runbook and does not launch jobs. It passes run commands to the delegated subagent. Do not read or score HR Crestwood during either stage.

## Collection and training readiness

Use the [run handoff](HANDBOOK_RUN.md) for the separate four-attempt check and 24-attempt Harbor collection. Preserve trial directories, task revisions and verifier outputs privately on Drive. The [Colab notebook](handbook_colab.ipynb) is a runbook. Store credentials in Colab secrets.

Harbor calls Qwen through OpenRouter. Those jobs evaluate and collect provider trajectories. They do not update model weights. The [local trainer](handbook/update.py) requires exact prompt and completion token IDs and original per-token log probabilities from the trainable policy. Re-tokenizing provider text cannot recover those values. Training requires separate collection with the local policy.

1. Connect local Qwen to the same task and tool loop. Record tokens, old log probabilities, policy ID, initial-state hash, sampling seed, task and verifier revisions for each attempt.
2. Freeze one policy for 24 attempts. Keep the same initial state within each six-attempt group. Save deterministic and semantic grades and retain valid low scores. Pause on missing slots and retry infrastructure or grading failures without resampling based on reward.
3. Check group completeness, provenance, reward variation and replay drift. Measure memory on the longest task and test a backward pass without stepping.
4. Apply one RLOO update only after those checks. Save adapter, optimizer, RNG and manifest together. Reload them in a fresh runtime before the next batch.

## Evaluation and reporting

Use [verify.py](../datasets/handbook-train/verify.py) on saved trial directories for deterministic checks. Preserve the RewardKit judge report separately. Report resolved cases, critical violations, duplicate outcomes, valid-action recall, formatting misses, missing grades and vetoes per task. For HR, break out recruiting, onboarding and offboarding. Compare frozen policies on the same fresh internal queues.

Include model and checkpoint revisions, config hash, task and verifier revisions, seeds, token counts, wall time, peak GPU memory and failed or retried slot IDs. The local collector, resumable grade ingestion and replay checks remain implementation work.
