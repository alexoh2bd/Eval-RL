# Handbook · Complexity rollout handoff

The [experiment plan](COLAB_PLAN.md) covers Vendors, Access, Meeting and [Relayforge HR](../datasets/handbook-train/_source/21-hr-complexity/PLAN.md). **Hold both jobs** until the training data review is complete. A dedicated Colab subagent follows [HANDBOOK_SUBAGENT.md](HANDBOOK_SUBAGENT.md). Keep any previous runs in their original private directories.

| Stage | Harbor config | Attempts | Output under `jobs/handbook/` |
|---|---|---:|---|
| End-to-end check | [One per task](../configs/handbook/train-qwen3-5-9b-four-families.yaml) | 4 | `train-qwen3-5-9b-complexity-check/` |
| Frozen-policy collection | [Six per task](../configs/handbook/train-qwen3-5-9b-four-families-rollouts.yaml) | 24 | `train-qwen3-5-9b-complexity-rollouts/` |

1. Verify both configs resolve exactly `01-vendors-complexity`, `04-access-complexity`, `20-meeting-complexity` and `21-hr-complexity`. Each has its own required dataset filter so a missing package stops resolution. Keep HR Crestwood isolated for final validation.
2. After the training-data review is approved, delegate the check stage to the Colab subagent. It uses the pinned DAYJOB Harbor environment, Qwen 3.5 9B via OpenRouter and the RewardKit judge. Put `OPENROUTER_API_KEY`, `OPENAI_API_KEY` and `DAYTONA_API_KEY` in Colab secrets.
3. Inspect all four check attempts before freezing the task revisions for collection. Preserve each result, agent trajectory and verifier artifacts privately. Record failures separately from low scores. Run `datasets/handbook-train/verify.py --trial <trial_dir>` for the deterministic report alongside the semantic grade.
4. After the task files, verifier and policy are frozen and the user approves the rollout stage, delegate six attempts per task at concurrency one. Keep the check and historical jobs out of these groups. Save job IDs, config and task revisions, and missing or retried slots with the batch.

The provider trajectories support evaluation. The [local training workflow](COLAB_PLAN.md#collection-and-training-readiness) still needs token-level collection and replay verification before a policy update.
