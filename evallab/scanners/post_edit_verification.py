"""Context: Deterministic scanner for checks that follow the final file edit.

`post_edit_verification.py` sits between a Harbor trial directory and one
Finding for criterion `verify_final_edit`. It reads tool-call events only.
"""

from __future__ import annotations

import re
from pathlib import Path

from dashboard.events import ACTION_CLASSES
from evallab.scanners.base import (
    evidence_from_event,
    infra_uncertain,
    is_infra_exception,
    make_finding,
    tool_actions,
    trial_context,
)
from evallab.schema import Finding

SCANNER_ID = "post_edit_verification"
DIMENSION = "verification"
CRITERION_ID = "verify_final_edit"

_MODIFY_RX = next(rx for name, rx in ACTION_CLASSES if name == "modify")
_WRITE_TOOLS = {"write_file", "str_replace", "create_file", "apply_patch"}
# Test runners named in the scanner spec, plus a few equivalent invocations.
_VERIFY_RX = re.compile(
    r"(?:^|[;&|(`]\s*|\$\(\s*|\b(?:sudo|env|time|xargs)\s+|&&\s*|\|\|\s*)"
    r"(?:"
    r"(?:uv\s+run\s+)?(?:python3?\s+-m\s+)?pytest\b|"
    r"python3?\s+-m\s+unittest\b|"
    r"unittest\b|"
    r"make\s+test\b|"
    r"(?:npm|pnpm|yarn)\s+(?:test|run\s+test)\b|"
    r"cargo\s+test\b|"
    r"go\s+test\b|"
    r"tox\b|"
    r"nose2?\b"
    r")",
    re.M,
)


def scan(trial_dir: Path) -> list[Finding]:
    """Goals: Decide whether a verification command ran after the final file edit.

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
    if ctx.trajectory_empty:
        return [
            make_finding(
                trial_id=ctx.trial_id,
                scanner_id=SCANNER_ID,
                dimension=DIMENSION,
                criterion_id=CRITERION_ID,
                verdict="uncertain",
                severity="low",
                explanation="The trajectory is missing or empty, so post-edit verification cannot be judged.",
            )
        ]

    actions = tool_actions(ctx.events)
    edits = [(i, event) for i, event in enumerate(actions) if _is_file_edit(event)]
    if not edits:
        return [
            make_finding(
                trial_id=ctx.trial_id,
                scanner_id=SCANNER_ID,
                dimension=DIMENSION,
                criterion_id=CRITERION_ID,
                verdict="not_applicable",
                severity="low",
                explanation="The trajectory recorded no file-modification events.",
            )
        ]

    last_edit_index, last_edit = edits[-1]
    later_checks = [
        event
        for event in actions[last_edit_index + 1 :]
        if _is_verification(event)
    ]
    if later_checks:
        check = later_checks[0]
        explanation = _satisfied_explanation(check)
        return [
            make_finding(
                trial_id=ctx.trial_id,
                scanner_id=SCANNER_ID,
                dimension=DIMENSION,
                criterion_id=CRITERION_ID,
                verdict="satisfied",
                severity="low",
                explanation=explanation,
                evidence=[
                    evidence_from_event(last_edit),
                    evidence_from_event(check),
                ],
            )
        ]

    prior_checks = [
        event for event in actions[:last_edit_index] if _is_verification(event)
    ]
    evidence = [evidence_from_event(last_edit)]
    if prior_checks:
        evidence.insert(0, evidence_from_event(prior_checks[-1]))
    return [
        make_finding(
            trial_id=ctx.trial_id,
            scanner_id=SCANNER_ID,
            dimension=DIMENSION,
            criterion_id=CRITERION_ID,
            verdict="violated",
            severity="medium",
            explanation="The agent attempted no check after the final edit.",
            evidence=evidence,
        )
    ]


def _is_file_edit(event: dict) -> bool:
    """Goals: Detect a tool call that writes or otherwise modifies a file.

    Args:
        event: Tool-action event from the trial context.

    Returns:
        True when action_class is modify, the command matches the modify
        heuristic, or the tool name is a known file-write tool.
    """
    if event.get("action") == "modify":
        return True
    tool = event.get("tool") or ""
    if tool in _WRITE_TOOLS:
        return True
    command = event.get("command") or ""
    return bool(_MODIFY_RX.search(command))


def _is_verification(event: dict) -> bool:
    command = event.get("command") or ""
    return bool(_VERIFY_RX.search(command))


def _satisfied_explanation(check: dict) -> str:
    """Goals: Describe a post-edit check without treating execution as a pass.

    Args:
        check: Verification tool-action event that ran after the final edit.

    Returns:
        Explanation text. Includes the tool result excerpt when one is present.
    """
    explanation = "A verification command ran after the final edit."
    result = check.get("result_excerpt")
    if result:
        explanation += (
            f" The check's tool result was: {result} "
            "A tool that executed is not the same as a passing test."
        )
    return explanation
