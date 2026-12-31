"""Context: Pydantic models for scanner findings and trial manifests.

`schema.py` sits between Harbor `result.json` / ATIF trajectories and later
scanner, review, and report waves. Finding and Evidence match architecture
section 5. TrialManifest is the reduced section 7 record used at import.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    """Pointer from a finding to a trajectory step, tool call, or artifact."""

    step_id: str | None = None
    tool_call_id: str | None = None
    artifact_uri: str | None = None
    excerpt: str | None = None


class Finding(BaseModel):
    """Scanner verdict for one criterion on one trial, with supporting evidence."""

    trial_id: str
    scanner_id: str
    scanner_version: str
    dimension: str
    criterion_id: str
    verdict: Literal["satisfied", "violated", "uncertain", "not_applicable"]
    severity: Literal["low", "medium", "high", "critical"]
    method: Literal["deterministic", "llm", "hybrid", "human"]
    explanation: str
    evidence: list[Evidence] = Field(default_factory=list)


class ManifestVersions(BaseModel):
    """Task, verifier, rubric, and harness versions when Harbor recorded them."""

    task: str | None = None
    verifier: str | None = None
    rubric: str | None = None
    harness: str | None = None


class ManifestExecution(BaseModel):
    """Execution status and URIs needed to reopen the trajectory and artifacts."""

    status: str | None = None
    trajectory_uri: str | None = None
    artifact_manifest_uri: str | None = None


class ManifestVerifier(BaseModel):
    """Original Harbor verifier outcome, kept separate from later assessments."""

    status: str | None = None
    reward_valid: bool | None = None
    rewards: dict[str, Any] = Field(default_factory=dict)


class TrialManifest(BaseModel):
    """Reduced evaluation manifest linking one Harbor trial to its reward."""

    trial_id: str
    run_id: str | None = None
    task_id: str
    attempt: int | None = None
    versions: ManifestVersions = Field(default_factory=ManifestVersions)
    execution: ManifestExecution = Field(default_factory=ManifestExecution)
    verifier: ManifestVerifier = Field(default_factory=ManifestVerifier)
