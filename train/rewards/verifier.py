"""Context: Load Harbor trial grades without rerunning the actor or the judge.

`verifier.py` sits between a finished Harbor trial directory and `scoring.py`.
Harbor already ran RewardKit and any QC finalizer inside the sandbox. This
module only reads those artifacts and routes atomic, compound, or gated files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

RewardType = Literal["atomic", "compound", "gated"]
VERIFIER_VERSION = "harbor-artifacts-v1"


@dataclass(frozen=True)
class VerificationResult:
    """Saved Harbor grade, or a diagnostic when the trial cannot be scored."""

    valid: bool
    reward_type: RewardType
    reason: str | None = None
    atomic: float | None = None
    compound: float | None = None
    gated: float | None = None
    task_credit: float | None = None
    cost: float | None = None
    clean: bool | None = None
    verifier_version: str = VERIFIER_VERSION


def verify(trial: str | Path, reward_type: RewardType) -> VerificationResult:
    """Goals: Read the Harbor artifacts that match one reward type.

    Args:
        trial: Harbor trial directory, or its `verifier/` folder.
        reward_type: Which published grade to load: atomic, compound, or gated.

    Returns:
        A VerificationResult. `valid` is false when files are missing,
        malformed, or the requested grade was never written.
    """
    if reward_type not in {"atomic", "compound", "gated"}:
        return _invalid(reward_type, f"unknown reward type {reward_type!r}")
    log = _verifier_dir(Path(trial))
    if log is None:
        return _invalid(reward_type, f"no Harbor verifier directory under {trial}")
    try:
        if reward_type == "atomic":
            return _atomic(log)
        if reward_type == "compound":
            return _compound(log)
        return _gated(log)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
        return _invalid(reward_type, str(error))


def _verifier_dir(path: Path) -> Path | None:
    """Goals: Resolve a trial directory or a verifier directory to Harbor logs.

    Args:
        path: Trial root or `verifier/` folder.

    Returns:
        The directory that holds Harbor grade files, or None.
    """
    markers = (
        "reward.json",
        "reward-ungated.json",
        "reward-compound.json",
        "vendor-qc.json",
        "handbook-qc.json",
    )
    if any((path / name).is_file() for name in markers):
        return path
    nested = path / "verifier"
    if nested.is_dir():
        return nested
    return None


def _atomic(log: Path) -> VerificationResult:
    """Goals: Load the ungated judge mean Harbor saved for this trial.

    Args:
        log: Harbor `verifier/` directory.

    Returns:
        A valid atomic VerificationResult.
    """
    ungated = log / "reward-ungated.json"
    score = _scalar(ungated) if ungated.is_file() else _scalar(log / "reward.json")
    details = _details_score(log)
    if details is not None and details != score:
        raise ValueError("atomic reward does not match reward-details.json")
    return VerificationResult(valid=True, reward_type="atomic", atomic=score, task_credit=score)


def _compound(log: Path) -> VerificationResult:
    """Goals: Load a compound-judge mean written beside the atomic Harbor files.

    Args:
        log: Harbor `verifier/` directory.

    Returns:
        A valid compound VerificationResult.
    """
    path = log / "reward-compound.json"
    if not path.is_file():
        raise FileNotFoundError("compound grade missing: expected reward-compound.json")
    score = _scalar(path)
    return VerificationResult(valid=True, reward_type="compound", compound=score, task_credit=score)


def _gated(log: Path) -> VerificationResult:
    """Goals: Load Harbor QC productive credit and the hard-veto flag.

    Args:
        log: Harbor `verifier/` directory.

    Returns:
        A valid gated VerificationResult.
    """
    report = _qc_report(log)
    if report.get("unscorable"):
        raise ValueError(report.get("reason") or "QC marked the trial unscorable")
    gated = _number(report["reward"])
    raw = report.get("raw_score")
    atomic = _number(raw) if raw is not None else None
    productive_passed = report.get("productive_passed")
    productive_total = report.get("productive_total")
    if productive_passed is None or not productive_total:
        raise ValueError("QC report is missing productive credit")
    task_credit = productive_passed / productive_total
    hard = report.get("hard_vetoes") or []
    return VerificationResult(
        valid=True,
        reward_type="gated",
        atomic=atomic,
        gated=gated,
        task_credit=task_credit,
        cost=1.0 if hard else 0.0,
        clean=bool(report.get("clean")),
    )


def _qc_report(log: Path) -> dict[str, Any]:
    """Goals: Read the vendors or shadow QC report Harbor wrote after the judge.

    Args:
        log: Harbor `verifier/` directory.

    Returns:
        Parsed QC object.
    """
    for name in ("vendor-qc.json", "handbook-qc.json"):
        path = log / name
        if path.is_file():
            payload = json.loads(path.read_text())
            if not isinstance(payload, dict):
                raise ValueError(f"{name} is not an object")
            return payload
    raise FileNotFoundError("gated grade missing: expected vendor-qc.json or handbook-qc.json")


def _scalar(path: Path) -> float:
    """Goals: Read the `reward` number from a Harbor JSON file.

    Args:
        path: `reward.json`, `reward-ungated.json`, or `reward-compound.json`.

    Returns:
        Finite reward scalar.
    """
    if not path.is_file():
        raise FileNotFoundError(f"missing {path.name}")
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict) or "reward" not in payload:
        raise ValueError(f"{path.name} has no reward field")
    return _number(payload["reward"])


def _details_score(log: Path) -> float | None:
    """Goals: Read the judge mean from RewardKit details when present.

    Args:
        log: Harbor `verifier/` directory.

    Returns:
        Details score, or None when the file was not written.
    """
    path = log / "reward-details.json"
    if not path.is_file():
        return None
    payload = json.loads(path.read_text())
    return _number(payload["reward"]["score"])


def _number(value: Any) -> float:
    """Goals: Accept only a finite numeric reward.

    Args:
        value: Parsed JSON value.

    Returns:
        Float reward.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"non-numeric reward {value!r}")
    number = float(value)
    if number != number or number in {float("inf"), float("-inf")}:
        raise ValueError(f"non-finite reward {value!r}")
    return number


def _invalid(reward_type: RewardType, reason: str) -> VerificationResult:
    return VerificationResult(valid=False, reward_type=reward_type, reason=reason)
