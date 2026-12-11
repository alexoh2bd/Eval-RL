"""Vendored from letta-ai/frontiermemory @ 9af28c2f8210779f442aa36a1d73553630441af5 (Apache-2.0, see LICENSE).

Copied instead of depended on because frontier-memory pins harbor==0.24.0 and this repo runs 0.25.
Files: memory.py (src/frontier_memory/memory.py), codex.py (src/frontier_memory/agents/codex.py),
and this __init__ (src/frontier_memory/agents/__init__.py). Only import paths were changed.
"""


from __future__ import annotations

from typing import Any

# Runtime recipes at DreamBench PR #413's e64eaee0 revision.
# Codex: src/dreambench/act.py; Claude Code: src/dreambench/apex_runtime.py.
DEFAULT_CLI_VERSIONS = {"codex": "0.160.1", "claude-code": "2.1.284"}


def memory_metadata(report: dict[str, Any] | None) -> dict[str, Any]:
    """What a trial records about its memory: none, or its digest and files."""
    if report is None:
        return {"frontier_memory": None}
    return {
        "frontier_memory": {
            "sha256": report["memory_sha256"],
            "total_bytes": report["total_bytes"],
            "files": [entry["path"] for entry in report["files"]],
        }
    }
