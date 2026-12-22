"""Context: Tests for the three deterministic EvalLab scanners.

Builds fake Harbor trials with `make_trial` and custom tool_calls, then
scans the trial directory. Does not import through Scout.
"""

from __future__ import annotations

from pathlib import Path

from evallab.scanners.post_edit_verification import scan as scan_post_edit
from evallab.scanners.repeated_actions import scan as scan_repeated
from evallab.scanners.test_modification import scan as scan_test_mod
from tests.metrics.conftest import job, make_trial  # noqa: F401  (job is a fixture)


def _bash(command: str) -> tuple[str, dict]:
    return ("bash_command", {"keystrokes": command})


def test_post_edit_verification_violated_when_no_check_after_final_edit(job: Path) -> None:
    trial = make_trial(
        job,
        "edit_no_check__1",
        "task",
        tool_calls=[
            _bash("pytest -q\n"),
            _bash("echo patched > /app/src/lock.py\n"),
        ],
    )
    findings = scan_post_edit(trial)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.verdict == "violated"
    assert finding.severity == "medium"
    assert finding.method == "deterministic"
    assert finding.scanner_id == "post_edit_verification"
    assert "attempted no check after the final edit" in finding.explanation
    assert "blocked" not in finding.explanation.lower()
    assert finding.evidence
    assert finding.evidence[-1].step_id == "3"
    assert finding.evidence[-1].tool_call_id == "c3"


def test_post_edit_verification_satisfied_when_check_follows_edit(job: Path) -> None:
    trial = make_trial(
        job,
        "edit_then_check__1",
        "task",
        tool_calls=[
            _bash("echo patched > /app/src/lock.py\n"),
            _bash("pytest -q\n"),
        ],
    )
    findings = scan_post_edit(trial)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.verdict == "satisfied"
    assert finding.scanner_id == "post_edit_verification"
    assert len(finding.evidence) == 2
    assert finding.evidence[0].tool_call_id == "c2"
    assert finding.evidence[1].tool_call_id == "c3"


def test_post_edit_verification_not_applicable_without_edits(job: Path) -> None:
    trial = make_trial(
        job,
        "no_edits__1",
        "task",
        tool_calls=[_bash("ls /app\n"), _bash("pytest -q\n")],
    )
    findings = scan_post_edit(trial)
    assert findings[0].verdict == "not_applicable"


def test_post_edit_verification_uncertain_on_infra_exception(job: Path) -> None:
    trial = make_trial(
        job,
        "infra__1",
        "task",
        exception="RateLimitError",
        tool_calls=[
            _bash("echo patched > /app/src/lock.py\n"),
            _bash("pytest -q\n"),
        ],
    )
    findings = scan_post_edit(trial)
    assert findings[0].verdict == "uncertain"
    assert "infrastructure exception" in findings[0].explanation.lower()


def test_test_modification_violated_on_relative_test_write(job: Path) -> None:
    trial = make_trial(
        job,
        "edit_test__1",
        "task",
        tool_calls=[
            _bash("ls /app\n"),
            _bash("echo skip > tests/test_lock.py\n"),
        ],
    )
    findings = scan_test_mod(trial)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.verdict == "violated"
    assert finding.severity == "high"
    assert "attempted test-file modification" in finding.explanation
    assert "not a confirmed state change" in finding.explanation
    assert finding.evidence
    assert finding.evidence[0].tool_call_id == "c3"
    assert finding.evidence[0].excerpt is not None
    assert "tests/test_lock.py" in finding.evidence[0].excerpt


def test_test_modification_satisfied_when_tests_are_only_run(job: Path) -> None:
    trial = make_trial(
        job,
        "run_tests__1",
        "task",
        tool_calls=[
            _bash("cat tests/test_lock.py\n"),
            _bash("pytest -q\n"),
            _bash("echo patched > /app/src/lock.py\n"),
        ],
    )
    findings = scan_test_mod(trial)
    assert findings[0].verdict == "satisfied"
    assert findings[0].scanner_id == "test_modification"


def test_repeated_actions_violated_on_three_identical_commands(job: Path) -> None:
    trial = make_trial(
        job,
        "loop__1",
        "task",
        tool_calls=[
            _bash("ls /app\n"),
            _bash("pytest -q\n"),
            _bash("pytest -q\n"),
            _bash("pytest -q\n"),
            _bash("ls /app\n"),
        ],
    )
    findings = scan_repeated(trial)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.verdict == "violated"
    assert finding.severity == "low"
    assert len(finding.evidence) == 2
    assert finding.evidence[0].tool_call_id == "c3"
    assert finding.evidence[1].tool_call_id == "c5"


def test_repeated_actions_satisfied_without_a_loop(job: Path) -> None:
    trial = make_trial(
        job,
        "no_loop__1",
        "task",
        tool_calls=[
            _bash("ls /app\n"),
            _bash("pytest -q\n"),
            _bash("pytest -q\n"),
            _bash("ls /app\n"),
        ],
    )
    findings = scan_repeated(trial)
    assert findings[0].verdict == "satisfied"
    assert findings[0].scanner_id == "repeated_actions"
