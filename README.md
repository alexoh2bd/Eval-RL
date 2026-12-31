# evalLab

EvalLab studies how well language model agents follow detailed procedures while doing multi-step work. We run agents on [Harbor](https://github.com/laude-institute/harbor) tasks in the [HANDBOOK.md](https://surgehq.ai/benchmarks/handbook) format, inspect their trajectories, and score the outcomes with deterministic checks and rubric judges.

## HANDBOOK.md experiment

The current goal is to find out whether training on clear, realistic office procedures improves reliable work across tools. [HANDBOOK.md](https://surgehq.ai/benchmarks/handbook) is Surge AI’s long-context instruction-following benchmark. The [paper](https://arxiv.org/abs/2607.25398) describes the 65-task set. The two public samples and intended-use notes are in [datasets/handbook-v1.1/README.md](datasets/handbook-v1.1/README.md). On each task, the agent must read a handbook, reconcile evidence from email and Slack, update Jira and Calendar, and leave a usable handover.

The planned training set has four complex tasks: Vendors, Access, Meeting, and Relayforge HR. HR covers recruiting, onboarding, and offboarding. HR Crestwood is reserved as a separate validation set to check generalization and prevent leakage.

![Desk handbook task workspace showing instructions, files, and the Mail pane](docs/assets/handbook-desk.png)

*The Desk workspace lets reviewers work through a seeded task and inspect its source material and tool state.*

## Current progress

- The four task packages and Colab plan are in place. Vendors, Access, and Meeting have local reference checks; HR compiles and starts, but its full reference trajectory has not yet been replayed.
- HR currently scores 76/82 on the deterministic untouched-state checks. The remaining checks and a complete saved-state reference need review.
- The training code has configuration, trajectory, reward, RLOO, and VM setup pieces. Policy serving, rollout collection, optimization, checkpointing, and full orchestration remain to be built.
- Training is blocked until the copied Handbook runtime and prompt-template provenance is reviewed. See the data-boundary notes in the task guide.

## Next steps

1. Resolve the Handbook source-material and provenance review before collecting training data.
2. Replay the complete HR reference in the MCP environment and close the remaining deterministic checks.
3. Finish the training loop, then run the four-task experiment.
4. Evaluate the trained model on held-out HR Crestwood and compare it with the baseline.

## Start a Desk review

Python 3.12 or newer and Docker are needed for Handbook tasks.

```sh
uv sync
uv run python -m desk.serve
```

Open [http://127.0.0.1:8770](http://127.0.0.1:8770) and choose a task. Desk saves sessions under `jobs/desk/`. See the Handbook task guide for offline grading and full evaluation instructions.

## Project guide

| Area | Start here |
|---|---|
| HANDBOOK.md benchmark, public samples, intended use | [datasets/handbook-v1.1/README.md](datasets/handbook-v1.1/README.md), [leaderboard](https://surgehq.ai/benchmarks/handbook), [paper](https://arxiv.org/abs/2607.25398) |
| Handbook tasks, scoring, task building, data boundaries | [datasets/handbook-train/README.md](datasets/handbook-train/README.md) |
| Experiment plan, Colab runbook, training implementation | [train/COLAB_PLAN.md](train/COLAB_PLAN.md), [train/HANDBOOK_RUN.md](train/HANDBOOK_RUN.md), [train/README.md](train/README.md) |
| Training subagent instructions | [train/HANDBOOK_SUBAGENT.md](train/HANDBOOK_SUBAGENT.md) |
| Harbor and verifier configurations | [configs/README.md](configs/README.md) |
| Procedural-memory study | [`procmem/`](procmem/) |
| Jev trajectory evaluation | [docs/authority-evaluation-rubric.md](docs/authority-evaluation-rubric.md), [docs/jev-widened-evidence.md](docs/jev-widened-evidence.md) |
| Trajectory import, scans, and result browsing | [`evallab/`](evallab/), [`dashboard/`](dashboard/), [metrics/README.md](metrics/README.md) |
| Retrieval study | [docs/retrieval-arms.md](docs/retrieval-arms.md) |

## Development

Install the project and run the repository tests with:

```sh
uv sync
uv run python -m pytest tests
```

The Handbook task directories have their own validation commands and requirements. Use the linked task guide rather than running pytest over all of `datasets/`.
