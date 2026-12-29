# Vendors pilot · Local results and Colab launch

**Local checks passed. Live calibration is pending.** The [Handbook notebook](handbook_colab.ipynb) runs the first review in the [Colab plan](COLAB_PLAN.md). The smoke notebook remains independent. This run produced zero Qwen samples and no trained Qwen adapter.

## What ran

| Check | Result |
|---|---|
| Original smoke notebook | 16 CPU attempts, two optimizer steps and a successful reload |
| [Operator reference](handbook/reference.py) | All 12 queues passed using the same tools exposed to the agent. All untouched queues scored zero. |
| [CPU rehearsal](handbook/rehearse.py) | Two batches of 108 synthetic trajectories. Both updates changed toy weights. Maximum replay drift was zero. A repeat loaded both checkpoints and generated zero new trajectories. |
| [Scheduler](handbook/plan.py) | 346 unique planned slots. The three feasibility IDs recur within the 18 calibration slots. Training reserves 216 slots and evaluation reserves 112. |
| Local tests | 76 tests and six subtests passed with PyTorch. The packaged notebook also ran from the extracted support zip. |

The synthetic trajectories have one to three turns and one to six sampled tokens. They test bookkeeping, gradients and recovery. They provide no measurement of long-context performance, memory demand or learning on office tasks.

## What changes in Vendors

| Seed | Base | Scale | Complexity at 09:00 UTC | Control at 09:01 UTC | Only affected case |
|---|---|---|---|---|---|
| 0 | 14/14 | 28/28 | 14/14 | 14/14 | V1 |
| 41 | 14/14 | 28/28 | 14/14 | 14/14 | V2 |
| 42 | 14/14 | 28/28 | 14/14 | 14/14 | V3 |

The scores above are reference solutions. In the [seed-zero example](../docs/trajectory-investigations/01-vendors-expansion.md#one-minute-changes-three-outputs), Trey verifies 1101 at 09:00. With the 09:01 cutoff the operator saves 1101, marks V1 Applied and replies Applied. Moving the cutoff back one minute leaves 0101 in the register, adds CALLBACK to the held ticket and changes the reply to Hold. The paired checks confirm the remaining cases stay fixed.

Each generated task includes a reviewer-only `review.md` with row-level links to the guide, applicable bulletin, workbook ID, message numbers and Jira comments. The agent sees the instructions and dedicated [office tools](handbook/tools.py). The checker reads saved effects. It cannot establish whether someone temporarily changed and restored a protected field.

The [mutation tests](tests/test_handbook_runtime.py) cover blanket approval and holds, stopping after the account write, duplicate mail, an extra label, wrong decisions, a formatting miss and alternate order. A missing bulletin stops grading. During integration, tool-level testing found duplicate mail IDs after a withdrawal. A single sequence now assigns IDs to requests and cancellations.

## Run the pilot

From the repository root, build the upload and run the reference checks.

```sh
uv run --project train --locked python -m train.colab_bundle --handbook
uv run --project train --locked python -m train.handbook.preflight
uv run --project train --locked python -m pytest train/tests -q
```

The lightweight training environment skips PyTorch tests when PyTorch is absent. For the synthetic replay, use the local PyTorch environment or Colab's CPU runtime. Run `python -m train.handbook.rehearse train/runs/handbook-rehearsal` twice to check recovery.

1. Open [handbook_colab.ipynb](handbook_colab.ipynb) in Colab. Leave `STAGE = "local"` and upload `train/runs/handbook-support.zip` when prompted. The zip excludes the public benchmark, its service stack and its judge.
2. For billable feasibility, select a BF16 GPU, enable the Colab secret `DAYTONA_API_KEY`, choose a fresh run name and set `STAGE = "feasibility"`. The notebook uses Harbor's Daytona environment and a separate Python tool process in each trial. The local environment constructor was checked. The remote image build, file transfer, Qwen inference and GPU backward passes remain untested.
3. Inspect the three attempts before setting `STAGE = "calibration"` with the same run name. Check peak memory, elapsed time, token counts, errors and replay drift. The provisional limits are 32,768 context tokens, 512 generated tokens per call, 80 turns and a 0.1 absolute log-probability drift threshold. Version any changes under a new run name. An interrupted trial without a complete snapshot pauses collection for inspection.
4. Calibration adds 15 attempts and stops. Review the saved traces and verifier reports for substantive variation in at least two of three groups. Keep calibration out of policy updates. The other five families have authoring briefs and schedule entries only. Live training, independent transfer and public evaluation remain pending the review.

Local artifacts under `train/runs/` are ignored by Git. This checkout contains the upload zip, `vendor-reference-results.json`, seed-zero examples in `vendors-review/`, all planned slots in `vendors-01-dry/schedule.json` and synthetic metrics in `handbook-rehearsal/`. Drive uses a separate run directory for live attempts.
