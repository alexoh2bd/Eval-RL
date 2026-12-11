# RLVR literature review and executable dataset plan

Research date: 2026-11-04. This is a targeted primary-source review, not an exhaustive novelty review. Published results below belong to their authors and have not been reproduced locally. No dataset has been downloaded or qualified by this review.

## Assessment

Executable agent training environments, sparse outcome rewards, difficulty-aware sampling, and finer-grained credit assignment are established research directions. Recovery training from terminal failure states is also directly covered by recent work. Our proposed experiment is valuable for learning and replication, but should not be presented as a new general method.

A narrower empirical question remains useful: does an evidence-grounded diagnosis of tool/context failures select a more effective recovery curriculum than random or difficulty-matched selection under the same compute budget? Novelty for that exact formulation is unconfirmed. Recent preprints are close prior work, not settled universal evidence.

## Closest primary sources

| Work | Relevant contribution | Implication |
| --- | --- | --- |
| OpenThoughts-Agent-v1-RL dataset card | Approximately 720 executable nl2bash tasks with instructions, environments, and verifiers | Candidate small-task starting pool; inspect actual artifacts before adoption |
| CLI-Gym, February 2026 | Creates environment-repair tasks by inverting healthy runtime environments | Reuse its environment-inversion idea for known-solvable recovery tasks |
| TerminalTraj, February 2026, revised July | Docker-aligned task and verified trajectory generation | Distinguish released training traces from runnable environments needed for RL |
| SWE-Gym / R2E-Gym / SWE-smith | Executable repository tasks and scalable synthetic data construction | Strong models for dataset engineering; heavier than the initial terminal microtask pilot |
| DAPO, 2025 | Dynamic sampling and other fixes for large-scale group-relative RL | Track zero-variance groups, truncation, and real sampling cost |
| Dr. GRPO, 2025 | Analyzes response-length and reward-normalization biases | Log length and specify the exact loss/normalization rather than saying only GRPO |
| GiGPO, NeurIPS 2025 | Episode and step advantages using shared-state groups | Fine-grained credit need not require a learned judge |
| ReTerm, October 2026 preprint | Recovery demonstrations and GRPO continuations from self-generated terminal failure states | Very close prior art for our recovery/subtask proposal |
| When Terminal-Agent Training Stalls, October 2026 preprint | Studies solvability, harness failures, and reward alignment in generated terminal training tasks | Dataset validity and student-specific difficulty are central, already recognized problems |
| GACA, September 2026 preprint | Adaptive combination of step and episode advantages using a likelihood-based proxy | Related uncertainty/credit work; token surprise is not itself calibrated task uncertainty |

The OpenThoughts-Agent June 2026 data-recipe paper provides broader SFT data-curation evidence; do not conflate its 100K-example training collection with the separate approximately 720-task v1 RL release.

## Candidate pool and admission process

First inspect 20–30 OpenThoughts-Agent-v1-RL tasks. Select only tasks whose images, dependencies, verifiers, permissions, and protocol are usable. Run an oracle, no-op, plausible wrong outputs, and valid alternative solutions. Keep rejected tasks and reasons in the manifest. A public dataset card does not establish that all artifacts are usable or that a repository license covers every upstream asset.

If enough tasks qualify, use the pool for initial student calibration. If not, author a small independently specified seed set. Use CLI-Gym-style inversion for the recovery extension: start from a working local environment, deliberately break one known prerequisite, and verify that the documented repair restores intended behavior. Avoid network dependencies and large images in the $70 pilot.

The actual RL dataset consists of reproducible initial environments and reward specifications. Student trajectories are generated during training. Teacher demonstrations are an optional SFT layer, not a substitute for executable RL tasks.

Each manifest row should include task ID, family, source/revision/license references, split, image digest, input-state seed, instruction hash, verifier hash, oracle outcome, negative-control outcomes, allowed tools, environment variant, limits, and student calibration counts. Recovery rows additionally require the pre-verifier snapshot or deterministic state reconstruction, inherited observation history, and parent task/rollout provenance. Store episode policy revision, action-token masks, log probabilities, terminal reward, raw verifier evidence, cost, and infrastructure status separately.

