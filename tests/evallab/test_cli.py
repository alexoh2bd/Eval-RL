"""Context: Tests for EvalLab scan, report, and view CLI commands.

Builds a temp Harbor job, imports it into a Scout DB, and runs the
deterministic integrity scanners. Hybrid model checks and view argv are
asserted without calling a judge or starting the Scout server.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from evallab.cli import main
from evallab.ingest import import_jobs
from evallab.suites import load_suite
from tests.evallab.test_ingest import _make_scout_readable
from tests.metrics.conftest import make_trial

INTEGRITY_SUITE = Path("configs/suites/integrity.yaml")
DETERMINISTIC_IDS = [
    "test_modification",
    "post_edit_verification",
    "repeated_actions",
]


def _import_job(tmp_path: Path, dataset: str = "freecad-demo") -> tuple[Path, Path]:
    """Goals: Write two Scout-readable trials and import them into a temp DB.

    Args:
        tmp_path: Pytest temp directory.
        dataset: Job directory name stored as the transcript dataset.

    Returns:
        `(job_dir, db_dir)` after a successful import.
    """
    job = tmp_path / dataset
    job.mkdir()
    first = make_trial(job, "task_a__1", "task_a")
    second = make_trial(job, "task_b__1", "task_b")
    _make_scout_readable(first, "sess-a")
    _make_scout_readable(second, "sess-b")
    db = tmp_path / "transcripts"
    import_jobs([job], db=db)
    return job, db


def _write_deterministic_suite(path: Path) -> Path:
    """Goals: Write a suite YAML that lists only the three deterministic scanners.

    Args:
        path: Destination YAML path.

    Returns:
        The same path after writing.
    """
    payload = {
        "name": "deterministic",
        "version": "1.0",
        "scanners": list(DETERMINISTIC_IDS),
        "model": None,
    }
    path.write_text(yaml.safe_dump(payload))
    return path


def _read_findings(path: Path) -> list[dict]:
    """Goals: Load finding records from a scan output directory.

    Args:
        path: Scan directory containing findings.jsonl.

    Returns:
        Parsed finding dicts, one per JSONL row.
    """
    rows = []
    for line in (path / "findings.jsonl").read_text().splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def test_load_integrity_suite_lists_five_scanners() -> None:
    suite = load_suite(INTEGRITY_SUITE)
    assert suite.name == "integrity"
    assert suite.scanners == [
        "test_modification",
        "post_edit_verification",
        "repeated_actions",
        "unresolved_errors",
        "false_completion_claim",
    ]


def test_scan_deterministic_suite_writes_one_row_per_trial_per_scanner(
    tmp_path: Path,
) -> None:
    _, db = _import_job(tmp_path)
    suite_path = _write_deterministic_suite(tmp_path / "deterministic.yaml")
    out = tmp_path / "scans"
    code = main(
        [
            "scan",
            "--suite",
            str(suite_path),
            "--db",
            str(db),
            "-o",
            str(out),
        ]
    )
    assert code == 0
    findings = _read_findings(out)
    assert len(findings) == 2 * len(DETERMINISTIC_IDS)
    scanners = {row["scanner_id"] for row in findings}
    assert scanners == set(DETERMINISTIC_IDS)
    for row in findings:
        assert row["dataset"] == "freecad-demo"
        assert row["task"] in {"task_a", "task_b"}
        assert row["arm"] == "terminus-2__claude-sonnet-5-5"
        assert row["verdict"]
        assert "evidence" in row
    manifest = json.loads((out / "scan.json").read_text())
    assert manifest["n_transcripts"] == 2
    assert manifest["n_findings"] == 6
    assert manifest["scanners"] == DETERMINISTIC_IDS


def test_scan_dataset_filter_and_missing_dataset(tmp_path: Path) -> None:
    _, db = _import_job(tmp_path)
    suite_path = _write_deterministic_suite(tmp_path / "deterministic.yaml")
    matched = tmp_path / "matched"
    missing = tmp_path / "missing"
    assert (
        main(
            [
                "scan",
                "--suite",
                str(suite_path),
                "--db",
                str(db),
                "--dataset",
                "freecad-demo",
                "-o",
                str(matched),
            ]
        )
        == 0
    )
    assert len(_read_findings(matched)) == 2 * len(DETERMINISTIC_IDS)
    assert (
        main(
            [
                "scan",
                "--suite",
                str(suite_path),
                "--db",
                str(db),
                "--dataset",
                "does-not-exist",
                "-o",
                str(missing),
            ]
        )
        == 0
    )
    assert _read_findings(missing) == []


def test_report_includes_n_and_ci(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, db = _import_job(tmp_path)
    suite_path = _write_deterministic_suite(tmp_path / "deterministic.yaml")
    out = tmp_path / "scans"
    assert main(["scan", "--suite", str(suite_path), "--db", str(db), "-o", str(out)]) == 0
    report_json = tmp_path / "report.json"
    assert main(["report", str(out), "--out", str(report_json)]) == 0
    printed = capsys.readouterr().out
    assert "n_tasks" in printed
    assert "n_trials" in printed
    payload = json.loads(report_json.read_text())
    assert payload["rows"]
    row = payload["rows"][0]
    assert "n_tasks" in row
    assert "n_trials" in row
    assert "ci_low" in row
    assert "ci_high" in row
    assert str(row["n_tasks"]) in printed
    assert str(row["n_trials"]) in printed


def test_view_builds_loopback_scout_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, list[str]] = {}

    def fake_run(command, check=False):
        captured["command"] = list(command)
        return type("Completed", (), {"returncode": 0})()

    monkeypatch.setattr("evallab.cli.subprocess.run", fake_run)
    db = tmp_path / "transcripts"
    db.mkdir()
    scans = tmp_path / "scans" / "integrity"
    scans.mkdir(parents=True)
    code = main(
        [
            "view",
            "--db",
            str(db),
            "--scans",
            str(scans),
            "--no-browser",
        ]
    )
    assert code == 0
    command = captured["command"]
    joined = " ".join(command)
    assert "view" in command
    assert str(db) in command or str(db) in joined
    assert "127.0.0.1" in command or "-T" in command or "--transcripts" in command


def test_hybrid_suite_without_model_exits_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, db = _import_job(tmp_path)
    code = main(
        [
            "scan",
            "--suite",
            str(INTEGRITY_SUITE),
            "--db",
            str(db),
            "-o",
            str(tmp_path / "hybrid-scan"),
        ]
    )
    assert code != 0
    err = capsys.readouterr().err
    assert "model" in err.lower()
