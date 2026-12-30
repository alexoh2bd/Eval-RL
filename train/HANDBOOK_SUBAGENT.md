# Colab subagent handoff · Handbook complexity runs

Use this as the task brief for a dedicated subagent that can access the repository and the active Colab runtime. The assigned subagent runs the Harbor evaluation and rollout collection stages. These provider jobs do not update model weights.

## Scope

Use exactly these four tasks in both run configs

- `01-vendors-complexity`
- `04-access-complexity`
- `20-meeting-complexity`
- `21-hr-complexity`

Do not add Conference or Base tasks. Do not change task files, criteria, configs, or the policy during a run. Keep HR Crestwood isolated until final validation after the training policy is frozen.

## Before the first run

1. Read the [Colab plan](COLAB_PLAN.md), [run handoff](HANDBOOK_RUN.md), both config files, and the task package revisions.
2. Confirm the training-data provenance review is approved. The plan currently identifies shared runtime provenance that still needs review. If approval is not recorded, stop before launching Harbor and report the blocker.
3. Confirm the repository is at the approved revision and both configs resolve exactly the four IDs above. Keep the task and config hashes with the run report.
4. Confirm the active Colab runtime has the pinned DAYJOB Harbor environment and the private Drive output location. Read `OPENROUTER_API_KEY`, `OPENAI_API_KEY`, and `DAYTONA_API_KEY` from Colab secrets and pass them to the Harbor process through its environment. Never print, save, or paste secret values into notebook output or the handoff.

## Stage A · One check per task

Run from the repository root

```sh
PYTHONPATH="$PWD" vendor/dayjob/.venv/bin/harbor run \
  -c configs/handbook/train-qwen3-5-9b-four-families.yaml
```

This stage starts four trials at concurrency four. It is an environment and scoring check. It does not update the policy.

For every trial, run the deterministic report

```sh
uv run python datasets/handbook-train/verify.py --trial <trial_dir>
```

Preserve the job ID, all four task IDs, trial paths, config and task hashes, deterministic report, RewardKit report, failures and retry details in the private Drive run folder. Report the results by task and stop for user review. Do not start Stage B until the user approves it.

## Stage B · Frozen-policy rollout collection

Start only after the check results are reviewed, the four tasks and verifier are frozen, the policy revision is recorded, and the user approves rollout collection. Run

```sh
PYTHONPATH="$PWD" vendor/dayjob/.venv/bin/harbor run \
  -c configs/handbook/train-qwen3-5-9b-four-families-rollouts.yaml
```

The config requests six attempts per task at concurrency one, for 24 attempts total. Keep all six attempts within each task group on the same initial state and policy revision. Preserve valid low scores. Retry only infrastructure or grading failures, recording each missing or retried slot. Do not select or resample attempts by reward.

Run `verify.py` for every saved trial. Report completed slots, scores, deterministic and semantic grades, retries, wall time, and artifact paths. Copy the reports and trajectories to private Drive storage. Do not feed provider trajectories into the local trainer as token-level training data.

## Stop conditions

Stop and report if a task or config hash changes, a required task is missing, the data review is not approved, validation data appears in the run, or credentials would be exposed in output. Do not inspect, grade, or use HR Crestwood traces during the training runs.

After Stage B, report the collection only. The local RLOO training path still needs exact local-policy token IDs and log probabilities, replay checks, and a completed trainer workflow. Do not claim that the Harbor rollout run trained or updated the model.
