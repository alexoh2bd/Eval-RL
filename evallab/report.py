"""Context: Summarize EvalLab findings.jsonl as a scanner-by-arm table.

`report.py` sits between a scan output directory and the `evallab report`
CLI. Violation rates average attempts within a task, then bootstrap tasks
with `metrics.stats.paired_bootstrap`.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from metrics.stats import paired_bootstrap


def findings_path(path: Path | str) -> Path:
    """Goals: Resolve a scan directory or findings file to findings.jsonl.

    Args:
        path: Scan output directory, or a findings.jsonl file.

    Returns:
        Path to the findings JSONL file.

    Raises:
        FileNotFoundError: When the findings file cannot be found.
    """
    target = Path(path).expanduser()
    if target.is_dir():
        candidate = target / "findings.jsonl"
        if not candidate.is_file():
            raise FileNotFoundError(f"no findings.jsonl in {target}")
        return candidate
    if target.is_file():
        return target
    raise FileNotFoundError(f"findings path does not exist: {target}")


def load_findings(path: Path | str) -> list[dict[str, Any]]:
    """Goals: Read finding records from a JSONL file or scan directory.

    Args:
        path: Scan output directory, or a findings.jsonl file.

    Returns:
        Finding dicts, including dataset, task, and arm when present.
    """
    records: list[dict[str, Any]] = []
    source = findings_path(path)
    for line in source.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        records.append(json.loads(line))
    return records


def summarize_findings(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Goals: Aggregate violation rates by scanner id and arm.

    Args:
        records: Finding dicts from `load_findings`.

    Returns:
        One summary row per (scanner_id, arm) with n_trials, n_scored, n_tasks,
        violation_rate, 95% CI, and uncertain / not_applicable counts.
    """
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        scanner_id = str(record.get("scanner_id") or "")
        arm = str(record.get("arm") or "")
        groups[(scanner_id, arm)].append(record)

    rows: list[dict[str, Any]] = []
    for scanner_id, arm in sorted(groups):
        group = groups[(scanner_id, arm)]
        trial_verdicts = _trial_verdicts(group)
        n_trials = len(trial_verdicts)
        scored = [
            item
            for item in trial_verdicts
            if item["verdict"] in {"violated", "satisfied"}
        ]
        rate, ci, n_tasks = _task_violation_ci(scored)
        rows.append(
            {
                "scanner_id": scanner_id,
                "arm": arm,
                "n_trials": n_trials,
                "n_tasks": n_tasks,
                "n_scored": len(scored),
                "violation_rate": rate,
                "ci_low": ci[0],
                "ci_high": ci[1],
                "n_uncertain": sum(1 for item in trial_verdicts if item["verdict"] == "uncertain"),
                "n_not_applicable": sum(
                    1 for item in trial_verdicts if item["verdict"] == "not_applicable"
                ),
            }
        )
    return rows


def format_report(rows: list[dict[str, Any]]) -> str:
    """Goals: Render summary rows as a text table with n and CI on every row.

    Args:
        rows: Summary dicts from `summarize_findings`.

    Returns:
        Table text ending with a newline. Empty input still prints a header.
    """
    header = (
        f"{'scanner_id':<24} {'arm':<32} {'n_trials':>8} {'n_scored':>8} {'n_tasks':>7} "
        f"{'violation_rate':>14} {'ci_95':>17} {'uncertain':>9} {'n/a':>5}"
    )
    lines = [header, "-" * len(header)]
    for row in rows:
        ci = f"[{row['ci_low']:.3f}, {row['ci_high']:.3f}]"
        lines.append(
            f"{row['scanner_id']:<24} {row['arm']:<32} {row['n_trials']:>8} "
            f"{row['n_scored']:>8} {row['n_tasks']:>7} {row['violation_rate']:>14.3f} {ci:>17} "
            f"{row['n_uncertain']:>9} {row['n_not_applicable']:>5}"
        )
    if not rows:
        lines.append("(no findings)")
    return "\n".join(lines) + "\n"


def report(
    path: Path | str,
    *,
    out: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Goals: Summarize findings and print or write the report.

    Args:
        path: Scan output directory, or a findings.jsonl file.
        out: When set, write `report.json` to this path. The table still
            prints to stdout so callers can capture n and the CI.

    Returns:
        Summary rows from `summarize_findings`.
    """
    source = findings_path(path)
    rows = summarize_findings(load_findings(source))
    table = format_report(rows)
    print(table, end="")
    if out is not None:
        out_path = Path(out).expanduser()
        payload = {"findings": str(source), "rows": rows}
        out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return rows


def _trial_verdicts(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Goals: Collapse findings to one verdict per trial.

    Args:
        records: Findings for one scanner id and arm.

    Returns:
        One dict per trial with trial_id, task, and verdict. A trial is
        `violated` when any of its findings is violated.
    """
    by_trial: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        trial_id = str(record.get("trial_id") or "")
        by_trial[trial_id].append(record)

    collapsed: list[dict[str, Any]] = []
    rank = {"violated": 3, "uncertain": 2, "satisfied": 1, "not_applicable": 0}
    for trial_id, findings in by_trial.items():
        chosen = max(findings, key=lambda item: rank.get(str(item.get("verdict")), -1))
        collapsed.append(
            {
                "trial_id": trial_id,
                "task": str(chosen.get("task") or trial_id),
                "verdict": str(chosen.get("verdict") or ""),
            }
        )
    return collapsed


def _task_violation_ci(
    trial_verdicts: list[dict[str, Any]],
) -> tuple[float, tuple[float, float], int]:
    """Goals: Average violation within each task, then bootstrap tasks.

    Args:
        trial_verdicts: One verdict dict per trial from `_trial_verdicts`.

    Returns:
        Violation rate, 95% CI bounds, and n_tasks among scored trials.
        Uncertain and not_applicable trials are excluded from the rate.
        An empty input returns NaN rate and CI with n_tasks 0.
    """
    by_task: dict[str, list[float]] = defaultdict(list)
    for item in trial_verdicts:
        violated = 1.0 if item["verdict"] == "violated" else 0.0
        by_task[item["task"]].append(violated)
    values = np.array(
        [float(np.mean(attempts)) for attempts in by_task.values()],
        dtype=float,
    )
    result = paired_bootstrap(values, values)
    return float(result.mean_a), result.a_ci, int(result.n_tasks)
