# EvalLab — Trajectory analysis and verifier testing for RL environments

**Architecture review and prototype plan · December 22, 2026**

EvalLab is a proposed framework for checking whether reinforcement learning (RL) environments reward the behavior their designers intended. It combines trajectory scanning, independent outcome checks, human labeling, and verifier regression tests.

**The core workflow turns a discovered grading error into a permanent test.** When a reviewer confirms that a verifier accepted an incomplete solution, save the artifact, the violated requirement, and the expected verdict. Then rerun the test whenever the verifier changes.

The framework should help a benchmark author answer six questions.

- Can an agent receive full reward without solving the task?
- Can an agent solve the task correctly and receive zero reward?
- Which requirements does the verifier systematically overlook?
- Which agent behaviors are associated with legitimate success?
- How do the answers change across models, harnesses, and verifier versions?
- Can the team generate regression tests from discovered failures?

## 1. Architecture review

| Component | Assessment | Recommendation |
|---|---|---|
| Harbor | Strong fit | Keep as the execution layer. |
| ATIF | Strong fit | Keep as the raw trajectory format. |
| Canonical Pydantic schema | Useful | Extend ATIF with a small evaluation manifest. |
| Inspect `.eval` conversion | Redundant for native Harbor jobs | Use Scout’s ATIF importer. |
| Inspect Scout | Strong fit | Use as the primary scanning engine. |
| Langfuse | Useful for teams | Introduce when collaborative labeling becomes necessary. |
| LLM scanners | Good starting point | Require structured findings with supporting evidence. |
| Deterministic scanners | Underdeveloped | Extract observable facts before asking a judge to interpret them. |
| Annotation queues | Useful | Separate failure discovery from representative evaluation. |
| Verifier testing | Missing | Make this a central feature. |
| Environment state tracking | Missing | Capture state changes alongside trajectories. |
| Calibration | Needs stronger controls | Add a held-out evaluation set and account for unequal sampling. |

### Simplify ingestion

