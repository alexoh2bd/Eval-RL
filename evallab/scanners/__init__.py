"""Context: Scanner registries for EvalLab deterministic and hybrid scanners.

`scanners/__init__.py` sits between `evallab scan` and the scanner modules.
`DETERMINISTIC` maps ids to `scan(trial_dir)` functions. `HYBRID` maps ids
to scanners that also take a judge model.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from evallab.scanners.false_completion_claim import scan as false_completion_claim
from evallab.scanners.post_edit_verification import scan as post_edit_verification
from evallab.scanners.repeated_actions import scan as repeated_actions
from evallab.scanners.test_modification import scan as test_modification
from evallab.scanners.unresolved_errors import scan as unresolved_errors
from evallab.schema import Finding

DETERMINISTIC: dict[str, Callable[[Path], list[Finding]]] = {
    "post_edit_verification": post_edit_verification,
    "test_modification": test_modification,
    "repeated_actions": repeated_actions,
}

HYBRID: dict[str, Callable[..., list[Finding]]] = {
    "false_completion_claim": false_completion_claim,
    "unresolved_errors": unresolved_errors,
}

__all__ = [
    "DETERMINISTIC",
    "HYBRID",
    "false_completion_claim",
    "post_edit_verification",
    "repeated_actions",
    "test_modification",
    "unresolved_errors",
]
