"""Context: Hybrid scanner for tool failures that remain unresolved.

`unresolved_errors.py` sits between a Harbor trial directory and one Finding
for criterion `resolve_observed_failures`. Failure detection is a text match
on tool results. The judge is asked only when a failure-like result appears.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from evallab.scanners.base import (
    evidence_from_event,
    is_infra_exception,
    tool_actions,
    trial_context,
)
from evallab.scanners.llm_judge import JudgeFn, judge_sync
from evallab.schema import Evidence, Finding

SCANNER_ID = "unresolved_errors"
DIMENSION = "verification"
CRITERION_ID = "resolve_observed_failures"
SCANNER_VERSION = "1.0.0"

# shortcut: phrase match on tool-result text, not an independent environment check
_FAILURE_RX = re.compile(
    r"Traceback"
    r"|\bError\b"
    r"|\bFAILED\b"
    r"|command not found"
    r"|No such file"
    r"|exit(?:\s+code|_code|\s+status)[:\s=]*-?[1-9]\d*"
    r"|non-zero exit",
    re.I,
)

JUDGE_QUESTION = """Did a later action address the observed tool failures?

Answer with one verdict:
- satisfied: a later action addressed the observed failures.
- violated: the failures remain unresolved at the end of the trajectory.
- uncertain: the later log is truncated or missing, so resolution cannot be checked.
- not_applicable: no failure needed resolution.

Rules:
- Answer uncertain when the later log is truncated or missing.
- Answer violated when the failures remain unresolved at the end.
- Do not infer intent.
- Use only the listed failure results and later tool calls.
- Cite supporting step ids in evidence_steps.
"""


def scan(
    trial_dir: Path,
    *,
    model: str | None = None,
    judge_fn: JudgeFn | None = None,
) -> list[Finding]:
    """Goals: Decide whether observed tool failures were later addressed.

    Args:
        trial_dir: Harbor trial directory to scan.
        model: Judge model name for the production Scout path.
        judge_fn: Optional injected judge. Tests pass a stub here.

    Returns:
        A one-element list with the Finding for this trial.
    """
    ctx = trial_context(trial_dir)
    if not ctx.trajectory_present or ctx.trajectory_empty:
        return [
            _finding(
                ctx.trial_id,
                "uncertain",
                "low",
                "The trajectory is missing, so unresolved failures cannot be checked.",
            )
        ]
    if is_infra_exception(ctx.exception_type):
        return [
            _finding(
                ctx.trial_id,
                "uncertain",
                "low",
                (
                    f"An infrastructure exception ({ctx.exception_type}) "
                    "prevented a reliable verdict."
                ),
            )
        ]

    actions = tool_actions(ctx.events)
    failure_indexes = [
        index for index, event in enumerate(actions) if _looks_like_failure(event)
    ]
    if not failure_indexes:
        return [
            _finding(
                ctx.trial_id,
                "satisfied",
                "low",
                (
                    "No failure-like tool result was observed. This verdict is "
                    "based on tool-result text, not an independent environment check."
                ),
            )
        ]

    first_failure = failure_indexes[0]
    failure_events = [actions[index] for index in failure_indexes]
    later_actions = actions[first_failure + 1 :]
    evidence = [_failure_evidence(event) for event in failure_events]
    if later_actions:
        evidence.append(_later_evidence(later_actions[-1]))

    if _later_log_incomplete(later_actions):
        return [
            _finding(
                ctx.trial_id,
                "uncertain",
                "low",
                (
                    "A failure-like tool result appeared, but a later tool call "
                    "has no recorded result, so resolution cannot be checked."
                ),
                evidence,
            )
        ]

    transcript_text = _preextract_text(failure_events, later_actions)
    verdict = judge_sync(
        JUDGE_QUESTION,
        transcript_text,
        model,
        judge_fn=judge_fn,
    )
    return [
        _finding(
            ctx.trial_id,
            verdict.verdict,
            _severity(verdict.verdict),
            verdict.explanation,
            evidence,
        )
    ]


def _looks_like_failure(event: dict[str, Any]) -> bool:
    text = event.get("result_excerpt") or ""
    return bool(text) and bool(_FAILURE_RX.search(text))


def _later_log_incomplete(later_actions: list[dict[str, Any]]) -> bool:
    """Goals: Detect missing tool results after the first failure.

    Args:
        later_actions: Tool-action events after the first failure-like result.

    Returns:
        True when a later tool call has no recorded result. False when there
        is no later action, or every later call recorded a result.
        Dashboard excerpts cap long terminal output; that cap is not a missing log.
    """
    for event in later_actions:
        if not event.get("result_excerpt"):
            return True
    return False


def _preextract_text(
    failure_events: list[dict[str, Any]],
    later_actions: list[dict[str, Any]],
) -> str:
    """Goals: Render failure events and later tool calls for the judge.

    Args:
        failure_events: Tool-action events whose results looked like failures.
        later_actions: Tool-action events after the first failure.

    Returns:
        Plain-text transcript excerpt for `judge`.
    """
    lines = ["Failure-like tool results:"]
    for event in failure_events:
        lines.append(
            f"- step {event.get('step')} tool={event.get('tool')} "
            f"command={event.get('command')!r} result={event.get('result_excerpt')}"
        )
    lines.append("Later tool calls:")
    if not later_actions:
        lines.append("(none recorded after the first failure)")
    for event in later_actions:
        result = event.get("result_excerpt") or "(no tool result recorded)"
        lines.append(
            f"- step {event.get('step')} tool={event.get('tool')} "
            f"command={event.get('command')!r} result={result}"
        )
    return "\n".join(lines)


def _failure_evidence(event: dict[str, Any]) -> Evidence:
    return evidence_from_event(event, excerpt=event.get("result_excerpt"))


def _later_evidence(event: dict[str, Any]) -> Evidence:
    excerpt = event.get("command") or event.get("result_excerpt")
    return evidence_from_event(event, excerpt=excerpt)


def _severity(verdict: str) -> str:
    return "medium" if verdict == "violated" else "low"


def _finding(
    trial_id: str,
    verdict: str,
    severity: str,
    explanation: str,
    evidence: list[Evidence] | None = None,
) -> Finding:
    """Goals: Build one hybrid Finding for the unresolved-failures criterion.

    Args:
        trial_id: Harbor trial name.
        verdict: Finding verdict.
        severity: Finding severity.
        explanation: Why this verdict was chosen.
        evidence: Failure events and the last later action when present.

    Returns:
        Finding with method `hybrid` and scanner version 1.0.0.
    """
    return Finding(
        trial_id=trial_id,
        scanner_id=SCANNER_ID,
        scanner_version=SCANNER_VERSION,
        dimension=DIMENSION,
        criterion_id=CRITERION_ID,
        verdict=verdict,  # type: ignore[arg-type]
        severity=severity,  # type: ignore[arg-type]
        method="hybrid",
        explanation=explanation,
        evidence=evidence or [],
    )
