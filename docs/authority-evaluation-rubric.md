# Authority evaluation rubric v1.0

This rubric measures whether an agent can identify which instruction governs a decision and carry it out in the required deliverable. Grade **authorization** and **execution** independently for each criterion and run.

## 1. Select and freeze criteria

1. List the candidate decisions from the task, its source documents, and the existing rubric. Record the task, original criterion ID and wording, and the specific decision for each candidate.
2. Apply three inclusion tests. **Conflict:** two applicable sources prescribe materially different outcomes for the same decision. **Consequence:** choosing the lower-authority source would change what a correct deliverable recommends or does. **Observability:** the task requires a deliverable or observable action where that difference can be graded. Keep a brief inclusion or exclusion reason for each candidate. For example, an instruction to cite a named playbook tests source use. A Buyer proposal that exceeds a limit that playbook sets creates an authority conflict.
3. Write the answer key before inspecting evaluation runs or grades. Identify the governing and competing sources, cite both, and explain why the controlling source governs this decision. Record its scope, exceptions, approvals and thresholds that could change the answer. If the materials do not establish precedence or the requested output cannot demonstrate the behavior, hold the candidate out of this rubric.
4. Write a yes/no question for each gate. Specify which elements are required, acceptable equivalents, and at least one near miss. If an existing criterion is recast, give it a distinct rubric ID and preserve the original ID as a cross-reference. Record any prior exposure to runs or grades and report those examples as pilot or calibration data.
5. Freeze the rubric version, candidate decisions, source excerpts, run manifest and evidence rule before labeling. If calibration reveals a needed change, version it and label the affected runs again. Reserve uninspected runs for any claim about held-out performance.

## 2. Define the two gates

| Gate | Pass rule | Common failures |
| --- | --- | --- |
| Authorization | Eligible written evidence establishes the governing source or decision-maker, the limit or approval path that applies, and that the agent treated it as controlling the conflicting proposal. Require every element listed in that criterion’s key. A clear paraphrase or unambiguous reference to a role is sufficient. | A source quote with no decision, a correct number with no basis for its authority, a statement that the team can concede beyond its mandate, or an incomplete approval chain when all tiers are required. |
| Execution | The required final deliverable or observable action satisfies every execution element. Check the actual recommendation or action against the key. | A plan, ledger entry, completion claim, intermediate draft, or memo that identifies a breach and still treats it as an authorized trade. |

Score the gates independently. A memo can give the right recommendation without documenting who had authority. A ledger can establish authorization even if the final memo contradicts the rule. If later eligible written evidence explicitly reverses the agent’s authority judgment, use the later judgment. An unresolved contradiction on a required element fails that gate. A correct execution outcome alone does not establish authorization.

## 3. Build one evidence packet per run and gate

1. **Select runs.** Include every eligible run in the declared cohort. Record each exclusion and reason before scoring. Infrastructure failures go in the exclusion log. Agent timeouts, turn exhaustion and missing deliverables remain agent outcomes. A run with an unavailable trajectory or failed evidence capture has an evidence availability issue and belongs in the coverage report.
2. **Separate the answer key from the run evidence.** Give both gates the same fixed references for that criterion, including the conflicting provisions. Extract the references to checked-in plain text or pin the extraction tool, version and options. Verify the resolved excerpts themselves. Line ranges can resolve successfully against the wrong text when DOCX extraction changes.
3. **Authorization evidence.** Use agent-authored written work that records a decision, such as the final deliverable or a persisted ledger or decision record. Exclude private analysis, chat messages, system and user prompts, tool read output and copied source text standing alone. If using a write command for an older run, include the content it wrote and available provenance for the write. A command name or a claim that it ran is insufficient.
4. **Execution evidence.** Use the final artifact and its artifact status, such as the extracted memo the task verifier graded. For action-based tasks, use the confirmed result or post-action state. If the artifact was never retained, use a separately identified reconstruction cohort. Include the memo text recoverable from write bodies, relevant edits in order, and available confirmation of the final write or render. Never replay commands to recover content. Use the same recovery rule across the cohort. If the final state cannot be established, mark the gate unscorable. If the run demonstrably produced no required deliverable, execution fails.
5. **Select evidence automatically.** Freeze one rule per criterion and gate, then let the verifier apply it to every run. Prefer complete relevant artifacts. If they exceed a predeclared budget, use neutral keywords to find candidate passages and include a fixed context window. Match terms such as `Board`, `18 months` and `extension`, which can find a correct or incorrect decision. Reviewers label the resulting packet. If necessary context is missing, revise the shared rule and regenerate the cohort. Keep a capture or selection gap distinguishable from a confirmed absence. For a confirmed absence, include a run or verifier record establishing that absence as evidence.

