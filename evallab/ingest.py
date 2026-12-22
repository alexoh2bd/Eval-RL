"""Context: Import Harbor ATIF trials into an Inspect Scout transcript DB.

`ingest.py` sits between Harbor job directories (`result.json` plus
`agent/trajectory.json`) and a Scout parquet database. Later scan and view
commands read the same DB. Trial discovery reuses `metrics.collect`.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from inspect_scout import Transcript, transcripts_db
from inspect_scout.sources import atif

from evallab.schema import (
    ManifestExecution,
    ManifestVerifier,
    ManifestVersions,
    TrialManifest,
)
from metrics.collect import agent_label, find_trial_dirs, load_json

DEFAULT_DB = Path("transcripts")
TRAJECTORY_NAME = "trajectory.json"


@dataclass
class ImportSummary:
    """Counts and dataset names returned after one import run."""

    n_jobs: int
    n_trials_imported: int
    n_skipped: int
    datasets: list[str]


def import_jobs(
    jobs: Sequence[Path | str],
    db: Path | str = DEFAULT_DB,
) -> ImportSummary:
    """Goals: Import one or more Harbor job roots into a Scout transcripts DB.

    Args:
        jobs: Harbor job roots, parent dirs of jobs, or trial dirs.
        db: Scout transcripts database directory. Defaults to `transcripts/`.

    Returns:
        Counts of jobs, imported trials, skipped trials, and dataset names.
    """
    import asyncio

    return asyncio.run(import_jobs_async(jobs, db=db))


async def import_jobs_async(
    jobs: Sequence[Path | str],
    db: Path | str = DEFAULT_DB,
) -> ImportSummary:
    """Goals: Async import of Harbor trials into a Scout transcripts DB.

    Args:
        jobs: Harbor job roots, parent dirs of jobs, or trial dirs.
        db: Scout transcripts database directory. Defaults to `transcripts/`.

    Returns:
        Counts of jobs, imported trials, skipped trials, and dataset names.
    """
    job_roots = [Path(job).expanduser().resolve() for job in jobs]
    db_path = Path(db).expanduser()
    pending: list[Transcript] = []
    n_imported = 0
    n_skipped = 0
    datasets: list[str] = []

    for job_root in job_roots:
        dataset = job_root.name
        datasets.append(dataset)
        trial_dirs = find_trial_dirs([job_root])
        records = [_trial_record(trial_dir, job_root, dataset) for trial_dir in trial_dirs]
        _assign_attempts(records)
        for record in records:
            if record["trajectory"] is None:
                n_skipped += 1
                continue
            tagged = await _transcripts_for_trial(record)
            if not tagged:
                n_skipped += 1
                continue
            pending.extend(tagged)
            n_imported += 1

    db_path.mkdir(parents=True, exist_ok=True)
    async with transcripts_db(str(db_path)) as scout_db:
        if pending:
            await scout_db.insert(pending)

    return ImportSummary(
        n_jobs=len(job_roots),
        n_trials_imported=n_imported,
        n_skipped=n_skipped,
        datasets=datasets,
    )


def _trial_record(trial_dir: Path, job_root: Path, dataset: str) -> dict[str, Any]:
    """Goals: Read Harbor result and trajectory paths for one trial dir.

    Args:
        trial_dir: Directory whose `result.json` has `trial_name`.
        job_root: Job path the user passed, used as the dataset root.
        dataset: Job root directory name stored on the transcript.

    Returns:
        A dict with result payload, labels, trajectory path, and skip flag.
    """
    result = load_json(trial_dir / "result.json")
    cfg = result.get("config") or {}
    agent_cfg = cfg.get("agent") or {}
    agent_name = agent_cfg.get("name") or (result.get("agent_info") or {}).get("name")
    model_name = agent_cfg.get("model_name")
    if not model_name:
        model_info = (result.get("agent_info") or {}).get("model_info") or {}
        model_name = "/".join(
            part for part in (model_info.get("provider"), model_info.get("name")) if part
        ) or None
    trajectory = trial_dir / "agent" / TRAJECTORY_NAME
    return {
        "trial_dir": trial_dir,
        "job_root": job_root,
        "dataset": dataset,
        "result": result,
        "trial_id": result.get("trial_name"),
        "task": result.get("task_name"),
        "arm": agent_label(agent_name, model_name),
        "started_at": result.get("started_at") or "",
        "trajectory": trajectory if trajectory.is_file() else None,
        "attempt": None,
    }


def _assign_attempts(records: list[dict[str, Any]]) -> None:
    """Goals: Number attempts within each (arm, task) group by start time.

    Args:
        records: Trial records from one job root. Mutated in place.

    Returns:
        None. Each record gains a 1-based `attempt` index.
    """
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[(str(record["arm"]), str(record["task"]))].append(record)
    for group in groups.values():
        ordered = sorted(group, key=lambda row: (row["started_at"], row["trial_id"] or ""))
        for index, record in enumerate(ordered, start=1):
            record["attempt"] = index


def build_manifest(record: dict[str, Any]) -> TrialManifest:
    """Goals: Build the reduced TrialManifest for one Harbor trial.

    Args:
        record: Trial record from `_trial_record`, including `attempt`.

    Returns:
        TrialManifest with versions, execution URIs, and original rewards.
    """
    result = record["result"]
    trial_dir: Path = record["trial_dir"]
    cfg = result.get("config") or {}
    agent_info = result.get("agent_info") or {}
    verifier_result = result.get("verifier_result") or {}
    rewards = dict(verifier_result.get("rewards") or {})
    reward_valid = _reward_valid(result)
    exception = result.get("exception_info") or {}
    artifact_manifest = trial_dir / "artifacts" / "manifest.json"
    trajectory = record["trajectory"]
    status = "error" if exception else ("completed" if result.get("finished_at") else None)
    verifier_status = None
    if result.get("verifier"):
        verifier_status = "completed" if (result.get("verifier") or {}).get("finished_at") else "started"
    elif verifier_result:
        verifier_status = "completed"
    return TrialManifest(
        trial_id=str(record["trial_id"]),
        run_id=cfg.get("job_id") or record["job_root"].name,
        task_id=str(record["task"] or ""),
        attempt=record["attempt"],
        versions=ManifestVersions(
            task=result.get("task_checksum"),
            verifier=None,
            rubric=None,
            harness=agent_info.get("version"),
        ),
        execution=ManifestExecution(
            status=status,
            trajectory_uri=str(trajectory) if trajectory is not None else None,
            artifact_manifest_uri=str(artifact_manifest) if artifact_manifest.is_file() else None,
        ),
        verifier=ManifestVerifier(
            status=verifier_status,
            reward_valid=reward_valid,
            rewards=rewards,
        ),
    )


def _reward_valid(result: dict[str, Any]) -> bool | None:
    """Goals: Read Harbor's reward_valid flag when the trial recorded it.

    Args:
        result: Parsed Harbor `result.json` for one trial.

    Returns:
        The recorded boolean, or None when Harbor omitted the field.
    """
    for container in (
        result,
        result.get("verifier_result") or {},
        result.get("verifier") or {},
    ):
        if isinstance(container, dict) and "reward_valid" in container:
            value = container["reward_valid"]
            return None if value is None else bool(value)
    return None


def transcript_metadata(record: dict[str, Any], manifest: TrialManifest) -> dict[str, Any]:
    """Goals: Flatten filter tags and TrialManifest fields for Scout metadata.

    Args:
        record: Trial record with dataset, job root, task, arm, and trial id.
        manifest: Reduced manifest built from the same trial.

    Returns:
        JSON-scalar metadata. Nested values are stored as JSON strings because
        Scout serializes non-scalar metadata that way on read-back.
        `task_id` is omitted here because Scout reserves that name as a
        first-class column; the same value is stored under `task`.
    """
    exception = (record["result"].get("exception_info") or {}).get("exception_type")
    rewards = manifest.verifier.rewards
    reward = rewards.get("reward")
    if reward is None and len(rewards) == 1:
        reward = next(iter(rewards.values()))
    metadata: dict[str, Any] = {
        "dataset": record["dataset"],
        "job_dir": str(record["job_root"]),
        "task": record["task"],
        "arm": record["arm"],
        "trial_id": record["trial_id"],
        "run_id": manifest.run_id,
        "attempt": manifest.attempt,
        "execution_status": manifest.execution.status,
        "trajectory_uri": manifest.execution.trajectory_uri,
        "versions_task": manifest.versions.task,
        "versions_harness": manifest.versions.harness,
        "verifier_status": manifest.verifier.status,
        "rewards": json.dumps(rewards, sort_keys=True),
        "manifest": manifest.model_dump_json(),
    }
    if manifest.execution.artifact_manifest_uri is not None:
        metadata["artifact_manifest_uri"] = manifest.execution.artifact_manifest_uri
    if reward is not None:
        metadata["reward"] = reward
    if manifest.verifier.reward_valid is not None:
        metadata["reward_valid"] = manifest.verifier.reward_valid
    if exception:
        metadata["exception_type"] = exception
    return metadata


async def _transcripts_for_trial(record: dict[str, Any]) -> list[Transcript]:
    """Goals: Import a trial's parent ATIF file and referenced subagent files.

    Args:
        record: Trial record whose `trajectory` path exists.

    Returns:
        Tagged Scout transcripts. Empty when Scout cannot parse the ATIF files.
    """
    trial_dir: Path = record["trial_dir"]
    agent_dir = trial_dir / "agent"
    manifest = build_manifest(record)
    tags = transcript_metadata(record, manifest)
    imported: list[Transcript] = []
    # NOTE: Point atif at the agent dir so parent and sibling subagent files
    # are discovered in one pass. Scout inlines referenced subagent files.
    async for transcript in atif(path=str(agent_dir)):
        imported.append(_tag_transcript(transcript, record, tags, manifest))
    return imported


def _tag_transcript(
    transcript: Transcript,
    record: dict[str, Any],
    tags: dict[str, Any],
    manifest: TrialManifest,
) -> Transcript:
    """Goals: Attach EvalLab filter tags to a Scout transcript.

    Args:
        transcript: Transcript yielded by Scout's `atif` source.
        record: Trial record used for first-class Scout fields.
        tags: Flattened metadata from `transcript_metadata`.
        manifest: Reduced manifest for score and error fields.

    Returns:
        The same transcript with metadata and join fields filled in.
    """
    transcript.metadata.update(tags)
    transcript.task_set = record["dataset"]
    transcript.task_id = record["task"]
    transcript.task_repeat = manifest.attempt
    rewards = manifest.verifier.rewards
    reward = rewards.get("reward")
    if reward is None and len(rewards) == 1:
        reward = next(iter(rewards.values()))
    if reward is not None:
        transcript.score = reward
    exception = (record["result"].get("exception_info") or {}).get("exception_type")
    if exception:
        transcript.error = exception
    # NOTE: Harbor files are all named trajectory.json. Without session_id,
    # Scout's fallback transcript_id collides across trials, so use trial_id.
    if not transcript.transcript_id or transcript.transcript_id in {
        "trajectory",
        "unknown",
    }:
        transcript.transcript_id = str(record["trial_id"])
    return transcript
