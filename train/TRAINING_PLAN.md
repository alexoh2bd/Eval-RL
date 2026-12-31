# Qwen 3.5 9B · From a Harbor trial to two RLOO updates

The first experiment should answer one question. **Can we trace a change in
Qwen's behavior back to a specific batch of verified sandbox actions, then
collect the next batch with the updated weights?**

Run one GPU in two phases. During collection, vLLM serves a fixed policy to
parallel Harbor trials on Daytona. During training, PyTorch replays the
recorded model calls and updates a LoRA adapter. A saved batch connects the
phases, so you can debug the trainer without paying to rerun the sandboxes.

The first milestone is a reproducible policy change. Assess whether the
model gets better in a later experiment with held-out tasks and more samples.

## Where to start

This guide uses the ten steps numbered **0–9** from the revised roadmap.
Some module comments use the earlier numbering. Follow the linked files
and acceptance checks below when assigning work.

| Step | Deliverable | Starting point | Hardware |
|---|---|---|---|
| 0 | Reproducible experiment settings | Config loader exists | CPU |
| 1 | Replayable model calls | Trajectory schema and JSONL exist | CPU |
| 2 | A trustworthy grade per attempt | Harbor readers and scoring exist | CPU |
| 3 | Two validated groups with advantages | RLOO math exists, **build the batch next** | CPU |
| 4 | Correct gradients on synthetic turns | Loss and tests are placeholders | CPU |
| 5 | Recorded trials joined to grades | Build the recording and collection path | CPU with fakes |
| 6 | One real Qwen rollout, then eight | VM scripts exist, serving still needs integration | GPU + Daytona |
| 7 | One adapter update | Trainer is scaffolded | GPU |
| 8 | Verified policy reload | Checkpoint code is scaffolded | GPU |
| 9 | Two consecutive, recoverable updates | Orchestration is scaffolded | GPU + Daytona |

From the repository root, establish a local baseline before changing anything.

```sh
uv sync --project train --locked --python 3.12
uv run --project train --locked python -m pytest train/tests -q
```

### What one batch looks like

```text
policy-0000 is fixed for the entire batch
  ├── scenario A · one initial state · four independent attempts
  └── scenario B · one initial state · four independent attempts
                      │
              up to four live sandboxes
                      │
       recorded model calls + Harbor trial artifacts
                      │
              join by rollout ID
                      │
       two groups, each with its own RLOO baseline
                      │
              stop inference
                      │
       replay assistant actions → one optimizer step
                      │
              save and load policy-0001
                      │
              collect a fresh batch
```

Harbor owns trial execution, Daytona owns isolation, and OpenHands runs the
agent. Keep those responsibilities in place. Write the code that links
generation records to grades, builds groups and updates the policy. This
keeps the training data usable if you later compare GRPO or change servers.

## Step 0 · Freeze the experiment settings

Read [smoke.yaml](configs/smoke.yaml), [config.py](config.py) and the separate
[VM settings](configs/vm.yaml). Experiment settings describe the learning
run. VM settings describe the machine and pinned base model.

1. Load the smoke config with `load_config()`. Confirm two scenarios, four
   attempts each, concurrency four and one optimizer step per batch.