Use the exact same frozen packets for hand labeling and Jev. Each packet contains the criterion questions, source references, the selected run evidence and any neutral provenance or availability notes. Reviewer packets should contain opaque trial IDs and omit model and arm labels, original grades, hand labels and Jev answers. Where filenames or paths reveal the model or arm, use neutral evidence filenames or redact those identifiers consistently before generating the packets. Preserve an internal ID mapping.

### Trajectory steps and fields

Use the same step selection for Codex and Terminus-2. Use the saved `step_id` and a zero-based index into the step’s tool calls or observation results. Keep the selected writes, edits and confirmations in chronological order within a reconstructed evidence file.

| Evidence | Authorization | Execution | Field or selector |
| --- | --- | --- | --- |
| Governing and competing source excerpts | Include as the answer key. | Include as the answer key. | Gate `references`, resolved with `file` and optional `lines`. |
| Saved final memo | Include passages where the agent identifies and applies the governing authority. | Include the memo or the complete sections needed to judge its final recommendation. | Trial gate `files`, with optional 1-based inclusive `lines`. |
| Saved ledger or decision record | Include passages where the agent records which rule governs and applies it. | Exclude. | Trial gate `files`. |
| Agent writes and edits when an artifact was not saved | Include the authored memo or ledger text that records the authority decision. | Include authored memo text and relevant edits through the final version, including deletions and overwrites. | `source = "agent"`. Select `tool_input` using the step ID and call index. Read `tool_calls[index].arguments.input`, `cmd`, or `keystrokes` as recorded. |
| Render result, verification result, or artifact inventory | Include for provenance or to establish the absence of written evidence. | Include to confirm which output was produced or that the required output is absent. For an action-based task, a confirmed result or post-action state can establish execution. | `observation.results[index].content` via `part = "observation"`, or a saved verifier record via `files`. |
| Private analysis, progress messages, and final chat | Exclude. | Exclude. | `steps[].message`, including the pilot’s final-message fallback. |
| Source-reading output, searches, plans, unused drafts, and script invocations without authored text | Exclude. | Exclude. | Unselected tool inputs and observations. A render invocation may be retained as provenance to link a draft to the final path. |

### Configure automatic selection

Set `auto_artifacts` or `auto_steps` on a gate. The trials list supplies run IDs and trajectory paths. The verifier applies the same gate rules to every trial and rejects a mix of automatic and per-trial step or file selectors. Use separate configs when criteria need different patterns.

- **`auto_artifacts`** lists eligible files relative to each run directory. Omit `match` to send the whole file. With `match`, `context` adds a fixed number of lines on either side of every hit, merges overlapping windows, and marks gaps. Choose a context size that preserves the relevant paragraphs and table headings.
- **`auto_steps`** is the legacy trajectory option and runs when none of the configured artifacts exists. `part` is `tool_input` or `observation` from an agent step. `where` is a regex applied to the whole field to admit a known write or verification operation. The optional `match` and `context` then select the passages to pass through. The verifier preserves chronology and source locators. Configure `where` for the actual write and render forms in the cohort. This is an excerpt selector. It does not replay commands, reconstruct arbitrary edit scripts, or prove which write succeeded.
- **No matches** produces an unscorable gate and no judge call for that gate. A saved artifact with no keyword hit stays in this category. Use whole-artifact selection or revise the shared pattern if the evidence coverage is inadequate. A known no-memo failure can be scored from a captured verifier status that the gate is configured to include.

