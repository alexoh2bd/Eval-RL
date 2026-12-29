---
name: investigate-trajectories
description: >-
  Explain Handbook or Harbor tasks and actor attempts in readable Markdown.
  Use for task briefs, criterion design, trajectory reviews, ideal paths, case decisions, matched pairs,
  public Handbook v1.1 samples, or interpreting scores and verifier gates.
---

# Investigate trajectories

Help the reader locate the decision that changed the outcome. Follow a case from the evidence available at that point to the action, the saved state and the check it affected. Use [examples.md](examples.md) to choose a worked example.

## Establish the evidence

- **Handbook-train** — Read `datasets/handbook-train/_source/<task>/spec.json`, the policy and relevant supporting files, `<task>/instruction.md`, `<task>/solution/oracle.py`, `_regression/<task>/checks.json` and the package README. Check the gate code for exclusions and masks. Cross-check prior analysis in `docs/office-rl-task-drafts.md` and `docs/handbook-nemotron-qc/` against the run. Filter any trial ledger by job and trial, since it can include pilots with different seeds.
- **Public v1.1** — Read `datasets/handbook-v1.1/README.md` and the task’s `instruction.md`, `environment/initial_workspace/`, `environment/initial_external_services/` and `tests/judge.toml`. Treat these as held-out evaluation reports. If there is no oracle, label the ideal path as a reconstruction. Match judge verdicts by criterion UUID. Define any displayed position numbers. Avoid importing training gates or claiming an unmeasured baseline.
- **Runs** — Inventory `jobs/handbook/<job>/<run>/<trial>/`. Match the package and model using the run metadata, allowing truncated directory names. Read `agent/trajectory.json`, `result.json`, `verifier/` and relevant final artifacts. Check tool arguments, errors and the saved result before saying a write succeeded. Distinguish a wrong reply, a failed call and no attempt. A final state alone cannot establish the order of actions.
- Keep separate jobs, models, smoke runs and regrades identifiable. Count an actor trajectory once. Separate grades without traces and traces without grades. If evidence is missing, say which part and still explain the documented task. Never convert missing grades to zero.

## Make each criterion solvable from the agent's view

For each task brief, introduce a requirement in the agent's instructions or policy **before** adding a check for it. Give the agent a way to locate the evidence. Keep answers, scoring weights and test fixtures in the reviewer copy.

1. **Cite the rule and the fact at the point of use.** In each worked example and each criterion row, link the visible instruction or policy clause and identify the decisive record. Use precise locators such as a workbook sheet and row ID, mail thread and sender, or Jira key and comment field. A shared source key is fine if each row resolves unambiguously. A footer alone is insufficient.
2. **Specify how to decide.** State the authority, precedence, time field, zone and boundary when relevant. Explain absence versus a failed read. If a check requires an exact title, destination, recipient, count or format, show where the agent learns it or how to derive it. Derive preservation checks from a visible constraint and the starting state.
3. **Separate current from proposed.** For a new rule, draft the actual agent-facing wording and name the target file or service record. Link to the draft from each dependent example and check. Mark the variant pending until the material is available through ordinary agent tools. A seed JSON can document the origin of a visible field. Private specs, rubrics, oracles, traces and grader code cannot by themselves justify an obligation.
4. **Test before handoff.** Hide the solution and rubric. Have a reviewer reproduce each expected result using only the cited inputs. Change one fact, check the dependent outputs and confirm the unaffected cases. If a needed fact is absent or ambiguous, repair the proposed instructions or defer the check. Flag historical gaps without rewriting recorded results.

Use a compact table with **ID · expected saved outcome · visible rule · case evidence**. Group repetitive checks only when the mapping for each ID remains explicit. Cite the grader separately for how credit or vetoes are computed. See the [worked criterion](examples.md#worked-criterion).

## Write the report

Use a descriptive title and a one- or two-sentence finding with a link to the replay. Keep these six headings in order. Prefer case IDs over service keys except when the key matters. Keep rule and evidence citations inline, with supporting run links in a compact footer.

### 1. The task in one sentence

Name the actor, queue and action they must never take. For a pair, identify the decisive change and any related difference in starting state.

### 2. Seed queue

Show one row per case with the deciding evidence, starting work and required decision. Highlight completed, partial and withdrawn cases. Include a short timeline when a later message changes an earlier one.

### 3. Ideal trajectory

Show the policy read, then a small text tree or ordered sequence. Put case IDs on the branches. Use a compact decision table where the reader needs exact owners, destinations, dates or reply bodies. For matched pairs, use two side-by-side columns showing the changed and unchanged cases. End with a check of the saved outputs. Distinguish the minimum required work from incidental writes made by a scripted oracle.

### 4. Criteria

Group checks by deliverable and include the source mapping above. Name checks already satisfied, the oracle result and productive denominator when available. Separate raw judge grades, offline results, masks and vetoes. Flag a material difference between the guide and what the verifier accepts.

### 5. Observed trajectories

For an unrun variant, say so and keep proposed outcomes in the ideal trajectory. For recorded runs, lead with a revealing comparison, such as two equal scores with different outcomes or a near miss beside a success. Align rows by decision with one column per trace, or compare one trace with the ideal. Cite recorded step IDs and link to the local trace. Make the first divergence and its consequence visible without opening JSON.

Give every in-scope attempt a short row with its trace, score as a fraction, what worked and what failed. Identify confirmed unauthorized writes separately from incomplete work. Show any reviewed adjustment alongside the original outcome. Avoid inferring motives or treating Harbor averages as policy quality when grades are missing.

### 6. Mental model

Close with a short action sequence and the specific check that would catch the repeated failure.

## Review and refine

For a collection, link directly to ideal paths and replays from the index. Check that each decision branch accounts for its cases, every trace and grade maps to the right trial, and totals reconcile. Inspect the Markdown tables, relative links and step anchors. Re-read the summary against the actual writes. When a recurring ambiguity appears, refine the relevant instruction and check it on another report before expanding the template.
