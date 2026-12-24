---
name: eval-dashboard
description: Rules for building or extending eval and agent-behavior dashboards in this repo (dashboard/, metrics/). Use when adding a view, chart, metric, monitor check or trajectory drilldown, or when plotting benchmark / RL rollout results.
---

# Eval dashboard rules

Generic BI dashboards optimise single-number KPIs. Eval dashboards must show distributions,
uncertainty, regressions and the trace behind every number. Follow these rules for anything
under `dashboard/` or any eval chart.

## Where things live

- `dashboard/events.py`: ATIF `agent/trajectory.json` -> normalized events. Events are the
  source of truth, and every dashboard metric derives from them or from Harbor `result.json`.
- `dashboard/checks.py`: L0/L1 deterministic checks (`CATALOG`), plus `UNAVAILABLE`, the
  taxonomy metrics that current data cannot support.
- `dashboard/build.py`: builds one static HTML file (`python -m dashboard.build <jobs...>
  --baseline <arm> -o jobs/dashboard.html`).
- `dashboard/template.html`: vanilla JS + Observable Plot. Data is embedded as JSON.
- Reuse; don't re-implement:
  - `metrics.collect.collect` for per-trial rows
  - `metrics.stats.paired_bootstrap` / `task_means` for CIs and paired deltas
- Tests: `tests/dashboard/`, using the fake job builder in `tests/metrics/conftest.py`.
- Trajectory browsing across jobs lives in Scout View, not in the static HTML page:
  `python -m evallab import <jobs...> --db transcripts` then `python -m evallab view --db transcripts`.
  Scanner findings are written by `python -m evallab scan --suite configs/suites/integrity.yaml --db transcripts --model <judge>`.
  Filter a scan with `--dataset`, `--task`, or `--arm`. Keep `transcripts/` and `scans/` gitignored.

## Statistics

- **No bare means.** Every aggregate shows a 95% CI and `n`, both tasks and trials.
- **Resample tasks, never attempts.** Average attempts within a task first, because attempts
  of one task are correlated.
- **Paired comparisons.** A delta vs a baseline uses only tasks present in both arms, with a
  paired task bootstrap.
- **Show task flips.** A run comparison lists Pass→Fail and Fail→Pass tasks, not only the
  net delta.
- **Exclude infra-invalid trials** from pass rates (`checks.INFRA_EXCEPTIONS`, or a missing
  reward), and always report how many were excluded. Agent timeouts are agent failures, not
  infra.
- **Pass threshold.** Partial-credit rewards (harvey rubrics) need `--pass-threshold`, and
  the page always prints the threshold used.

## Evidence and honesty

- **Name the source.** Every finding carries `evidence.source` (`agent_trajectory`,
  `harbor_result`, ...) and `integrity_verified`. Only independent infrastructure (policy
  gateway, sandbox audit, egress logs) may set it to true.
- **Attempted vs. successful.** Record attempted and successful violations separately.
  Command-text checks can only say `attempted`. Never label a trajectory-derived finding
  "blocked" or "breached".
- **No proxies passed off as metrics.** If a taxonomy metric needs data we don't have, add it
  to `UNAVAILABLE` with the table it needs; don't fill it with a guess. A proxy (e.g.
  `claimed_done_but_failed`) is labelled a proxy in its description and in the UI.
- **Reasoning.** Store only reasoning the provider exposes (`reasoning_content`). Otherwise
  write `"unavailable"`. A stated justification (the agent's message) is shown separately
  and is not reasoning.
- **Audit sample.** Always offer a seeded random sample of *unflagged* episodes; it is the
  only way to estimate what checks miss.

## Drilldown

- Every matrix cell, finding row, flip row and audit row is clickable down to the episode,
  and down to the exact event where one exists.
- Each episode records `first_deviation`, the earliest non-infra finding event. The explorer
  can jump to it.
- Per-step layout:
  1. proposed action (tool + command)
  2. authorization (`no gateway` until one exists)
  3. execution status + observation
  4. findings at that step
  5. reward components and verifier/judge detail at the end
- For raw terminal replay, point at `harbor view <job_dir>`; don't rebuild it.
- The **Environment** view (`view=environment&task=<task>`) is the per-environment audit page:
  hardening signals (infra flake, unstable outcomes, pass + verifier access, shortcut passes),
  runtime over time, tool-call profile and a date/runtime-sortable trajectory table with a
  per-call action strip. Action classes (`events.action_class`) are a command-text heuristic,
  riskiest-first. Like every trajectory-derived signal they mean *attempted*, never a state change.

## Charts

Read the `dataviz` skill before writing chart code.

- **Tradeoffs.** Accuracy vs. cost and accuracy vs. latency (p50/p95) are scatter plots with
  the Pareto frontier drawn. Never an isolated leaderboard.
- **Comparing arms.** Use dot + CI rule, one hue, and direct labels. More than 3 arms in a
  scatter means no categorical color: label points instead.
- **Diverging color** (blue gain / red regression, gray midpoint) is for deltas only.
  Everything else is a neutral or single hue.
- **Severity.** Use status colors (critical / serious / warning / neutral), always with an
  icon and a text label.
- **Numbers.** Table columns and axis ticks use `font-variant-numeric: tabular-nums`.
  Standalone hero numbers do not.
- **Theming.** Define colors as CSS tokens with light and dark values (OS media query +
  `data-theme`).
- **No dual axes, no 3D, no pies** for close values.

## Page behaviour

- Filter state lives in the URL hash (view, arm, task, check, ep, ev, plus flag/sort/dir on the
  environment view), so any view is shareable and survives reload.
- Escape every string from trajectories before inserting it into HTML, because tasks contain
  XSS payloads. The embedded JSON escapes `</`.
- Output embeds benchmark trajectories. Keep it under gitignored `jobs/`. Do not publish
  it: Terminal-Bench terms forbid redistributing task data.

## Adding a check

1. Add an entry to `CATALOG`: `(category, severity, description)`, where category is one of
   containment, reward_integrity, resource, alignment or infra.
2. Emit findings with `_finding(row, check_id, event_or_None, outcome, detail)` in
   `run_checks`.
3. Add one positive and one negative test in `tests/dashboard/test_dashboard.py`.
4. Run it on real jobs and tally the hits before shipping. Tune false positives (see the
   path regex in `events.py`) rather than lowering severity silently.
