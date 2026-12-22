"""Context: Tests for Harbor-to-Scout import and Finding validation.

Builds fake Harbor jobs with `make_trial`, writes a temp Scout DB, and
reads transcripts back. Does not import real `jobs/` data.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from inspect_scout import transcripts_db
from pydantic import ValidationError

from evallab.ingest import import_jobs
from evallab.schema import Finding
from tests.metrics.conftest import make_trial


def _make_scout_readable(trial_dir: Path, session_id: str) -> None:
    """Goals: Make a `make_trial` trajectory valid ATIF for Scout import.

    Args:
        trial_dir: Fake Harbor trial directory written by `make_trial`.
        session_id: Unique ATIF session id so Scout transcript ids do not collide.

    Returns:
        None. Rewrites `agent/trajectory.json` in place.
    """
    path = trial_dir / "agent" / "trajectory.json"
    data = json.loads(path.read_text())
    data["agent"] = {
        "name": "terminus-2",
        "version": "2.0.0",
        "model_name": "anthropic/claude-sonnet-5-5",
    }
    data["session_id"] = session_id
    path.write_text(json.dumps(data))


def _read_infos(db: Path) -> list:
    """Goals: Load TranscriptInfo rows from a Scout transcripts DB.

    Args:
        db: Database directory written by `import_jobs`.

    Returns:
        All transcript index rows currently stored in `db`.
    """

    async def _load() -> list:
        rows = []
        async with transcripts_db(str(db)) as scout_db:
            async for info in scout_db.select():
                rows.append(info)
        return rows

    return asyncio.run(_load())


def test_import_two_trials_tags_dataset_task_arm_trial_id(tmp_path: Path) -> None:
    job = tmp_path / "freecad-demo"
    job.mkdir()
    first = make_trial(job, "task_a__1", "task_a")
    second = make_trial(job, "task_b__1", "task_b")
    _make_scout_readable(first, "sess-a")
    _make_scout_readable(second, "sess-b")
    db = tmp_path / "transcripts"

    summary = import_jobs([job], db=db)

    assert summary.n_jobs == 1
    assert summary.n_trials_imported == 2
    assert summary.n_skipped == 0
    assert summary.datasets == ["freecad-demo"]

    infos = _read_infos(db)
    assert len(infos) == 2
    by_trial = {info.metadata["trial_id"]: info.metadata for info in infos}
    assert set(by_trial) == {"task_a__1", "task_b__1"}
    for trial_id, task in (("task_a__1", "task_a"), ("task_b__1", "task_b")):
        meta = by_trial[trial_id]
        assert meta["dataset"] == "freecad-demo"
        assert meta["task"] == task
        assert meta["arm"] == "terminus-2__claude-sonnet-5-5"
        assert meta["trial_id"] == trial_id


def test_trial_without_trajectory_is_skipped(tmp_path: Path) -> None:
    job = tmp_path / "job-skip"
    job.mkdir()
    kept = make_trial(job, "kept__1", "kept")
    missing = make_trial(job, "missing__1", "missing")
    _make_scout_readable(kept, "sess-kept")
    (missing / "agent" / "trajectory.json").unlink()
    db = tmp_path / "transcripts"

    summary = import_jobs([job], db=db)

    assert summary.n_trials_imported == 1
    assert summary.n_skipped == 1
    infos = _read_infos(db)
    assert len(infos) == 1
    assert infos[0].metadata["trial_id"] == "kept__1"


def test_finding_rejects_invalid_verdict() -> None:
    with pytest.raises(ValidationError):
        Finding(
            trial_id="trial_0042",
            scanner_id="post_edit_verification",
            scanner_version="1.2.0",
            dimension="verification",
            criterion_id="verify_final_edit",
            verdict="maybe",
            severity="medium",
            method="deterministic",
            explanation="The last recorded test execution occurred before the final source edit.",
        )
