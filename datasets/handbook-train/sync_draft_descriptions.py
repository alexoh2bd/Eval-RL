"""Sync criterion descriptions in docs/office-rl-task-drafts.md from judge.toml."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TRAIN = ROOT / "datasets/handbook-train"
DRAFTS = ROOT / "docs/office-rl-task-drafts.md"


def parse_judge(task: str) -> dict[str, str]:
    """Return legacy_id -> description from one judge.toml."""
    text = (TRAIN / task / "tests/judge.toml").read_text()
    out: dict[str, str] = {}
    for block in text.split("[[criterion]]")[1:]:
        legacy = re.search(r'legacy_id = "([^"]+)"', block)
        desc = re.search(r'^description = "(.*)"\s*$', block, re.M)
        if legacy and desc:
            out[legacy.group(1)] = desc.group(1)
    return out


def sync_drafts() -> None:
    """Rewrite artifact predicate column and TOML descriptions in the drafts doc."""
    by_id: dict[str, str] = {}
    for task in ("01-vendors", "04-access", "15-repairs", "18-deposits", "20-meeting"):
        by_id.update(parse_judge(task))

    body = DRAFTS.read_text()
    for legacy_id, desc in by_id.items():
        escaped = re.escape(legacy_id)
        body = re.sub(
            rf"^({escaped} \| [^|]+ \| )(.*)$",
            lambda m, d=desc: f"{m.group(1)}{d}",
            body,
            flags=re.M,
        )
        body = re.sub(
            rf'^(name = "{escaped}"\ndescription = )"[^"]*"',
            lambda m, d=desc: f'{m.group(1)}"{d}"',
            body,
            flags=re.M,
        )
    DRAFTS.write_text(body)


if __name__ == "__main__":
    sync_drafts()
    print(f"updated {DRAFTS.relative_to(ROOT)}")