Split by task family/repository before generating mutations, trajectories, or recovery states. All descendants remain in their parent's split. Keep Terminal-Bench and its derivatives outside training.

## Reward probing before optimization

1. **Validity:** compare reward against blinded independent assessments and controlled corruptions. Estimate acceptance precision, false positives/negatives, and abstentions. Do not validate a verifier only with examples generated from its own tests.
2. **Repeatability:** grade an identical restored final state multiple times. Track verdict changes and environment failures independently.
3. **Learnability:** generate four student attempts on each initial task instance. Track all-zero, all-one, and mixed-reward groups, success rates, output length, truncations, invalid actions, and costs. Four attempts are a cheap screen, not a precise difficulty estimate; retain uncertainty and recheck boundary cases.
4. **Ranking quality:** compare reward ordering with independent correctness. For binary reward, measure valid-versus-invalid separation; for partial credit, test whether plausible progress outranks shortcuts and cosmetic changes.
5. **Optimization validity:** compare training reward against independent held-out completion as training proceeds. Rising reward with flat or falling independent correctness calls for a verifier/selection audit.

For independent Bernoulli successes of probability p, a size-G group has mixed rewards with probability 1 - p^G - (1-p)^G. With G=4 this is 87.5% at p=0.5 but approximately 3.94% at p=0.01. This is an explanatory model, not a reliable estimate from four observed samples; rollout correlations and task variation affect it. Reward variance is not a measure of verifier trustworthiness.

Use these probes to decide the intervention: invalid reward -> repair verification; all-zero tasks -> check harness, capability, and easier instances; all-one tasks -> reduce sampling or increase difficulty; excessive length -> inspect truncation and loss normalization. Do not simultaneously change the reward, sampler, and optimizer in the first comparison. Filtering zero-variance groups still consumes generation compute and changes the training distribution.

## Focused experiment

Build matched tool/context variants and known recovery states from training-only tasks. Use identical student initialization and executable outcome rewards throughout.

- Baseline: sample ordinary complete tasks.
- Recovery baseline: add randomly sampled valid recovery tasks.
- Proposed selection: add diagnosis-selected recovery tasks, matching recovery difficulty and generation-token budget to the recovery baseline.

Start with the two recovery curricula if the budget cannot support all arms; describe it as a selection study. Account for diagnostic API cost, candidate-generation cost, discarded rollouts, and environment compute. Hold out families and perturbation patterns. Primary endpoint: complete-task success from the original starting state. Recovery-state success alone can improve without helping end-to-end behavior.

On the $70 budget, prioritize dataset admission, verifier probes, and a reproducible training smoke test. A successful multi-seed training claim requires additional measured compute. A report on which task/reward failures block GRPO is useful even if training gains are inconclusive.

## Reading and artifact links

1. OpenThoughts-Agent RL card: https://huggingface.co/datasets/open-thoughts/OpenThoughts-Agent-v1-RL
2. CLI-Gym paper and implementation: https://arxiv.org/abs/2602.10999 and https://github.com/LiberCoders/CLI-Gym
3. TerminalTraj: https://arxiv.org/abs/2602.01244 and https://huggingface.co/datasets/m-a-p/TerminalTraj-5k-instances
4. SWE-Gym: https://nlp.cs.berkeley.edu/pubs/Pan-Wang-Neubig-Jaitly-Ji-Suhr-Zhang_2025_SWEGym_paper.pdf
5. R2E-Gym: https://arxiv.org/abs/2504.07164
6. SWE-smith: https://arxiv.org/abs/2504.21798
7. DAPO: https://arxiv.org/abs/2503.14476
8. Dr. GRPO: https://arxiv.org/abs/2503.20783
9. GiGPO: https://proceedings.nips.cc/paper_files/paper/2025/hash/420c9f777c0b4f78d515e53cf74d58b2-Abstract-Conference.html
10. ReTerm: https://arxiv.org/abs/2610.18484 and https://github.com/twothsnd/ReTerm
11. When Terminal-Agent Training Stalls: https://arxiv.org/abs/2610.02405
12. GACA: https://arxiv.org/abs/2609.12424
13. OpenThoughts-Agent data-recipe paper: https://arxiv.org/abs/2606.24855