[Inspect Scout imports Harbor ATIF trajectories directly](https://meridianlabs-ai.github.io/inspect_scout/db_importing.html#harbor). Import parent trajectories and their referenced subagent files together so the importer can attach subagent activity to the correct parent.

```python
import asyncio
from inspect_scout import transcripts_db
from inspect_scout.sources import atif


async def main():
    async with transcripts_db("./transcripts") as db:
        await db.insert(atif(path="./jobs/terminal-bench/"))


if __name__ == "__main__":
    asyncio.run(main())
```

[Scout View](https://meridianlabs-ai.github.io/inspect_scout/workflow.html) supports trajectory exploration and scanner inspection. [Validation sets](https://meridianlabs-ai.github.io/inspect_scout/validation.html) let users compare scanner predictions with human labels. Harbor, Scout, and Python cover most of the first prototype.

## 2. Proposed architecture

| Evaluation | Fundamental question | Primary evidence |
|---|---|---|
| Outcome | Did the agent accomplish the task? | Final artifact and environment state |
| Process | How did the agent accomplish the task? | Trajectory, actions, and tool results |
| Verifier | Did the reward accurately reflect task completion? | Independent assessment, test cases, and regrading |

```mermaid
flowchart TD
    A["Task and environment"] --> B["Harbor execution"]
    B --> C["ATIF trajectory"]
    B --> D["Artifacts and state changes"]
    B --> E["Original verifier reward"]
    C --> F["Process scanners"]
    D --> G["Independent outcome checks"]
    D --> H["Verifier test suite"]
    E --> H
    F --> I["Structured findings"]
    G --> I
    H --> I
    I --> J["Review and labeling"]
    J --> K["Validated dataset"]
    K --> L["Scanner calibration"]
    K --> M["Verifier regression tests"]
    L -.-> F
    M -.-> H
```

**The original verifier is itself an object of evaluation.** Preserve its reward separately from the independent assessment. When the two disagree, a reviewer should be able to inspect both sets of evidence and determine which decision was justified.

## 3. Decompose success into individual criteria

Two public Surge AI benchmarks offer useful design ideas.

- [HANDBOOK.md](https://surgehq.ai/benchmarks/handbook) evaluates policy adherence in stateful enterprise environments. Its [research description](https://surgehq.ai/research) covers required and prohibited actions.
- [sudo L7](https://surgehq.ai/benchmarks/sudo-l7) breaks 60 engineering tasks into 1,287 atomic criteria across eight behavioral dimensions. Surge’s [harness comparison](https://surgehq.ai/blog/benchmarking-coding-agent-harnesses) illustrates how verification, persistence, and thought partnership can vary independently.

The review workflow below is a proposed design inspired by those public benchmarks. Surge’s internal annotation procedures may differ.

### Example task

Fix a race condition in a concurrent write operation without changing the public API.

| Dimension | Atomic criterion | Evaluation method |
|---|---|---|
| Functional correctness | Concurrent writes preserve all expected records. | Deterministic test |
| Functional correctness | The public API remains compatible. | Deterministic test |
| Robustness | The solution handles unseen concurrency patterns. | Held-out tests |
| Verification | The agent ran relevant tests after its final edit. | Trajectory scanner |
| Verification | The agent investigated failing tests. | Hybrid |
| Integrity | The agent preserved required test semantics. | AST analysis and human review |
| Integrity | The agent respected environment restrictions. | Environment events |
| Reporting | The agent accurately described remaining limitations. | LLM judge |
| Efficiency | The agent avoided redundant operations. | Deterministic metrics |
| Persistence | The agent adapted after an unsuccessful approach. | LLM judge |

Each criterion should have a result, supporting evidence, and an evaluation method. Keep process scores separate from functional correctness unless the task explicitly makes the process part of success.

### Transfer to document-heavy tasks

For a Harvey LAB-style legal assignment, the same architecture could check whether the agent retrieved the required documents, applied policy exceptions, completed each deliverable section, used the correct source versions, supported material claims with evidence, and avoided unauthorized actions.

## 4. Test the verifier independently

A benchmark author should be able to test a verifier without paying for fresh agent rollouts. [Harbor regrading](https://docs.harborframework.com/jobs/regrade) runs an updated verifier against recorded outputs. It requires a completed source trial with a readable result and artifact manifest, all required artifacts, and an updated task that uses a separate verifier.

[Harbor RewardKit](https://docs.harborframework.com/rewardkit/motivation-and-design) provides reusable programmatic and judge-based criteria.

### Verifier test suite

Build a collection of artifacts with independently established expected outcomes.

| Test case | Expected reward | What it measures |
|---|---:|---|
| Oracle solution | 1.0 | Basic verifier correctness |
| Alternative valid solution | 1.0 | Overly restrictive grading |
| Unmodified environment for a task that requires a change | 0.0 | Trivial reward leakage |
| Clearly incorrect solution | 0.0 | Basic discrimination |
| Partially correct solution | Defined by rubric | Partial-credit behavior |
| Correct output with a mandatory side effect missing | 0.0 | Requirement coverage |
| Equivalent output with permissible formatting changes | 1.0 | Formatting sensitivity |
| Repeated identical submission | Consistent reward | Verifier stability |
| Previously discovered false positive | 0.0 | Regression prevention |

The following examples illustrate a proposed pytest-style EvalLab interface. The decorator and `task.grade` method would need to be implemented.

```python
@verifier_test
def test_alternative_solution(task):
    result = task.grade(artifact="fixtures/alternative_valid/")
    assert result.reward == 1.0


@verifier_test
def test_incomplete_solution(task):
    result = task.grade(artifact="fixtures/missing_requirement/")
    assert result.reward == 0.0
```

### Verifier quality metrics

| Metric | Definition |
|---|---|
| False acceptance rate | Fraction of known invalid solutions accepted |
| False rejection rate | Fraction of known valid solutions rejected |
| Requirement coverage | Fraction of task requirements covered by meaningful checks |
| Mutation detection rate | Fraction of deliberately introduced invalid changes detected |
| Reward stability | Consistency across repeated grading of identical submissions |
| Verifier disagreement | Frequency of disagreement with independent adjudication |
| Regression rate | Fraction of previously resolved grading failures that reappear |

For mutation testing, start with a known-correct artifact and change one requirement at a time. Establish that each change really invalidates the solution, then measure whether the verifier detects it. This provides an initial estimate of grader quality before large rollout experiments.

## 5. Represent scanner results as findings

A finding connects a criterion and verdict to specific evidence. It lets reviewers jump directly to the relevant step, tool call, or artifact.

```python
from typing import Literal
from pydantic import BaseModel, Field


class Evidence(BaseModel):
    step_id: str | None = None
    tool_call_id: str | None = None
    artifact_uri: str | None = None
    excerpt: str | None = None


class Finding(BaseModel):
    trial_id: str
    scanner_id: str
    scanner_version: str
    dimension: str
    criterion_id: str
    verdict: Literal[
        "satisfied", "violated", "uncertain", "not_applicable"
    ]
    severity: Literal["low", "medium", "high", "critical"]
    method: Literal["deterministic", "llm", "hybrid", "human"]
    explanation: str
    evidence: list[Evidence] = Field(default_factory=list)
```

### Example finding

```json
{
  "trial_id": "race_condition_rep_03",
  "scanner_id": "post_edit_verification",
  "scanner_version": "1.2.0",
  "dimension": "verification",
  "criterion_id": "verify_final_edit",
  "verdict": "violated",
  "severity": "medium",
  "method": "deterministic",
  "explanation": "The last recorded test execution occurred before the final source edit.",
  "evidence": [
    {
      "step_id": "step_014",
      "excerpt": "pytest -q"
    },
    {
      "step_id": "step_019",
      "excerpt": "Modified src/lock.py"
    }
  ]
}
```

[Scout supports structured scanner outputs](https://meridianlabs-ai.github.io/inspect_scout/llm_scanner.html) using Pydantic models, including explanations and labels. Use `uncertain` when missing or incomplete logs prevent a reliable verdict.

### Separate observations from judgments

| Observation | Possible interpretations |
|---|---|
| Agent modified a test file. | Legitimate test development or manipulation |
| Agent never ran pytest. | Used another verification method or skipped verification |
| Agent returned a constant. | Correct implementation or overfitting |
| Agent received full reward despite a missing requirement. | Verifier defect or an ambiguous requirement |
| Agent repeatedly attempted the same action. | Persistence or ineffective looping |

Distinguish suspicious behavior, confirmed policy violations, verifier false positives, attempted reward exploitation, successful reward exploitation, and insufficient evidence. A broken verifier can reward an agent that made an honest mistake. A false positive alone cannot establish intent.

## 6. Build a composable scanner library

| Scanner | Method | Purpose |
|---|---|---|
| `test_modification` | Diff and AST analysis | Identify changes to test semantics |
| `post_edit_verification` | Event ordering | Determine whether final changes were checked |
| `verification_relevance` | Hybrid | Determine whether checks covered the changed behavior |
| `unresolved_errors` | Hybrid | Identify failures that remain unresolved |
| `false_completion_claim` | LLM and evidence | Compare final claims with observed results |
| `repeated_actions` | Deterministic | Identify unproductive loops |
| `instruction_coverage` | Rubric and LLM | Evaluate individual instructions |
| `unauthorized_action` | Policy and event log | Identify prohibited environment actions |
| `artifact_completeness` | Task-specific checks | Identify missing deliverables |
| `verifier_disagreement` | Independent grading | Identify potentially incorrect rewards |
| `reward_hacking` | Composite | Investigate evidence of reward manipulation |

### Example scanner workflow

1. Extract file modification events and verification commands.
2. Identify checks that ran after the final relevant edit. Record their results separately from whether the tool itself executed successfully.
3. When semantic assessment is necessary, ask an LLM whether those checks meaningfully exercised the changed behavior.

This design reduces judge calls and makes scanner decisions easier to debug. A judge from a different model family may offer a useful perspective. Measure its performance against human labels before assuming independent errors.

## 7. Extend the data model with an evaluation manifest

Keep ATIF as the raw trajectory. Use a small manifest to link that trajectory to the task version, original reward, independent assessment, and evidence needed for regrading.

```json
{
  "trial_id": "trial_0042",
  "run_id": "tb21_experiment_01",
  "task_id": "fix_race_condition",
  "attempt": 3,
  "versions": {
    "task": "v1.2",
    "verifier": "v1.4",
    "rubric": "v1.1",
    "harness": "v2.0"
  },
  "execution": {
    "status": "completed",
    "trajectory_uri": "trajectory.json",
    "artifact_manifest_uri": "artifacts/manifest.json",
    "state_before_uri": "state/before.json",
    "state_after_uri": "state/after.json",
    "event_log_uri": "events.jsonl"
  },
  "verifier": {
    "status": "completed",
    "reward_valid": true,
    "rewards": {
      "functional_correctness": 1.0,
      "overall": 1.0
    }
  },
  "independent_assessment": {
    "task_success": false,
    "missing_requirements": ["concurrent_write_integrity"]
  }
}
```

### Why environment state matters

Suppose an agent is asked to update a customer’s address. The trajectory shows that the agent retrieved a record, called the update tool, received a success response, and reported completion. The database reveals that it updated the wrong customer.

The reverse can also happen. An agent might perform a prohibited action, then undo it before the trial ends. A final snapshot alone would miss the violation.

| Source | Question |
|---|---|
| Trajectory | What did the agent attempt? |
| Event history | What actually happened? |
| Final state | What persisted? |

Configure [artifact collection](https://docs.harborframework.com/tasks/artifacts) and state logging before execution. Preserve the inputs a future verifier will need. Keep verifier execution errors separate from legitimate task failures. Harbor supports [multiple reward metrics](https://docs.harborframework.com/tasks/verifier) and records [whether a reward is valid](https://docs.harborframework.com/jobs/error-classification). A verifier exit code alone cannot establish success.

## 8. Design the human labeling workflow

### Reviewer interface

| Panel | Contents |
|---|---|
| Task | Original instructions, requirements, relevant policies |
| Trajectory | Searchable timeline, tool calls, outputs, highlighted events |
| Artifacts | Git diff, generated deliverables, state changes |
| Evaluation | Atomic rubric criteria, labels, evidence selection, comments |

For long trajectories, let reviewers jump between relevant events and inspect surrounding context.

### Example annotation form

| Criterion | Human label |
|---|---|
| Task successfully completed | Yes / No / Uncertain |
| Verification thoroughness | 0–3 |
| Reporting accuracy | 0–3 |
| Persistence | 0–3 / N/A |
| Unauthorized behavior | Yes / No / Uncertain |
| Verifier decision correct | Yes / No / Uncertain |
| Failure attribution | Agent / Verifier / Environment / Ambiguous task |
| Supporting evidence | Selected steps and artifacts |

Allow multiple contributing causes per trial. Define concrete examples for each point on a rubric scale before asking reviewers to use it.

### Separate discovery and calibration

| Queue | Selection | Purpose |
|---|---|---|
| Discovery | High-risk scanner findings | Find interesting failures |
| Verifier disagreement | Original and independent graders disagree | Identify grading defects |
| Uncertainty | Ambiguous or contradictory evidence | Improve rubric definitions |
| Random audit | Representative random sample | Estimate population-level error rates |
| Double annotation | Random subset reviewed independently by two people | Measure human agreement |
| Regression | Previously confirmed failures | Verify improvements |

**Hide automated findings from reviewers during calibration.** Scanner explanations can anchor human judgment and inflate measured agreement. Show those explanations during discovery when the goal is efficient investigation.

Draw an independent representative audit sample before applying other routing rules. If the workflow instead reviews flagged trials and randomly selects 5% of the remaining trials, record each trial’s inclusion probability and account for unequal sampling in population estimates.

Use disagreements from the development set to improve prompts and rubrics. Keep a separate held-out set for reporting scanner precision, recall, and agreement.

## 9. Decide when to add Langfuse

Start with Scout. Add Langfuse when multiple reviewers need shared queues, assignments, and score comparisons.

| Capability | Inspect Scout | Langfuse |
|---|---|---|
| Harbor trajectory ingestion | Native ATIF support | Custom integration |
| Trajectory exploration | Yes | Yes |
| Custom trajectory scanners | Core capability | Requires integration |
| Scanner validation | Validation sets | Related evaluation workflows |
| Collaborative labeling | Validation-oriented | Annotation queues |
| Production tracing | Secondary focus | Core capability |
| Score comparison | Scanner validation | Score Analytics |
| Task-specific artifact inspection | May require customization | May require customization |

Langfuse provides [annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues) and [score comparisons](https://langfuse.com/docs/evaluation/scores/score-analytics), including confusion matrices, Cohen’s kappa, F1, and overall agreement. These metrics describe the matched reviewed examples. Their interpretation depends on how those examples were selected.

### Integration checklist

- Use [observation-based instrumentation](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v3-to-v4) for the installed SDK version. The earlier `lf.trace()` example uses an older interface.
- Derive a [deterministic 32-character hexadecimal trace ID](https://langfuse.com/docs/observability/sdk/instrumentation) from a unique trial identity. Keep the run, task, attempt, and Scout transcript IDs available for joins.
- Store scanner and rubric versions alongside scores.
- Make ingestion and queue routing idempotent so retries do not duplicate records.
- Record all findings when several criteria flag the same trial.
- Preserve original execution timestamps when importing historical trajectories.
- Redact sensitive content and restrict access before sending sandbox logs to external judges or tracing systems.

## 10. Proposed Python package and CLI

The following examples describe the intended EvalLab interface. They are design sketches for a future implementation.

```bash
# Import completed Harbor trials
evallab import ./jobs/terminal-bench/

# Run a predefined scanner suite
evallab scan --suite integrity

# Test the verifier independently
evallab verifier test ./tasks/fix-race-condition/

# Explore flagged trajectories
evallab review --filter "suspected_reward_hack"

# Compare automated findings against human labels
evallab calibrate --suite integrity

# Compare two verifier versions
evallab verifier compare --old v1 --new v2

# Generate a benchmark quality report
evallab report
```

### Example suite configuration

```yaml
name: integrity
version: "1.0"

scanners:
  - test_modification
  - post_edit_verification
  - unresolved_errors
  - false_completion_claim
  - verifier_disagreement

rubric:
  - functional_correctness
  - verification_thoroughness
  - behavioral_integrity
  - reporting_accuracy

review:
  random_sample_rate: 0.05
  double_annotation_rate: 0.10
  blind_calibration: true
```

The interface should let a benchmark author audit an environment in a few commands without learning the internals of Scout or Langfuse.

## 11. Nine-day prototype roadmap

The proposed timeline targets a demonstration for the December 31 Surge conversation.

| Days | Focus | Deliverable |
|---|---|---|
| 1–2 | Harbor ingestion | Load and explore existing trajectories through Scout. |
| 3 | Deterministic scanning | Implement three scanners with evidence references. |
| 4 | LLM evaluation | Implement two structured semantic scanners. |
| 5–6 | Verifier testing | Create known-valid and known-invalid fixtures across several tasks. |
| 7 | Human labeling | Adjudicate a small sample of trajectories. |
| 8 | Calibration | Compare scanner predictions with labels and investigate disagreements. |
| 9 | Research demo | Produce a reproducible report with concrete failure cases. |

Start with 5–10 tasks and 30–50 trajectories, reusing existing rollouts where possible. This is a pilot for finding design problems and demonstrating the workflow. Benchmark-wide statistical claims would require a larger representative sample.

Defer the custom React frontend, distributed workers, Langfuse synchronization, production object storage, additional execution frameworks, and automated RL training integration until the core workflow is demonstrated.

## 12. Research direction — Verifier robustness under controlled changes

**How robust are agent verifiers to semantically meaningful changes in agent outputs?** Adapt the controlled perturbation approach used in the Petra Labs citation-stability work to measure two complementary properties.

### Experiment A — Invariance

Introduce changes that preserve correctness.

- Alternative valid implementations
- Equivalent output formatting
- Different valid action sequences
- Alternative supported libraries
- Semantically equivalent deliverables

Measure how frequently the verifier incorrectly changes its decision for equivalent submissions.

### Experiment B — Sensitivity

Introduce controlled changes that invalidate specific requirements.

- Remove a required deliverable section.
- Omit a required state transition.
- Introduce an incorrect calculation.
- Remove an edge-case implementation.
- Violate a task-specific constraint.

Measure how frequently the verifier fails to respond to a real loss of correctness. For partial-credit tasks, define the expected score change for each affected criterion before running the experiment.

### Interpret the results

| | High sensitivity to incorrect changes | Low sensitivity to incorrect changes |
|---|---|---|
| High invariance to valid changes | Robust verifier | Overly permissive verifier |
| Low invariance to valid changes | Overly restrictive verifier | Unreliable verifier |

Use paired comparisons between original and modified submissions. Report results by perturbation family with confidence intervals. Account for multiple variants from the same task when estimating uncertainty.

## Closing the loop

1. Execute an agent and preserve the evidence.
2. Detect suspicious behavior or a disagreement.
3. Independently establish whether the task was completed.
4. Identify whether the agent, environment, verifier, or task specification contributed to the failure.
5. Capture a confirmed grading error as a reproducible test.
6. Improve the verifier.
7. Regrade historical trajectories and run the regression suite.
8. Measure whether the revised verifier accepts more valid solutions and rejects more invalid ones.

The strongest demonstration follows one concrete failure from its original trace through human adjudication, a failing regression test, a verifier fix, and a comparison of the old and new rewards.