2. Select two short, training-eligible tool tasks with reproducible initial
   states. Use independently authored scenarios for the smoke run. Keep
   [held-out Handbook material](../datasets/handbook-v1.1/README.md#intended-use)
   out of the training set.
3. Before collection, save the resolved config, model and tokenizer revisions,
   chat template, task versions, reward type and seeds in a run manifest.
   Add these choices to the run setup as needed. The current YAML loader
   rejects unknown fields.

**Pass when** the manifest explains exactly which eight attempts to schedule.
Changing concurrency from four to two changes the number running at once
while preserving the eight planned attempts.

## Step 1 · Capture what the policy actually sampled

Start with [Turn and Trajectory](rollout/trajectory.py) and the
[round-trip tests](tests/test_trajectory.py). A trajectory is one sandbox
attempt. A turn is one generation request within that attempt.

1. Save the exact prompt IDs supplied to the model, generated IDs, selected
   token log probabilities and finish reason. Record the tool result for
   debugging. Keep raw sampled tokens even when a parser reformats a tool call.
2. Give each attempt a unique rollout ID. Share the task, starting state,
   environment seed, group and policy version across peers. Vary the sampling
   seed. Record the Harbor trial identifier in metadata.
3. Save incomplete attempts for diagnostics. A completed trajectory can
   still have a missing grade. Keep execution status and reward separate.

**Pass when** a two-turn tool interaction survives JSONL round-trip exactly,
and mismatched token counts or out-of-order turns fail validation. Never
reconstruct the training tokens by rendering a finished conversation.

## Step 2 · Establish which rewards can be trusted

Use [verify()](rewards/verifier.py) to read downloaded Harbor artifacts and
[score()](rewards/scoring.py) to select the scalar. The verifier reads an
existing result. Rechecking a missing file does not rerun the judge.

| Reward type | Meaning | Use in the pilot |
|---|---|---|
| Atomic | Ungated score over individual criteria | Diagnose partial work |
| Compound | Score over compound criteria | Compare broader task outcomes |
| Gated | QC score including a confirmed hard veto of −1 | Default when both tasks publish valid QC |

Choose one reward type before the run. If using gated rewards, confirm both
tasks emit the required QC artifacts. Retain the requested type, verifier
version, components and invalidity reason alongside each attempt.

**Pass when** [the reward fixtures](tests/test_rewards.py) distinguish a real
zero, a veto and a missing grade. Try the same reader on one saved trial
before renting a GPU. A missing gated result must never silently fall back
to an atomic grade.

## Step 3 · Build a batch from graded attempts

**This is the next coding assignment.** The existing
[rloo_advantages()](algorithms/rloo.py) computes advantages for one group.
The caller must establish that the attempts are comparable. Start in
[trainer/batch.py](trainer/batch.py) with plain Python records. Defer tensors
until step 4.

### 3a · Write the fixture first

Create `tests/test_batch.py`. Construct eight synthetic trajectories with
distinct IDs, two groups, one policy version and shuffled input order. Use
these expected values to catch accidental averaging across groups.

| Group | Rewards in rollout ID order | Expected advantages |
|---|---|---|
| A | 1, 0, 0, 0 | 1, −⅓, −⅓, −⅓ |
| B | 0.5, 0.5, 0.5, 0.5 | 0, 0, 0, 0 |

For each attempt, subtract the mean reward of its **other** group members.
Group B has no preference signal. Keep it in the metrics so the fraction
of useful groups remains visible.

### 3b · Implement the join and group checks

Proposed interface for the CPU portion of the batch builder:

```python
build_batch(trajectories, rewards_by_rollout_id, *, expected_policy, config)
```

1. Reject duplicate rollout IDs before converting records to dictionaries.
   Join by ID, since trials can finish in any order.
2. Verify completion, valid finite grades, matching policy, and consistent
   task version and initial state within each group. Reject repeated sampling
   seeds within a group. Check the group against the planned attempt list.
3. Call `rloo_advantages()` separately per group. Return the accepted
   trajectories, advantages keyed by ID and any rejected IDs with reasons.
4. Persist the batch manifest and advantages. For this smoke experiment,
   require four valid attempts per group. The estimator itself accepts two
   or more. Retry a missing grade against saved evidence first. If an
   infrastructure failure persists, replace only that slot under the same
   policy, with a new attempt ID. Stop after one replacement per slot.

### 3c · Exercise the failure cases

Test a duplicate, a missing grade, two policies in one group and two tasks
sharing a group ID. If all advantages are zero, report a skipped update and
keep the current policy version. Do not keep resampling until rewards differ.

**Pass when** shuffling either input leaves the ID-to-advantage mapping
unchanged and each group's advantages sum to zero within floating-point
tolerance. No GPU or Harbor process should be needed.

## Step 4 · Prove the loss on tiny tensors

Implement [actor loss](algorithms/loss.py) and [loss tests](tests/test_loss.py)
before introducing Qwen. Add PyTorch to an optional training dependency
group so the record and grading tests remain lightweight.

For the first implementation, replay each turn separately. The model may
have received a shortened or reformatted context between calls. Per-turn
replay preserves that context exactly.

```text
Turn 0    [system, user]                         → [tool call]
Turn 1    [system, user, tool call, observation] → [answer]
Loss      only the tokens to the right of each arrow
```

1. Concatenate prompt and completion IDs for one turn. Shift logits and
   targets for causal prediction. With a prompt of length P, logits at
   position P−1 predict the first generated token.
2. Gather log probabilities for the generated IDs. Exclude prompt, tool
   observations and padding. Include generated tool calls once.
3. Sum completion log probabilities across turns, multiply by the negative
   trajectory advantage and divide by the number of accepted trajectories
   in the batch. Accumulate gradients one turn at a time.

```text
loss = −sum(advantage[i] × sum(sampled action log probabilities[i])) / batch_size
```

**Pass when** toy logits give the hand-computed loss, a positive advantage
increases the sampled action's probability after a small step, and a
negative one decreases it. Check zero direct loss on masked targets and
matching gradients between accumulated and full-batch computation.

## Step 5 · Record Harbor rollouts without renting a GPU

Build a recording proxy in `rollout/proxy.py` and connect it to the
[client](rollout/client.py), [sandbox adapter](rollout/sandbox.py) and
[collector](rollout/collector.py). Start with a fake inference backend and
temporary Harbor directories.

1. Assign the rollout ID before launching a Harbor trial. Route that trial
   through an authenticated, trial-specific proxy session. Preserve the
   mapping from session to Harbor trial directory outside the sandbox.
2. Forward model requests and record the raw output before returning it to
   OpenHands. Use a request ID and turn index to distinguish retries.
   Capture actor requests only. Exclude verifier calls and credentials.
3. Write completed attempts separately, then assemble the batch JSONL with
   a single writer. The current `save_trajectories()` replaces its target.
   Concurrent calls to the same path would overwrite earlier attempts.
4. Join the trial's verifier result to the matching trajectory. Let Harbor
   enforce the trial concurrency limit. Avoid starting a second independent
   set of attempts in the collector.

**Pass when** four interleaved fake trials finish out of order, one request
is retried, and every accepted action and grade appears exactly once under
the correct rollout ID. Quarantine ambiguous records.

## Step 6 · Collect the first live batch on GCP

The [infra scripts](infra/) cover VM creation, model caching, synchronization
and shutdown. The current configuration selects **one 40 GB A100** with a
four-hour stop deadline. Treat fit as a measurement. The setup script can
finish after downloading weights when GPU libraries are absent.

1. Check project, zone, quota, storage destination and stop deadline. Install
   compatible, pinned serving and training dependencies on the VM. Verify
   the cached base revision matches the run manifest.
2. Implement [PolicyServer](policy/server.py). Start vLLM on the pinned
   revision. Prove a short generation and a tool call both return exact IDs
   and a selected-token log probability per action. If the chat endpoint
   strips these fields, record them at the engine boundary.
3. Confirm that one Daytona sandbox can reach the authenticated proxy.
   The [existing environment](../handbook/daytona_env.py) documents network
   restrictions. If blocked, run the agent controller on the VM and invoke
   sandbox tools through Daytona. Keep the inference service private.
4. Run one trial, inspect its records, then collect one four-attempt group.
   Expand to two groups once the first passes all checks. Start at concurrency
   two and raise it to four only after measuring memory and latency.
5. Record peak memory, actual prompt lengths, generated tokens, tool calls
   and time per attempt. If the 8,192-token context is exhausted, record the
   failure and adjust the next experiment explicitly. Never silently truncate
   a saved training example.

**Pass when** eight fresh graded attempts from one policy pass step 3, the
batch is durable and stopping vLLM releases the GPU for training. Use the
[stop script](infra/stop_vm.sh) if pausing work between phases.

## Step 7 · Make one LoRA update

Implement [model loading](policy/model.py), [optimizer setup](trainer/optimizer.py)
and [the update](trainer/update.py) in that order.

1. Load the same base revision in BF16. Freeze base and vision parameters.
   Attach a rank-16 LoRA adapter to supported language projections, with
   alpha 32 and dropout zero. Log the exact trainable parameter names.
2. Before changing weights, replay a recorded turn and compare selected-token
   log probabilities with the serving records. Check both text and tool calls.
   Measure numeric drift on repeated fixed inputs and set a tolerance from
   that baseline. Stop on systematic disagreement and inspect token alignment,
   sampling settings, template and loaded revision.
3. Run the step 4 loss with one turn per microbatch, gradient checkpointing
   and AdamW at the smoke learning rate. Accumulate over the full batch,
   check finite gradients, clip the global norm to 1.0 and step once.
4. Record peak memory, gradient norm, parameter changes and fixed-input
   log probabilities before and after the update. If memory is tight, inspect
   the longest turn and peak logits allocation before changing hardware.

**Pass when** a batch with learning signal changes adapter weights while
frozen weights stay fixed. A skipped or failed update creates no new policy.
Do not apply a second plain on-policy step to this batch.

## Step 8 · Prove the next server loaded the update

Implement [CheckpointManager](policy/checkpoint.py). Preserve two forms of
the policy. Keep the adapter and optimizer state for resuming training.
For serving, initially export a merged copy from the pinned base and adapter.

1. Save the adapter, optimizer, RNG state, parent policy, source batch ID
   and model/tokenizer revisions. Persist the completion manifest last.
2. Start a fresh trainer process and restore the checkpoint. Check the
   optimizer step count and fixed-input probabilities against the saved run.
3. Launch a fresh inference server for the new version. Compare the same
   fixed prompt and sampled token probabilities against the updated trainer,
   allowing for measured numerical drift. Require a probe that distinguishes
   the old and new versions before collecting another batch.

**Pass when** an incomplete checkpoint is ignored and a complete checkpoint
can both resume training and serve the updated policy. A different random
answer alone cannot establish that the reload worked.

## Step 9 · Close the loop and test recovery

Connect [run state](orchestration/state.py), [metrics](orchestration/metrics.py),
[the loop](orchestration/loop.py) and [CLI](main.py). Implement one batch
first. Then run the same operation twice.

```text
policy-0000 → batch-0000 → update → policy-0001
policy-0001 → batch-0001 → update → policy-0002
```

Keep each experiment under `train/runs/<experiment>/`. Use the existing
[sync script](infra/sync.sh) to copy durable artifacts to GCS.

```text
run-manifest.json        resolved settings, revisions and planned attempts
state.json               active policy, batch and phase
metrics.jsonl            one summary per batch, including skipped updates
batches/batch-0000/      trajectories, grade records, advantages and manifest
checkpoints/policy-0001/ adapter, optimizer, RNG state and completion manifest
```

Test recovery with fake services before running two paid batches.

| Interruption | Expected recovery |
|---|---|
| Six of eight trials are saved | Reuse the six and collect the two missing slots under the same policy |
| Batch saved before training | Train from the saved batch and its parent policy |
| Update interrupted before checkpoint commit | Restore the parent and rerun from the saved batch |
| Checkpoint committed before state advances | Recognize its source batch and advance without a second update |
| Second server still serves the old policy | Fail the reload check before starting new trials |

Report valid grades, reward spread by group, violation rate where available,
zero-signal groups, generated tokens, wall time, GPU memory and gradient norm.
Keep failed attempts visible in coverage metrics. Stop services and release
sandboxes on exit. Confirm artifact sync and VM shutdown at the end.

**The pilot is complete** when two committed updates have distinct source
batches, every second-batch rollout came from the first updated policy,
and a restart cannot apply either batch twice.

## After the pilot

Use the saved metrics to choose the next experiment. If most groups tie,
inspect task difficulty and reward resolution. If collection dominates
runtime, measure sandbox startup, generation and grading separately. If
the loop is stable and groups carry signal, compare scalar RLOO with GRPO
under the same task distribution and generated-token budget. Use fresh
on-policy data for each method. Compare held-out task credit, violations
and unnecessary refusals alongside mean reward.
