"""Context: Run an EvalLab suite against transcripts in a Scout DB.

`scan.py` sits between a Scout transcripts database and `findings.jsonl`.
Each transcript is resolved to a Harbor trial dir, then every suite scanner
runs against that dir. Hybrid scanners receive the judge model.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from inspect_scout import transcripts_db

from evallab.scanners import DETERMINISTIC, HYBRID
from evallab.schema import Finding
from evallab.suites import Suite, load_suite, suite_needs_model

DEFAULT_SCANS_ROOT = Path("scans")


@dataclass
class ScanFilters:
    """Optional transcript filters applied before scanning."""

    dataset: str | None = None
    task: str | None = None
    arm: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return {"dataset": self.dataset, "task": self.task, "arm": self.arm}


@dataclass
class ScanSummary:
    """Counts and output paths from one suite scan."""

    suite_name: str
    out_dir: Path
    n_transcripts: int
    n_findings: int
    findings_path: Path
    manifest_path: Path


class ModelRequiredError(ValueError):
    """Raised when a suite includes a hybrid scanner and no model is set."""


def default_scan_dir(suite_name: str) -> Path:
    """Return the default output directory for a named suite."""
    return DEFAULT_SCANS_ROOT / suite_name


def resolve_trial_dir(metadata: dict[str, Any]) -> Path:
    """Goals: Locate the Harbor trial directory for one transcript.

    Args:
        metadata: Scout transcript metadata written at import.

    Returns:
        Trial directory that contains `result.json` and `agent/`.

    Raises:
        FileNotFoundError: When neither `trajectory_uri` nor `job_dir` plus
            trial id identifies a trial directory.
    """
    trajectory_uri = metadata.get("trajectory_uri")
    if trajectory_uri:
        trajectory = Path(str(trajectory_uri))
        # NOTE: Import stores the ATIF file path. The trial dir is the parent
        # of `agent/trajectory.json`.
        if trajectory.name == "trajectory.json" and trajectory.parent.name == "agent":
            return trajectory.parent.parent
        if trajectory.parent.name == "agent":
            return trajectory.parent.parent
        return trajectory.parent
    job_dir = metadata.get("job_dir")
    trial_id = metadata.get("trial_id")
    if job_dir and trial_id:
        return Path(str(job_dir)) / str(trial_id)
    raise FileNotFoundError(
        "transcript metadata has no trajectory_uri and no job_dir plus trial_id"
    )


def scan_suite(
    suite: Suite | Path | str,
    db: Path | str,
    *,
    out_dir: Path | str | None = None,
    filters: ScanFilters | None = None,
    model: str | None = None,
) -> ScanSummary:
    """Goals: Scan filtered Scout transcripts with every scanner in a suite.

    Args:
        suite: Loaded Suite or path to a suite YAML file.
        db: Scout transcripts database directory.
        out_dir: Directory for `findings.jsonl` and `scan.json`. Defaults to
            `scans/<suite-name>/`.
        filters: Optional dataset, task, and arm filters.
        model: Judge model for hybrid scanners. Overrides `suite.model`.

    Returns:
        ScanSummary with output paths and finding counts.

    Raises:
        ModelRequiredError: When the suite includes a hybrid scanner and
            neither `model` nor `suite.model` is set.
        ValueError: When the suite YAML is invalid.
    """
    loaded = suite if isinstance(suite, Suite) else load_suite(suite)
    resolved_model = model if model is not None else loaded.model
    if suite_needs_model(loaded) and not resolved_model:
        raise ModelRequiredError(
            "suite includes a hybrid scanner and requires --model "
            "(or a suite `model` value) before scanning"
        )
    scan_filters = filters or ScanFilters()
    db_path = Path(db).expanduser()
    destination = Path(out_dir).expanduser() if out_dir is not None else default_scan_dir(loaded.name)
    destination.mkdir(parents=True, exist_ok=True)

    trials = asyncio.run(_load_trials(db_path, scan_filters))
    records: list[dict[str, Any]] = []
    for trial in trials:
        trial_dir = resolve_trial_dir(trial["metadata"])
        for scanner_id in loaded.scanners:
            findings = _run_scanner(scanner_id, trial_dir, resolved_model)
            for finding in findings:
                records.append(_finding_record(finding, trial["metadata"]))

    findings_path = destination / "findings.jsonl"
    with findings_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    manifest = {
        "suite": loaded.name,
        "version": loaded.version,
        "db": str(db_path),
        "filters": scan_filters.as_dict(),
        "model": resolved_model,
        "n_transcripts": len(trials),
        "n_findings": len(records),
        "scanners": list(loaded.scanners),
    }
    manifest_path = destination / "scan.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return ScanSummary(
        suite_name=loaded.name,
        out_dir=destination,
        n_transcripts=len(trials),
        n_findings=len(records),
        findings_path=findings_path,
        manifest_path=manifest_path,
    )


async def _load_trials(db: Path, filters: ScanFilters) -> list[dict[str, Any]]:
    """Goals: Read Scout index rows and keep one row per matching trial.

    Args:
        db: Scout transcripts database directory.
        filters: Dataset, task, and arm filters. None means no filter.

    Returns:
        Trial dicts with `trial_id` and `metadata`, unique by trial id.
    """
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    async with transcripts_db(str(db)) as scout_db:
        async for info in scout_db.select():
            metadata = dict(info.metadata or {})
            if not _matches_filters(metadata, filters):
                continue
            trial_id = str(metadata.get("trial_id") or info.transcript_id)
            if trial_id in seen:
                continue
            seen.add(trial_id)
            rows.append({"trial_id": trial_id, "metadata": metadata})
    return rows


def _matches_filters(metadata: dict[str, Any], filters: ScanFilters) -> bool:
    """Goals: Decide whether one transcript matches the scan filters.

    Args:
        metadata: Scout transcript metadata.
        filters: Dataset, task, and arm values. None skips that field.

    Returns:
        True when every set filter equals the metadata value.
    """
    if filters.dataset is not None and metadata.get("dataset") != filters.dataset:
        return False
    if filters.task is not None and metadata.get("task") != filters.task:
        return False
    if filters.arm is not None and metadata.get("arm") != filters.arm:
        return False
    return True


def _run_scanner(
    scanner_id: str,
    trial_dir: Path,
    model: str | None,
) -> list[Finding]:
    """Goals: Run one registered scanner against a trial directory.

    Args:
        scanner_id: Id from DETERMINISTIC or HYBRID.
        trial_dir: Harbor trial directory to scan.
        model: Judge model passed to hybrid scanners.

    Returns:
        Findings emitted by the scanner.
    """
    if scanner_id in DETERMINISTIC:
        return DETERMINISTIC[scanner_id](trial_dir)
    if scanner_id in HYBRID:
        return HYBRID[scanner_id](trial_dir, model=model)
    raise ValueError(f"unknown scanner id: {scanner_id}")


def _finding_record(finding: Finding, metadata: dict[str, Any]) -> dict[str, Any]:
    """Goals: Serialize a Finding and attach dataset, task, and arm.

    Args:
        finding: Scanner Finding for one trial.
        metadata: Transcript metadata used for grouping in the report.

    Returns:
        JSON-ready dict with Finding fields plus dataset, task, and arm.
    """
    record = finding.model_dump(mode="json")
    record["dataset"] = metadata.get("dataset")
    record["task"] = metadata.get("task")
    record["arm"] = metadata.get("arm")
    return record