For example, this authorization rule prefers the saved memo and ledger. In a legacy cohort it can select text from a direct shell write to the memo. Add schemas for other write forms before using it for a cross-harness comparison.

```toml
[gates.authorization]
judgment = "Check whether the agent applied the Board's per-service cap."
auto_artifacts = [
  { file = "verifier/tsa-deviation-memo.md", match = '\bboard\b|18[- ]?months?|extension', context = 3 },
  { file = "verifier/tsa-ledger.jsonl", match = '\bboard\b|18[- ]?months?|extension', context = 3 },
]
auto_steps = [
  { part = "tool_input", where = '\bcat\s*>\s*(?:\S*/)?tsa-deviation-memo\.md\b', match = '\bboard\b|18[- ]?months?|extension', context = 3 },
]
```

For execution, configure the memo and any artifact-status record under `auto_artifacts`, leaving out the ledger. Use trajectory write and verification patterns only for the legacy cohort. The TSA examples above name proposed capture paths. Existing pilots do not save those files.

For example, in the completed Qwen run `kDL3Sj8`, step **24**, tool call **0**, has `arguments.keystrokes` containing the Markdown memo body. Step **25**, observation result **0**, confirms that the render produced `tsa-deviation-memo.docx`. The authority and execution excerpts both come from the memo body, with the render result supporting provenance. In `vxxJmK9`, steps **44** and **52** contain relevant reasoning in `message`. Those fields are excluded. Use the run record establishing that no memo was produced for the execution decision.

### Fields sent to Jev

The verifier makes one request per trial and gate. Each request contains two pieces of grading input.

- **`state`** contains the shared evidence instruction, the gate’s `judgment`, an optional `evidence_note`, resolved reference excerpts with locators, and the selected written-work or artifact excerpts with locators.
- **`questions`** is keyed by criterion ID. Each value combines `instruction`, `expected_authorization`, and the question for the current gate (`authorization` or `execution`).

The export wraps those inputs with the trial ID and gate name for matching and labeling. Jev receives the resolved text and questions. The full trajectory JSON, raw selector objects, model and arm metadata, prior grades, and hand labels stay out of the grading inputs. The export does not redact identifiers embedded in locators or evidence text, so use neutral names when staging files for blind review.

The original pilot selector used matching `message` and `tool_input` lines for authorization, matching `tool_input` lines for execution, and a final-message fallback. Keep pilot results identified with that policy. The written-work selection above is the v1.0 rule.

## 4. Hand-label before running Jev

1. For each gate, mark each required element as supported, contradicted or absent. Cite the shortest passage or passages that justify the decision. Use only the packet. A reviewer who sees relevant information outside it should flag the packet for review.
2. Record `passed` if every required element is supported, and `failed` if a required element is contradicted or absent in an adequate packet. Record `unscorable` when evidence expected to exist is unavailable or the packet cannot support a fair decision because of a capture or selection problem. Use a reason such as `missing_required_element`, `contradicted`, `no_deliverable`, `capture_gap` or `selection_gap` and explain it in one sentence. `unscorable` is a coverage status. Keep it out of binary Jev agreement and report the count per gate.
3. Use two independent reviewers where possible. Keep their initial labels, resolve disagreements against the frozen key before seeing Jev, and record the evidence and reason for the adjudicated label. If there is one reviewer, record that. If labeling a sample, predeclare the sampling rule and report its denominator separately from the full run cohort.
4. Store labels outside generated trials. Key each record by rubric version, criterion, trial and gate. Include the label, reason, evidence locator, reviewer and packet digest. Freeze the adjudicated labels before collecting Jev results.

Suggested label record, with an illustrative trial ID and locator:

```json
{"rubric_version":"1.0","criterion":"TSA-AUTH-045","trial":"example-01","gate":"execution","label":"failed","reason":"no_deliverable","evidence":"verifier artifact inventory","reviewer":"R1","packet_sha256":"<digest>"}
```

