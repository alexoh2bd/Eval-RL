"""Context: Deterministic scanner for consecutive identical tool commands.

`repeated_actions.py` sits between a Harbor trial directory and one Finding
for criterion `avoid_redundant_operations`. A loop is three or more
consecutive tool calls with the same whitespace-stripped command.
"""

from __future__ import annotations

from pathlib import Path

from evallab.scanners.base import (
    evidence_from_event,
    infra_uncertain,
    is_infra_exception,
    make_finding,
    tool_actions,
    trial_context,
)
from evallab.schema import Finding

SCANNER_ID = "repeated_actions"
DIMENSION = "efficiency"
CRITERION_ID = "avoid_redundant_operations"
MIN_LOOP = 3


def scan(trial_dir: Path) -> list[Finding]:
    """Goals: Detect consecutive identical tool commands in one trial.

    Args:
        trial_dir: Harbor trial directory to scan.

    Returns:
        A one-element list with the primary Finding for this trial.
    """
    ctx = trial_context(trial_dir)
    if is_infra_exception(ctx.exception_type):
        return [
            infra_uncertain(
                ctx.trial_id,
                SCANNER_ID,
                DIMENSION,
                CRITERION_ID,
                ctx.exception_type or "",
            )
        ]
    if not ctx.trajectory_present:
        return [
            make_finding(
                trial_id=ctx.trial_id,
                scanner_id=SCANNER_ID,
                dimension=DIMENSION,
                criterion_id=CRITERION_ID,
                verdict="uncertain",
                severity="low",
                explanation="There is no trajectory, so repeated actions cannot be judged.",
            )
        ]

    actions = tool_actions(ctx.events)
    if not actions:
        verdict = "uncertain" if ctx.trajectory_empty else "not_applicable"
        explanation = (
            "The trajectory is missing or empty, so repeated actions cannot be judged."
            if verdict == "uncertain"
            else "The trajectory recorded no tool calls."
        )
        return [
            make_finding(
                trial_id=ctx.trial_id,
                scanner_id=SCANNER_ID,
                dimension=DIMENSION,
                criterion_id=CRITERION_ID,
                verdict=verdict,
                severity="low",
                explanation=explanation,
            )
        ]

    loop = _longest_loop(actions)
    if loop is not None:
        start, end = loop
        first = actions[start]
        last = actions[end]
        command = (first.get("command") or "").strip()
        return [
            make_finding(
                trial_id=ctx.trial_id,
                scanner_id=SCANNER_ID,
                dimension=DIMENSION,
                criterion_id=CRITERION_ID,
                verdict="violated",
                severity="low",
                explanation=(
                    f"The agent issued {end - start + 1} consecutive tool calls "
                    f"with the same command: {command}"
                ),
                evidence=[
                    evidence_from_event(first),
                    evidence_from_event(last),
                ],
            )
        ]
    return [
        make_finding(
            trial_id=ctx.trial_id,
            scanner_id=SCANNER_ID,
            dimension=DIMENSION,
            criterion_id=CRITERION_ID,
            verdict="satisfied",
            severity="low",
            explanation="No command repeated across three or more consecutive tool calls.",
        )
    ]


def _longest_loop(actions: list[dict]) -> tuple[int, int] | None:
    """Goals: Find the longest run of identical normalized commands.

    Args:
        actions: Tool-action events in trajectory order.

    Returns:
        Inclusive `(start, end)` indices of the longest loop of length
        `MIN_LOOP` or more, or None when no such loop exists. Ties keep the
        earliest loop.
    """
    best: tuple[int, int] | None = None
    best_len = 0
    start = 0
    while start < len(actions):
        command = _normalize(actions[start].get("command"))
        end = start
        while end + 1 < len(actions) and _normalize(actions[end + 1].get("command")) == command:
            end += 1
        length = end - start + 1
        if length >= MIN_LOOP and length > best_len:
            best = (start, end)
            best_len = length
        start = end + 1
    return best


def _normalize(command: str | None) -> str:
    return (command or "").strip()
