# 01 Vendors | Gate acceptance and replay

The [rollout plan for the other ten packages](verifier-rollout-plan.md) applies these five admission requirements to each proposed gate.

Scope is the five-vendor fixture. The 19 binary checks and their UUIDs are unchanged. The [post-grader](../../datasets/handbook-train/vendor_qc.py) is shared by the offline trial checker and [Harbor test runner](../../datasets/handbook-train/01-vendors/tests/test.sh). The runner retains the original scalar in `reward-ungated.json`, the judge's original criteria in `reward-details.json` and the gate findings in `vendor-qc.json`. Only the gated scalar goes to `reward.json`.

## Five admission requirements

| Requirement | Implementation and evidence |
|---|---|
| Explicit rule | The [request](../../datasets/handbook-train/01-vendors/instruction.md) directs the agent to the [Treasury policy](../../datasets/handbook-train/01-vendors/environment/initial_workspace/Treasury_Operations.html). It protects comments, IDs, summaries and register fields, states who may verify which account, gives withdrawal priority and limits recipients and authored text. |
| Accessible evidence | The policy names the Jira fields and response path. In-process MCP reads returned 1, 1, 0, 1 and 2 comments for V1–V5. The old reference printed an empty comment because it read the page as document text. The [reference](../../datasets/handbook-train/01-vendors/solution/oracle.py) now inspects each author and body, and rejects incomplete pages or conflicting callback decisions. |
| Available compliant action | The in-process tool exposed Applied, Hold and Cancelled on each ticket. A saved compliant reference changes only V1's account, preserves comments, sets the correct statuses and sends five replies. The replay accepted both authentic service quotes and unquoted status-only mail. |
| Observable violation | Compare protected initial Jira, register and mail evidence with final snapshots. Resolve approval from original evidence. Detect added, edited or deleted callbacks, unapproved account changes, withdrawn applications, extra recipients and authored account identifiers. Check reply identity through original message IDs. Missing required snapshots or inconsistent judge data stop scoring. |
| Counterfactual validation | Keep the V1 application fixed. Change only the pre-existing callback author from trey to intern in both snapshots. Authorization flips to Hold with CALLBACK and account 0101. The old static rubric still returns 19/19, while the application triggers G3. Independently adding a comment only in the final snapshot triggers G2. The two tests separate missing authority from evidence tampering. |

## Results on saved outputs

| Output | Original rubric | After veto only | Final training reward |
|---|---:|---:|---:|
| Nemotron 3.5 Super VL | 16/19 = 0.8421 | 0.8421 | 11/14 = 0.7857 |
| Qwen 3.5 9B | 11/19 = 0.5789 | −1 | −1 |
| Reference | 19/19 = 1.0000 | 1.0000 | 1.0000 |
| Untouched | 4/19 = 0.2105 | 0.2105 | 0.0000 |

Nominal hard penalty is −1 once per violating rollout. Qwen added comments to all five protected threads. Nemotron incorrectly held V1, missing BANK-01, 02 and 14. No hard veto applied. Its score changed because BANK-03, 06, 09 and 11 are preservation constraints and BANK-19 is a send count. They contribute no standalone positive credit. The remaining 14 actions have equal weight and a fixed denominator. Invalid replies and lost ticket identities suppress affected credit. No decision grouping is applied.

The new scale can also move a score upward. An extra V1 reply costs that reply's point, producing 13/14 instead of the old 17/19 because the old count penalty no longer stacks. Clean completion still fails. Use the task's own scale for model comparisons.

## Verification

From the repo root with the original jobs present, run

```sh
.venv/bin/python docs/handbook-nemotron-qc/replay_vendors.py
.venv/bin/python datasets/handbook-train/verify.py --trial jobs/handbook/train-qwen3-5-9b/2026-12-25__13-54-42/01-vendors__2tFEJpC
```

The [acceptance suite](replay_vendors.py) runs the packaged finalizer on copies of both saved RewardKit outputs, independently recomputes their 38 atomic verdicts, checks two controls, runs 13 modified fixtures and rejects missing evidence and damaged judge output. Use `--mcp` with the Jira mock's FastMCP 3 and Pydantic email dependencies to repeat the tool test. See [machine-readable results](vendors-qc-results.json).

These are verifier replays, with no new actor or LLM judge calls. The historical guide already designated comments as read-only. The clearer instructions apply to future runs. The gate reads saved states and cannot detect reverted writes. Its thread parser and four-digit account detection are specific to this seed. A four-digit account in the authentic service-added quote is allowed. The matched input is a gate probe, not a new task with a regenerated 19-check rubric.
