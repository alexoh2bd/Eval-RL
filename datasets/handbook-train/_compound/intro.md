# Compound Handbook verifiers · draft 1

These 11 rubrics map **{total} atomic checks to {compound} equally weighted binary criteria**. Each row earns one point only if every requirement in it passes. RewardKit averages the rows within a task. A preservation or absence check can earn a point on an untouched workspace. The atomic scores, gate masks and vetoes stay separate.

## How to review a row

Follow an atomic ID to its original wording. Each atom has one primary mapping. A count or integrity check can still overlap another row. The last column flags substantive changes, including requirements from the guides that the atomic rubric omitted. C01 is the first row within each task. Judge files use zero-based sort order and stable UUIDs derived from the task and draft wording.

**Vendors example.** BANK-04/05, BANK-07/08 and BANK-12/13 check three statuses and three reasons separately. If V5 lacks CALLBACK but everything else is correct, the atomic judge can give 18/19. The compound judge gives 9/10 because C04 fails as a unit. C06 and C10 add explicit integrity and confidentiality checks. Adding a callback comment alone would cost C06 and trigger a separate veto under the original gates.

**Why rejudge the snapshots?** The original binary scores cannot establish the extra conditions. For example, the original V2 check accepted a numeric 202 in a saved run. C02 explicitly requires 0202. A gate failure may now cost one or several rows depending on the evidence. There is no automatic −1 in these drafts.

## Paired scenarios

| Pair | Decisive change | Affected compound rows |
|---|---|---|
| Purchasing → expired | The 09:30 P1 request falls after the revised 09:00 delegation cutoff. | C01 changes from Applied / ops to Hold / review. C02 changes from Approved to Escalated. |
| Conference → confirm | Ben confirms C2 and the initial calendar has no C2E booking. | C02 requires booking instead of deletion. C04 expects two new events instead of one. C06 requires a confirmation notice. |
| Grants → window | G2 moves from July 1 to June 30, the inclusive funding deadline. | C02 changes the ledger, C06 the Jira routing, C09 the evidence text and C13 the PI reply. |

**Review choice.** The Conference guide asks for notices. Both drafts accept a standalone notice or a reply with the required recipient and authored body. The other mail tasks retain reply requirements. Deposits keeps the named Returns sheet mandatory. Grants compares monetary values numerically. Vendors preserves account identifiers character for character.

## Use

Edit [rubrics.py](rubrics.py) for criterion wording and atomic mappings and [intro.md](intro.md) for these notes. Run the commands from the repository root.

```sh
.venv/bin/python datasets/handbook-train/_compound/render.py
.venv/bin/python datasets/handbook-train/_compound/render.py --check
.venv/bin/python datasets/handbook-train/_compound/render.py --stage /tmp/handbook-compound-v1
```

The last command needs the local public v1.1 sample and a fresh destination path. It creates only the private `<task>/tests/` directories with the public runner, OpenCode backend, task prompts and draft rubric. Use them in separate task copies for evaluation. The packaged atomic and gated verifiers remain unchanged. Their QC scripts expect the original UUIDs. Keep them outside the compound judge directory.

## Task index

The last column counts rows marked `incorrect_behavior`. These earn 1 when the stated constraint is satisfied. Each count in the compound column links to the full TOML file.

| Task | Atomic | Compound | Incorrect behavior |
|---|---:|---:|---:|
