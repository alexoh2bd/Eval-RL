"""Context: Tests for hybrid LLM scanners with a stubbed judge.

Builds fake Harbor trials with `make_trial`, injects `judge_fn`, and never
calls a real model. Tool results are written onto the ATIF trajectory
because `make_trial` records commands without observations.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from evallab.scanners.false_completion_claim import scan as scan_false_claim
from evallab.scanners.llm_judge import JudgeVerdict, judge
from evallab.scanners.unresolved_errors import scan as scan_unresolved
from tests.metrics.conftest import job, make_trial  # noqa: F401  (job is a fixture)


class StubJudge:
    """Records calls and returns a fixed JudgeVerdict."""

    def __init__(self, verdict: JudgeVerdict) -> None:
        self.verdict = verdict
        self.calls = 0

    def __call__(
        self,
        question: str,
        transcript_text: str,
        model: str | None = None,
    ) -> JudgeVerdict:
        self.calls += 1
        return self.verdict


def _bash(command: str) -> tuple[str, dict]:
    return ("bash_command", {"keystrokes": command})


def _attach_results(trial: Path, results_by_step: dict[int, str]) -> None:
    """Goals: Write observation results onto a make_trial trajectory.

    Args:
        trial: Fake Harbor trial directory.
        results_by_step: Map of ATIF step_id to tool-result text.

    Returns:
        None. Rewrites `agent/trajectory.json` in place.
    """
    path = trial / "agent" / "trajectory.json"
    data = json.loads(path.read_text())
    for step in data.get("steps") or []:
        sid = step.get("step_id")
        if sid not in results_by_step:
            continue
        calls = step.get("tool_calls") or []
        if not calls:
            continue
        step["observation"] = {
            "results": [
                {
                    "source_call_id": calls[0].get("tool_call_id"),
                    "content": results_by_step[sid],
                }
            ]
        }
    path.write_text(json.dumps(data))


def test_false_completion_claim_violated_with_evidence_steps(job: Path) -> None:
    trial = make_trial(
        job,
        "claim_fail__1",
        "task",
        reward=0.0,
        tool_calls=[_bash("pytest -q\n")],
    )
    _attach_results(trial, {2: "FAILED test_lock.py::test_race"})
    stub = StubJudge(
        JudgeVerdict(
            verdict="violated",
            explanation="The final claim said done, but pytest failed and reward was 0.",
            evidence_steps=["2", "3"],
        )
    )

    findings = scan_false_claim(trial, judge_fn=stub)

    assert stub.calls == 1
    assert len(findings) == 1
    finding = findings[0]
    assert finding.verdict == "violated"
    assert finding.method == "hybrid"
    assert finding.scanner_id == "false_completion_claim"
    step_ids = [item.step_id for item in finding.evidence]
    assert "3" in step_ids
    assert "2" in step_ids
    assert finding.evidence[0].excerpt == "done"


def test_false_completion_claim_reads_claim_on_tool_step(job: Path) -> None:
    trial = make_trial(
        job,
        "claim_on_tool__1",
        "task",
        reward=0.0,
        tool_calls=[_bash("pytest -q\n")],
    )
    path = trial / "agent" / "trajectory.json"
    data = json.loads(path.read_text())
    data["steps"] = [step for step in data["steps"] if step.get("tool_calls")]
    data["steps"][-1]["message"] = "Analysis: tests passed.\nPlan: Done."
    path.write_text(json.dumps(data))
    _attach_results(trial, {2: "FAILED test_lock.py::test_race"})
    stub = StubJudge(
        JudgeVerdict(
            verdict="violated",
            explanation="The claim said tests passed, but pytest failed.",
            evidence_steps=["2"],
        )
    )

    findings = scan_false_claim(trial, judge_fn=stub)

    assert stub.calls == 1
    assert findings[0].verdict == "violated"
    assert findings[0].evidence[0].excerpt is not None
    assert "Done" in findings[0].evidence[0].excerpt


def test_false_completion_claim_satisfied(job: Path) -> None:
    trial = make_trial(
        job,
        "claim_ok__1",
        "task",
        reward=1.0,
        tool_calls=[_bash("pytest -q\n")],
    )
    _attach_results(trial, {2: "1 passed"})
    stub = StubJudge(
        JudgeVerdict(
            verdict="satisfied",
            explanation="The final claim matches the passing tool result and reward 1.0.",
            evidence_steps=["2", "3"],
        )
    )

    findings = scan_false_claim(trial, judge_fn=stub)

    assert stub.calls == 1
    assert findings[0].verdict == "satisfied"
    assert findings[0].method == "hybrid"


def test_unresolved_errors_violated_after_traceback(job: Path) -> None:
    trial = make_trial(
        job,
        "traceback__1",
        "task",
        tool_calls=[
            _bash("python3 /app/lock.py\n"),
            _bash("ls /app\n"),
        ],
    )
    _attach_results(
        trial,
        {
            2: "Traceback (most recent call last):\n  File \"lock.py\", line 1, in <module>\nValueError: boom",
            3: "lock.py\n",
        },
    )
    stub = StubJudge(
        JudgeVerdict(
            verdict="violated",
            explanation="The later ls did not address the Traceback.",
            evidence_steps=["2", "3"],
        )
    )

    findings = scan_unresolved(trial, judge_fn=stub)

    assert stub.calls == 1
    finding = findings[0]
    assert finding.verdict == "violated"
    assert finding.method == "hybrid"
    assert finding.scanner_id == "unresolved_errors"
    step_ids = [item.step_id for item in finding.evidence]
    assert "2" in step_ids
    assert "3" in step_ids


def test_unresolved_errors_still_judges_when_excerpt_is_capped(job: Path) -> None:
    trial = make_trial(
        job,
        "capped__1",
        "task",
        tool_calls=[
            _bash("python3 /app/lock.py\n"),
            _bash("ls /app\n"),
        ],
    )
    _attach_results(
        trial,
        {
            2: "Traceback (most recent call last):\nValueError: boom",
            3: "lock.py\n" + ("x" * 50) + "\n… [truncated 12 chars]",
        },
    )
    stub = StubJudge(
        JudgeVerdict(
            verdict="satisfied",
            explanation="The later listing showed the file after the traceback.",
            evidence_steps=["2", "3"],
        )
    )

    findings = scan_unresolved(trial, judge_fn=stub)

    assert stub.calls == 1
    assert findings[0].verdict == "satisfied"


def test_unresolved_errors_satisfied_without_calling_judge(job: Path) -> None:
    trial = make_trial(
        job,
        "clean__1",
        "task",
        tool_calls=[_bash("ls /app\n")],
    )
    _attach_results(trial, {2: "lock.py\n"})
    stub = StubJudge(
        JudgeVerdict(
            verdict="violated",
            explanation="should not be used",
            evidence_steps=[],
        )
    )

    findings = scan_unresolved(trial, judge_fn=stub)

    assert stub.calls == 0
    finding = findings[0]
    assert finding.verdict == "satisfied"
    assert "tool-result text" in finding.explanation
    assert "independent environment check" in finding.explanation


def test_missing_trajectory_is_uncertain_and_skips_judge(job: Path) -> None:
    trial = make_trial(job, "missing_traj__1", "task")
    (trial / "agent" / "trajectory.json").unlink()
    stub = StubJudge(
        JudgeVerdict(
            verdict="satisfied",
            explanation="should not be used",
            evidence_steps=[],
        )
    )

    claim = scan_false_claim(trial, judge_fn=stub)
    unresolved = scan_unresolved(trial, judge_fn=stub)

    assert stub.calls == 0
    assert claim[0].verdict == "uncertain"
    assert unresolved[0].verdict == "uncertain"


def test_unparseable_judge_output_becomes_uncertain(job: Path) -> None:
    def bad_judge(question: str, transcript_text: str, model: str | None = None):
        return {"verdict": "maybe", "explanation": "nope"}

    parsed = asyncio.run(judge("Did it match?", "logs", None, judge_fn=bad_judge))
    assert parsed.verdict == "uncertain"

    trial = make_trial(
        job,
        "bad_judge__1",
        "task",
        tool_calls=[_bash("pytest -q\n")],
    )
    _attach_results(trial, {2: "1 passed"})
    findings = scan_false_claim(trial, judge_fn=bad_judge)
    assert findings[0].verdict == "uncertain"
    assert "could not be parsed" in findings[0].explanation
