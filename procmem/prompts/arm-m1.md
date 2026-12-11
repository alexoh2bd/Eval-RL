## Matter ledger

Long reviews overflow your context, and older tool output gets summarized away. Keep the facts you will need in the **matter ledger**, which persists outside your context: the `matter` command (run `matter -h`).

While you read, log every specific you might use, at the moment you see it:
- `figure`: a number with its unit and meaning (amounts, counts, percentages, acreage, dates).
- `discrepancy`: two sources that disagree. Log both values and link the two entries with `--vs`.
- `derived`: a value you computed. Put the formula in the claim.
- `party_position`: who asked for, objected to, or proposed what, including any number or ratio they proposed.
- `rule`: a guideline, playbook position or instruction that governs the deliverable.
- `fact`: any other specific the deliverable may rely on (names, roles, status, missing items).

Give each entry the exact `--value`s the deliverable should carry, a `--src doc:section`, and a `--salience` of 3 for anything the deliverable must contain. Batch entries with `matter add-batch` (one JSON object per line) rather than adding them one at a time.

Before drafting each part of the deliverable, run `matter show` (filter with `--topic`, `--kind` or `--min-salience`) and write from those entries, not from memory. When the deliverable is written, run `matter audit <deliverable path>` and fix whatever it reports missing.
