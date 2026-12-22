"""Context: Shared trial loading and Finding helpers for deterministic scanners.

`base.py` sits between Harbor trial dirs (`result.json`, `agent/trajectory.json`)
and the scanner modules. Event parsing reuses `dashboard.events.load_events`.
Tool call ids are attached here because `load_events` omits them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dashboard.checks import INFRA_EXCEPTIONS
from dashboard.events import load_events
from evallab.schema import Evidence, Finding

SCANNER_VERSION = "1.0.0"
TRAJECTORY_REL = Path("agent") / "trajectory.json"
EXCERPT_CHARS = 400


@dataclass
class TrialContext:
    """Loaded Harbor trial fields that every deterministic scanner needs."""

    trial_dir: Path
    trial_id: str
    exception_type: str | None
    reward: float | None
    events: list[dict[str, Any]]
    trajectory_present: bool
    trajectory_empty: bool


def trial_context(trial_dir: Path) -> TrialContext:
    """Goals: Load events and Harbor result fields for one trial directory.

    Args:
        trial_dir: Harbor trial directory with `result.json` and optional
            `agent/trajectory.json`.

    Returns:
        TrialContext with trial_id, exception_type, reward, events that include
        `tool_call_id` when the trajectory recorded one, and trajectory flags.
    """
    trial_dir = Path(trial_dir)
    result = _read_json(trial_dir / "result.json")
    trial_id = str(result.get("trial_name") or trial_dir.name)
    exception = (result.get("exception_info") or {}).get("exception_type")
    rewards = ((result.get("verifier_result") or {}).get("rewards") or {})
    reward = rewards.get("reward")
    if reward is None and len(rewards) == 1:
        reward = next(iter(rewards.values()))
    traj_path = trial_dir / TRAJECTORY_REL
    trajectory_present = traj_path.is_file()
    events = events_with_tool_call_ids(trial_dir) if trajectory_present else []
    trajectory_empty = (not trajectory_present) or (not events)
    return TrialContext(
        trial_dir=trial_dir,
        trial_id=trial_id,
        exception_type=exception,
        reward=reward,
        events=events,
        trajectory_present=trajectory_present,
        trajectory_empty=trajectory_empty,
    )


def events_with_tool_call_ids(trial_dir: Path) -> list[dict[str, Any]]:
    """Goals: Return load_events output with tool_call_id copied from the trajectory.

    Args:
        trial_dir: Harbor trial directory whose `agent/trajectory.json` is read.

    Returns:
        Event dicts in trajectory order. Tool-action events gain `tool_call_id`
        when the matching ATIF tool call recorded one. Empty when the trajectory
        is missing or unreadable.
    """
    events = load_events(trial_dir)
    traj = _read_json(Path(trial_dir) / TRAJECTORY_REL)
    ids_by_step: dict[Any, list[str | None]] = {}
    for step in traj.get("steps") or []:
        sid = step.get("step_id")
        calls = step.get("tool_calls") or []
        ids_by_step[sid] = [tc.get("tool_call_id") for tc in calls]
    counters: dict[Any, int] = {}
    attached: list[dict[str, Any]] = []
    for event in events:
        row = dict(event)
        if row.get("event_type") == "tool_action":
            sid = row.get("step")
            index = counters.get(sid, 0)
            counters[sid] = index + 1
            call_ids = ids_by_step.get(sid) or []
            if index < len(call_ids) and call_ids[index]:
                row["tool_call_id"] = call_ids[index]
        attached.append(row)
    return attached


def infra_uncertain(
    trial_id: str,
    scanner_id: str,
    dimension: str,
    criterion_id: str,
    exception_type: str,
) -> Finding:
    """Goals: Build an uncertain Finding when an infrastructure exception blocks a verdict.

    Args:
        trial_id: Harbor trial name.
        scanner_id: Scanner that could not reach a reliable verdict.
        dimension: Criterion dimension from the architecture rubric.
        criterion_id: Atomic criterion this scanner evaluates.
        exception_type: Harbor exception_type that is in INFRA_EXCEPTIONS.

    Returns:
        Finding with verdict `uncertain`, method `deterministic`, and an
        explanation that the infrastructure exception prevented a reliable verdict.
    """
    return Finding(
        trial_id=trial_id,
        scanner_id=scanner_id,
        scanner_version=SCANNER_VERSION,
        dimension=dimension,
        criterion_id=criterion_id,
        verdict="uncertain",
        severity="low",
        method="deterministic",
        explanation=(
            f"An infrastructure exception ({exception_type}) prevented a reliable verdict."
        ),
        evidence=[],
    )


def is_infra_exception(exception_type: str | None) -> bool:
    return bool(exception_type) and exception_type in INFRA_EXCEPTIONS


def tool_actions(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [event for event in events if event.get("event_type") == "tool_action"]


def evidence_from_event(
    event: dict[str, Any],
    excerpt: str | None = None,
) -> Evidence:
    """Goals: Point a Finding at one trajectory event.

    Args:
        event: Event dict from `events_with_tool_call_ids`.
        excerpt: Optional excerpt override. Defaults to the event command or text.

    Returns:
        Evidence with string `step_id` and `tool_call_id` when the event has one.
    """
    step = event.get("step")
    text = excerpt if excerpt is not None else (event.get("command") or event.get("text"))
    return Evidence(
        step_id=None if step is None else str(step),
        tool_call_id=event.get("tool_call_id"),
        excerpt=truncate_excerpt(text),
    )


def truncate_excerpt(text: str | None, limit: int = EXCERPT_CHARS) -> str | None:
    if text is None:
        return None
    if len(text) <= limit:
        return text
    return text[:limit] + f" [truncated {len(text) - limit} chars]"


def make_finding(
    *,
    trial_id: str,
    scanner_id: str,
    dimension: str,
    criterion_id: str,
    verdict: str,
    severity: str,
    explanation: str,
    evidence: list[Evidence] | None = None,
) -> Finding:
    """Goals: Construct a deterministic Finding with the shared scanner version.

    Args:
        trial_id: Harbor trial name.
        scanner_id: Scanner identifier.
        dimension: Rubric dimension.
        criterion_id: Atomic criterion identifier.
        verdict: One of satisfied, violated, uncertain, not_applicable.
        severity: Finding severity.
        explanation: Human-readable reason for the verdict.
        evidence: Supporting trajectory pointers.

    Returns:
        Finding with method `deterministic` and `SCANNER_VERSION`.
    """
    return Finding(
        trial_id=trial_id,
        scanner_id=scanner_id,
        scanner_version=SCANNER_VERSION,
        dimension=dimension,
        criterion_id=criterion_id,
        verdict=verdict,  # type: ignore[arg-type]
        severity=severity,  # type: ignore[arg-type]
        method="deterministic",
        explanation=explanation,
        evidence=evidence or [],
    )


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}