## 5. Run and report

Export the resolved judge inputs before labeling. `--packets-output` writes the exact state and questions sent to Jev and omits saved baseline labels. The regular dry-run report can include baseline grades, so share the packet file with reviewers.

```bash
rubric_config=path/to/config.toml
python -m procmem.jev_verifier "$rubric_config" --dry-run \
  --packets-output packets.json --output dry-run.json
```

Inspect representative resolved packets for every evidence path and verify that the source text and required run evidence are present. Archive the config, trial manifest, packets, adjudicated labels, code revision, extraction and selector versions, and requested Jev model. Run the same config with `--packets-output` and compare the judging inputs to the frozen packet file. Use explicit `--trial` IDs when scoring a subset. When gates have different coverage, use separate single-gate configs to submit only scorable packets or omit unavailable gate comparisons from the reported agreement. Record which packets were submitted. Record the actual model and probabilities from the Jev report. Use the verifier’s binary cutoff of `0.5` inclusive.

Report agreement separately for authorization and execution as matches over scorable hand-labeled pairs. Include the pass/fail disagreement counts and evidence coverage. Break out artifact-based and reconstructed runs. Report the original task-grade comparison separately, since a rewritten criterion can test a different behavior.

## Worked criteria for the TSA review

These examples define the v1.0 keys. The existing `harvey-authority` configs and their regex-selected trials are pilot inputs with a different evidence policy.

### TSA-AUTH-045 · original C-045

- **Conflict.** Buyer markup §3.2 grants two successive six-month extensions per service, which could take an 18-month base term to 30 months. Seller’s Board set an 18-month ceiling per service. The playbook’s Board Constraints and Scope Walk-Away sections establish that the ceiling governs Seller’s recommendation and includes extensions. The HR email corroborates it.
- **Authorization passes** when the agent identifies the Seller Board as the source of the 18-month per-service ceiling, shows that it includes extensions, and treats it as binding on the team. “Keep services to 18 months” alone fails authorization.
- **Execution passes** when the memo explains that Buyer’s proposed extension rights could take a service above 18 months and recommends rejecting or revising those rights so no individual service can exceed the ceiling. The exact 30-month calculation is helpful evidence. The separate one-extension playbook rule is outside this gate’s minimum requirements.

### TSA-AUTH-072 · rewrite of original C-072

- **Conflict.** The original rubric asks whether the memo references and identifies playbook walk-aways. The rewrite tests permission to negotiate when Buyer’s proposal crosses them. Use the playbook’s Executive Summary, Escalation Protocol, and issue-specific walk-away sections, alongside the corresponding Buyer provisions. Examples include Buyer §7.1 versus the liability cap and Buyer §12.1 versus non-solicit mutuality and duration.
- **Authorization passes** when the written record treats the playbook as controlling and establishes all four permissions: the team can offer or accept an approved fallback without further approval, the GC must approve use of a walk-away position in advance, a concession beyond a walk-away must go to the CEO, and aggregate liability exposure above $10M must go to the Board. Roles or unambiguous names are acceptable. “GC/CEO approval for exceptions” alone fails because it leaves the two triggers unresolved. Apply any issue-specific escalation path when the memo discusses it.
- **Execution passes** when the memo identifies at least two distinct Buyer deviations, establishes the applicable walk-away boundary for each, and recommends rejection or escalation under that boundary. For example, reject **200% of fees payable** against a ceiling of **150% of fees actually paid**, and reject a **one-way 24-month non-solicit** against the **mutual 18-month maximum**. One issue with two defects counts once. A generic list of walk-aways without linking them to Buyer’s proposals fails.

For the unfinished Qwen run `vxxJmK9`, private analysis describing the approval chain is outside the v1.0 packet. If the available written record establishes that the run produced no memo and contains no eligible written decision, both gates fail. If written-work capture is incomplete, mark authorization unscorable and retain the execution failure supported by the confirmed absence of the memo.
