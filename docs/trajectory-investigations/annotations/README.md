# Light annotation sheets

I use these sheets to sign off a task version against the [Colab acceptance checklist](../../../train/COLAB_PLAN.md#acceptance-checklist-for-every-version). The [trajectory investigations](../README.md) stay the narrative. Each sheet records whether a reviewer can reconstruct the ideal path from agent-visible context, and whether atomic and compound judges would score that path the same way.

Start with [01 Vendors Base](01-vendors-base.md). [Scale](01-vendors-scale.md) and [Complexity](01-vendors-complexity.md) are delta sheets against that template.

## What a sheet contains

Each version gets one Markdown file with four blocks.

1. **Header.** Family, version, package status (`packaged` or `draft`), annotator, date, and open issues.
2. **Ideal trajectory.** A blind decision table, then the minimum feasible steps. Each step names `tool · locator · fact · rule`. The block ends with required writes, prohibited writes, and already-complete work. Oracle-only shortcuts stay marked incidental.
3. **Criteria.** One row per atomic check and one row per compound check. Columns: expected saved outcome, visible rule, retrievable evidence, atomic versus compound delta, status.
4. **Checklist.** The seven acceptance rows, each `pass`, `pending`, or `fail`, with a one-line evidence pointer. Later-run fixtures are listed here so execution work has a target.

## Blind reconstruction

Hide the oracle, the rubric, and the investigation brief. Read only the operator prompt, the guide, and the records the packaged tools expose. Fill one row per case: deciding evidence, decision, required writes, forbidden writes, already-complete work.

Then restore the oracle and judges. Compare the reconstructed decisions to the reference plan and to each criterion. A mismatch is an open issue. Do not rewrite judge text on the sheet.

For a draft version, reconstruct from the proposed agent-facing wording and proposed seeds. Keep every dependent criterion `pending` until those sources are available through ordinary agent tools.

## Status vocabulary

| Status | Meaning |
|---|---|
| `pass` | The cited rule and record are agent-visible, and the expected outcome follows from them. |
| `pending` | The source is draft-only, the package is missing, or the checklist row needs a run that this annotation cannot perform. |
| `fail` | A packaged check demands a distinction the agent cannot derive, or the reconstructed outcome disagrees with the criterion. |

Annotation can close **Context for each check** and **Solvability** on a packaged version. **Reproducibility**, **Scoring**, **Safety**, **Sensitivity**, and **Feasibility** stay `pending` until oracle runs, mutation fixtures, and a frozen-policy trace exist.

## Efficiency rules

- Annotate the Base version in full. It is the template.
- Annotate Scale as Base rows plus the added cases. Re-check only that the Base decisions stay unchanged.
- Annotate Complexity as a matched-pair delta: list the outcomes that must change and the outcomes that must stay fixed.
- Probe the one fact that changes a decision, such as a missing comment field, a cutoff time, or a leading zero.
- Keep public Handbook samples out of this annotation set.

## Current sheets

| Sheet | Package | Context | Solvability |
|---|---|---|---|
| [01 Vendors Base](01-vendors-base.md) | packaged | pass, with open issues | pass on this reconstruction |
| [01 Vendors Scale](01-vendors-scale.md) | draft | pending | pending until packaged |
| [01 Vendors Complexity](01-vendors-complexity.md) | draft | pending | pending until packaged |
