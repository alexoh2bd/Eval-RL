# Google Colab plan · Four Handbook families

## Current experiment

The experiment has four families, each with a Base and Complexity task:

| Family | Base | Complexity |
|---|---|---|
| Vendors | `01-vendors` | `01-vendors-complexity` |
| Access | `04-access` | `04-access-complexity` |
| Conference | `14-conference` | `14-conference-complexity` |
| Meeting | `20-meeting` | `20-meeting-complexity` |

The active config, [train-qwen3-5-9b-four-families.yaml](../configs/handbook/train-qwen3-5-9b-four-families.yaml), has `n_attempts: 1`: eight one-off task runs for the initial end-to-end check. It is not the six-sample rollout batch and it does not train an adapter. Let that run finish in the environment where it was started. Do not launch the same config from Colab.

The config writes under `jobs/handbook/train-qwen3-5-9b-four-families/`. Keep the whole job directory private. It contains benchmark trajectories and may contain API details. After the run finishes, record the job ID, config revision and task-level result for each of the eight task names. Use the saved verifier artifacts to diagnose failures; do not treat an LLM summary alone as the score.

## Colab's role

Colab is intended to hold the later rollout and training artifacts on Drive and, once the collector is ready, provide a GPU for Qwen LoRA updates. It should not hold secrets in notebook source or output. Add `OPENROUTER_API_KEY`, `OPENAI_API_KEY` and `DAYTONA_API_KEY` as Colab secrets and read them at runtime. Keep notebooks, configs and reports free of key values.

For the future rollout batch, use [train-qwen3-5-9b-four-families-rollouts.yaml](../configs/handbook/train-qwen3-5-9b-four-families-rollouts.yaml). It freezes the same model and task set, requests six attempts for each of the eight task variants, limits concurrency to one, and writes to a separate job directory. That is 48 candidate trajectories for one policy batch. Keep the policy fixed across all 48 and preserve the individual attempt folders and verifier outputs. Do not mix the initial eight-task check into the six-peer groups.

Use the repo's pinned DAYJOB Harbor installation for these configs. In Colab, place the repository in the runtime, install the matching `vendor/dayjob` environment, mount Drive, and set the three secrets in the process environment. Then run the command shown in the rollout config from the repository root. The live launch is intentionally a manual action after the current run has been reviewed.

## Training readiness

The training adapter path is not ready to consume those Harbor rollouts. Harbor calls Qwen through OpenRouter and saves provider-side trajectory records. `train/handbook/update.py` instead replays exact prompt and completion token IDs with the original per-token log probabilities from the same local Hugging Face policy. Re-tokenizing provider text later does not recreate those sampling records. The old `handbook_colab.ipynb` is a Vendors callback pilot and must not be used for this four-family experiment.

Before training, implement and review a collector that samples from the trainable Qwen policy, records exact token IDs and old log probabilities, attaches each attempt to its task, initial-state hash, frozen policy ID and deterministic grade, and stores complete resumable batches on Drive. Connect its tool-use loop to all eight task variants. Then verify that an untouched replay has acceptable log-probability drift, run a no-step backward pass, and only then enable the optimizer. Do not train directly on the current OpenRouter run output.

The intended batch shape is:

```text
one frozen policy
  8 task variants × 6 independent attempts = 48 trajectories
  saved trajectories + deterministic/LLM grades
       ↓ validate provenance, completeness, and reward variation
  one RLOO update, then save adapter + optimizer + RNG + manifest
       ↓ reload in a fresh runtime before collecting the next batch
```

Run one training batch at a time. A missing or interrupted slot pauses that batch; it is not replaced with a new sample after seeing rewards. Keep low-scoring agent attempts when their actions and grades are valid. Retry only infrastructure or grading failures against the saved evidence.

## Evaluation and reporting

Use `datasets/handbook-train/verify.py` against saved trial directories for the deterministic criterion checks. The task's RewardKit judge remains a separate semantic check. Report both, including eligible criteria, vetoes, missing grades and formatting misses. For model comparisons, freeze the final adapter first and use fresh matched queues. The public Handbook v1.1 samples are final external validation only; they are not training data or checkpoint-selection data.

Report per-family resolved-case fraction, critical violations, duplicate outcomes, valid-action recall and formatting-only misses. Compare each Base queue with its matched Complexity case and keep unaffected cases visible. Include policy/checkpoint ID, base model revision, config hash, task revision, verifier revision, seeds, token counts, wall time, GPU peak memory and failed/retried slot IDs.

## Outstanding implementation work

- Connect the trainable local Qwen policy to the Harbor task/tool interaction loop and capture replayable token-level samples.
- Add batch-grade ingestion, provenance checks and resumable six-peer RLOO groups for the eight current task variants.
- Replace the old Vendors-only [handbook_colab.ipynb](handbook_colab.ipynb) workflow with the reviewed collector/trainer flow once those integrations exist.
- Measure Colab memory and replay cost on the longest task before setting a batch runtime estimate.

Until those items are complete, Colab can host artifacts and serve as the future GPU target, but the 48-rollout batch cannot be turned into a verified policy update by the current notebook.
