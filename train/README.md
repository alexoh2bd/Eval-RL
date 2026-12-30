# Qwen 3.5 9B training loop

The [Handbook experiment](COLAB_PLAN.md) plans four complexity tasks covering
Vendors, Access, Meeting and [Relayforge HR](../datasets/handbook-train/_source/21-hr-complexity/PLAN.md).
The [run handoff](HANDBOOK_RUN.md) covers the four-attempt check, the later
24-attempt batch and the remaining training work. A dedicated [Colab subagent](HANDBOOK_SUBAGENT.md)
executes the Harbor stages after the data review. The [Handbook notebook](handbook_colab.ipynb) is a manual runbook. The Vendors
callback pilot and original [smoke notebook](colab.ipynb) are historical workflows.

## Try the contracts

Run these commands from the repository root with Python 3.12 and uv. The
environment and lockfile live inside `train/`.

```sh
uv sync --project train --locked --python 3.12
uv run --project train --locked python -m pytest train/tests -q
uv run --project train --locked python -c 'from train.config import load_config; print(load_config("train/configs/smoke.yaml").rollouts_per_batch)'
```

The last command prints **8**. Two tasks each get four independent attempts,
with up to four sandboxes active at once. Two batches would collect 16 attempts
if all are valid on the first try. These commands only read settings and run
synthetic tests. They require no model weights or credentials.

## Read in this order

1. [Smoke experiment](configs/smoke.yaml) explains each setting.
2. [Configuration](config.py) validates the settings. [The config tests](tests/test_config.py)
   show the difference between worker count and batch size.
3. [Trajectory contract](rollout/trajectory.py) defines a model call and a
   full attempt. [The round-trip test](tests/test_trajectory.py) shows how
   to construct, save and reload multi-turn records.
4. [Verification](rewards/verifier.py) and [scoring](rewards/scoring.py)
   describe the next two assignments.

## Data flow

```text
TrainConfig → fixed policy → sandbox attempts → evidence and trajectories
           → verifier → grouped rewards → advantages → adapter update
           → checkpoint → reload for the next batch
```

One **Turn** stores the actual prompt and completion token IDs from a single
inference call, with one log probability per generated token. Tool output is
an observation. When it reappears in a later prompt it stays outside that
turn's training targets.

One **Trajectory** contains the ordered turns from one sandbox. Its
`policy_version` identifies the sampling weights. Peers share a task, group,
environment seed and policy version, with independent sampling seeds.
A completed attempt may still be waiting for its grade. `None` represents an
absent reward and `0.0` represents a real grade.

Use `save_trajectories(records, path)` to replace a batch JSONL file and
`load_trajectories(path)` to validate it. Create the parent directory first.
Keep local experiment artifacts under the ignored `train/runs/` directory.

## Implementation checklist

Each planned module documents its dependencies, inputs, outputs and a check
to perform before moving on. Start with one file and its tests.

- [x] 0 · Load and validate the smoke experiment in `config.py`.
- [x] 1 · Validate turns, trajectories and JSONL in `rollout/trajectory.py`.
- [x] 2a · Load Harbor atomic, compound, and gated artifacts in `rewards/verifier.py`.
- [x] 2b · Score verified results in `rewards/scoring.py` and test missing grades.
- [x] 3 · Compute leave-one-out advantages in `algorithms/rloo.py` on CPU.
- [x] 4 · Provision and stop one VM with `infra/`. Load the base in `policy/model.py`.
- [ ] 5 · Serve one policy in `policy/server.py` and capture calls in `rollout/client.py`.
- [ ] 6 · Run one isolated attempt with `rollout/sandbox.py`.
- [ ] 7 · Collect parallel groups in `rollout/collector.py`.
- [ ] 8 · Test `algorithms/loss.py`, then build batches and one optimizer step in `trainer/`.
- [ ] 9 · Save and reload the adapter with `policy/checkpoint.py`.
- [ ] 10 · Combine recovery, metrics and two batches in `orchestration/` and `main.py`.
- [ ] Compare GRPO in `algorithms/grpo.py` once the RLOO loop works.

## Next small task

Start in [rloo.py](algorithms/rloo.py). Compute leave-one-out advantages from
the rewards `score()` writes. Missing grades stay out of the group mean.
