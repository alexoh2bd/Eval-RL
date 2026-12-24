"""Context: Load and validate EvalLab scanner suite YAML.

`suites.py` sits between `configs/suites/*.yaml` and `evallab scan`.
A suite names the scanner ids to run and an optional default judge model.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

from evallab.scanners import DETERMINISTIC, HYBRID


class Suite(BaseModel):
    """Named scanner list loaded from one suite YAML file."""

    name: str
    version: str
    scanners: list[str] = Field(min_length=1)
    model: str | None = None

    @field_validator("version", mode="before")
    @classmethod
    def _version_as_str(cls, value: object) -> str:
        return str(value)


def known_scanner_ids() -> set[str]:
    """Return scanner ids registered in DETERMINISTIC or HYBRID."""
    return set(DETERMINISTIC) | set(HYBRID)


def load_suite(path: Path | str) -> Suite:
    """Goals: Parse a suite YAML file and reject unknown scanner ids.

    Args:
        path: Filesystem path to a suite YAML document.

    Returns:
        Suite with name, version, scanners, and optional model.

    Raises:
        ValueError: When the file is missing required fields or names an
            unknown scanner id.
        FileNotFoundError: When `path` does not exist.
    """
    suite_path = Path(path).expanduser()
    raw = yaml.safe_load(suite_path.read_text())
    if not isinstance(raw, dict):
        raise ValueError(f"suite {suite_path} must be a YAML mapping")
    suite = Suite.model_validate(raw)
    known = known_scanner_ids()
    unknown = [scanner_id for scanner_id in suite.scanners if scanner_id not in known]
    if unknown:
        listed = ", ".join(unknown)
        raise ValueError(f"unknown scanner id(s) in {suite_path}: {listed}")
    return suite


def suite_needs_model(suite: Suite) -> bool:
    """Return True when any suite scanner is registered in HYBRID."""
    return any(scanner_id in HYBRID for scanner_id in suite.scanners)
