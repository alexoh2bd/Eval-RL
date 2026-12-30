# Handbook · Four-family rollout handoff

## Current one-attempt run

The current config, [train-qwen3-5-9b-four-families.yaml](../configs/handbook/train-qwen3-5-9b-four-families.yaml), runs these eight task variants once:

```text
01-vendors                01-vendors-complexity
04-access                 04-access-complexity
14-conference             14-conference-complexity
20-meeting                20-meeting-complexity
```

The user has already started this run. Do not start a duplicate job. Its output is configured under `jobs/handbook/train-qwen3-5-9b-four-families/`. The config is an end-to-end task check with one attempt per variant; it is not a training batch and makes no adapter update.

After it finishes, retain the full job folder privately and check that each task variant has a result, an agent trajectory and verifier artifacts. Compare the exact task names to the config. Report infrastructure failures separately from valid agent attempts, including low scores. Keep the config, dataset and verifier revisions with the run record.

For the deterministic atomic criteria, use `datasets/handbook-train/verify.py` against saved trial directories after the run. The task RewardKit judge is a distinct semantic grader. Preserve both reports and include missing grades, vetoes and formatting misses in the handoff. This document intentionally does not report results for the active run.

## Later six-peer collection

The separate [rollout config](../configs/handbook/train-qwen3-5-9b-four-families-rollouts.yaml) requests six attempts for each of the eight variants (48 total), with concurrency one and a new job directory. It is for one frozen policy batch. Do not mix its results with the initial one-attempt check. Review and freeze the initial run and task revisions before starting that later collection.

The rollouts config is set up for the DAYJOB Harbor environment and the same OpenRouter Qwen 3.5 9B and RewardKit judge. Keep `OPENROUTER_API_KEY`, `OPENAI_API_KEY` and `DAYTONA_API_KEY` in the runtime's secret store. For Colab, use the repository's pinned `vendor/dayjob` Harbor environment from the repository root, mount private Drive storage for outputs, and use the command in the config header. The Colab notebook is a runbook and does not launch the current or later job by itself.

## Training limitation

The current Colab notebook and trainer do not yet consume the Harbor/OpenRouter rollout records. The trainer replays exact local model prompt/completion token IDs with the sampled token log probabilities. The current Harbor config stores provider-side trajectories. Text-only re-tokenization cannot produce a faithful replay record.

Training is ready only after a collector connects local trainable Qwen to the task/tool loop, records token-level samples and frozen-policy provenance, attaches grades to all 48 slots, and supports batch resume. Then verify replay drift and a backward pass without stepping before enabling one RLOO update. Store the adapter, optimizer and RNG state with the run manifest on Drive and reload from a fresh runtime before the next batch. See [COLAB_PLAN.md](COLAB_PLAN.md) for the workflow and blockers.
