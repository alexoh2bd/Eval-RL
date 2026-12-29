"""Deterministic Handbook experiment slots and resumable grade controller.

The module plans local work only. It never starts a sandbox or calls a model.
An initial state hash is bound only after a slot's environment seed has been
materialized, so planned manifests never contain placeholder provenance.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Iterable, Literal

from train.algorithms.rloo import rloo_advantages


VARIANTS = ("base", "scale", "complexity")
FAMILIES = (
    "01-vendors",
    "02-purchasing",
    "04-access",
    "14-conference",
    "17-grants",
    "20-meeting",
)
Stage = Literal["feasibility", "calibration", "training", "evaluation"]


@dataclass(frozen=True)
class Template:
    family: str
    variant: str

    @property
    def template_id(self) -> str:
        return f"{self.family}/{self.variant}"


@dataclass(frozen=True)
class Manifest:
    run_id: str
    seed: int
    templates: tuple[Template, ...]
    schema_version: int = 1


@dataclass(frozen=True)
class Slot:
    slot_id: str
    stage: str
    template_id: str
    family: str
    variant: str
    group_id: str
    attempt: int
    environment_seed: int
    sampling_seed: int
    turn_seed_root: int
    initial_state_hash: str | None
    policy_version: str | None
    verifier_version: str
    batch: int | None = None
    pair_id: str | None = None
    eval_policy_role: str | None = None
    eval_condition: str | None = None

    def turn_seed(self, turn: int) -> int:
        if turn < 0:
            raise ValueError("turn must be non-negative")
        return _seed(self.turn_seed_root, "turn", turn)


@dataclass(frozen=True)
class Grade:
    slot_id: str
    passed: int
    eligible: int
    veto: bool
    verifier_version: str
    initial_state_hash: str
    policy_version: str
    clean_completion: bool | None = None
    formatting_misses: int = 0

    @property
    def reward(self) -> float:
        if self.veto:
            return -1.0
        if self.eligible <= 0:
            raise ValueError("eligible must be positive for a non-veto grade")
        return self.passed / self.eligible


def _seed(seed: int, *parts: object) -> int:
    payload = "\0".join((str(seed), *(str(p) for p in parts))).encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def _identity(*parts: object) -> str:
    payload = "\0".join(str(p) for p in parts).encode()
    return hashlib.sha256(payload).hexdigest()[:24]


def build_manifest(run_id: str, seed: int = 0) -> Manifest:
    """Return the canonical 18-template plan in stable family/variant order."""
    if not run_id:
        raise ValueError("run_id is required")
    return Manifest(run_id, seed, tuple(Template(f, v) for f in FAMILIES for v in VARIANTS))


def schedule(
    manifest: Manifest,
    stage: Stage,
    *,
    batch: int | None = None,
    policy_version: str | None = None,
    base_policy_version: str | None = None,
    final_policy_version: str | None = None,
    verifier_version: str = "",
) -> list[Slot]:
    """Build deterministic slots. Evaluation is 56 matched pairs / 112 attempts."""
    templates = manifest.templates
    if stage == "feasibility":
        templates = tuple(t for t in templates if t.family == "01-vendors")
        attempts, stage_name = 1, "calibration"
    elif stage == "calibration":
        templates = tuple(t for t in templates if t.family == "01-vendors")
        attempts, stage_name = 6, "calibration"
    elif stage == "training":
        if batch not in (0, 1):
            raise ValueError("training batch must be 0 or 1")
        attempts, stage_name = 6, "training"
    elif stage == "evaluation":
        if not base_policy_version or not final_policy_version:
            raise ValueError("evaluation requires base and final policy versions")
        return _evaluation_slots(manifest, base_policy_version, final_policy_version, verifier_version)
    else:
        raise ValueError(f"unknown stage: {stage}")

    slots: list[Slot] = []
    for template in templates:
        group = _identity(manifest.run_id, stage_name, batch, template.template_id)
        group_seed = _seed(manifest.seed, manifest.run_id, stage_name, batch, template.template_id, "shared-environment")
        for attempt in range(attempts):
            slot_seed = _seed(manifest.seed, manifest.run_id, stage_name, batch, template.template_id, attempt)
            sid = _identity(manifest.run_id, stage_name, batch, template.template_id, attempt)
            slots.append(Slot(
                slot_id=sid, stage=stage_name, template_id=template.template_id,
                family=template.family, variant=template.variant, group_id=group,
                attempt=attempt, environment_seed=_seed(group_seed, "environment"),
                sampling_seed=_seed(slot_seed, "sampling"), turn_seed_root=_seed(slot_seed, "turn-root"),
                initial_state_hash=None, policy_version=policy_version,
                verifier_version=verifier_version, batch=batch,
            ))
    return slots


def _evaluation_slots(manifest: Manifest, base: str, final: str, verifier: str) -> list[Slot]:
    # 36 private + 10 transfer + 10 public pairs, matching the plan's split.
    specs: list[tuple[Template, str, int, str | None]] = []
    for template in manifest.templates:
        for replicate in range(2):
            condition = ("control" if replicate == 0 else "intervention") if template.variant == "complexity" else None
            specs.append((template, "private", replicate, condition))
    for replicate in range(5):
        specs.append((Template("transfer-a", "base"), "transfer", replicate, None))
        specs.append((Template("transfer-b", "base"), "transfer", replicate, None))
    for family in ("public-hr", "public-insurance"):
        for replicate in range(5):
            specs.append((Template(family, "base"), "public", replicate, None))
    result = []
    for template, split, replicate, condition in specs:
        # Base/Scale use matching queue seeds. Complexity's control/intervention
        # share a seed by family; the grader records which fact condition ran.
        seed_replicate = 0 if condition == "intervention" else replicate
        pair_id = _identity(manifest.run_id, "evaluation-pair", split, template.template_id, replicate)
        seed_key = (template.family, seed_replicate) if split == "private" else (template.template_id, replicate)
        base_seed = _seed(manifest.seed, manifest.run_id, "evaluation", split, *seed_key)
        for role, policy in (("base", base), ("final", final)):
            sid = _identity(pair_id, role)
            result.append(Slot(
                slot_id=sid, stage="evaluation", template_id=template.template_id,
                family=template.family, variant=template.variant, group_id=pair_id,
                attempt=replicate, environment_seed=_seed(base_seed, "environment"),
                sampling_seed=_seed(base_seed, "sampling"), turn_seed_root=_seed(base_seed, "turn-root"),
                initial_state_hash=None, policy_version=policy, verifier_version=verifier,
                pair_id=pair_id, eval_policy_role=role, eval_condition=condition,
            ))
    return result


def bind_slot(slot: Slot, initial_state_hash: str, policy_version: str | None = None) -> Slot:
    """Attach measured state and policy provenance after creating the seeded queue."""
    if not initial_state_hash:
        raise ValueError("initial_state_hash is required")
    if slot.policy_version and policy_version and slot.policy_version != policy_version:
        raise ValueError("policy version does not match planned slot")
    return replace(slot, initial_state_hash=initial_state_hash,
                   policy_version=policy_version or slot.policy_version)


class Controller:
    """Local durable slot/grade store with strict provenance and resume checks."""

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.slots_dir = self.root / "slots"
        self.grades_dir = self.root / "grades"
        self.slots_dir.mkdir(exist_ok=True)
        self.grades_dir.mkdir(exist_ok=True)

    def save_slot(self, slot: Slot) -> None:
        if not slot.initial_state_hash:
            raise ValueError("slot must be bound to a measured initial state before saving")
        if not slot.policy_version or not slot.verifier_version:
            raise ValueError("slot must be bound to policy and verifier versions before saving")
        path = self.slots_dir / f"{slot.slot_id}.json"
        if path.exists() and Slot(**json.loads(path.read_text())) != slot:
            raise ValueError("persisted slot identity/provenance is immutable")
        self._write(path, asdict(slot))

    def load_slot(self, slot_id: str) -> Slot | None:
        path = self.slots_dir / f"{slot_id}.json"
        if not path.exists():
            return None
        return Slot(**json.loads(path.read_text()))

    def record_grade(self, grade: Grade) -> None:
        slot = self.load_slot(grade.slot_id)
        if slot is None:
            raise ValueError("cannot grade an unsaved slot")
        validate_grade(slot, grade)
        path = self.grades_dir / f"{grade.slot_id}.json"
        if path.exists() and Grade(**json.loads(path.read_text())) != grade:
            raise ValueError("persisted grade is immutable")
        self._write(path, asdict(grade))

    def load_grade(self, slot_id: str) -> Grade | None:
        path = self.grades_dir / f"{slot_id}.json"
        return Grade(**json.loads(path.read_text())) if path.exists() else None

    def missing_slots(self, slots: Iterable[Slot]) -> list[Slot]:
        return [slot for slot in slots if self.load_grade(slot.slot_id) is None]

    @staticmethod
    def _write(path: Path, data: dict) -> None:
        encoded = json.dumps(data, sort_keys=True, indent=2) + "\n"
        fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "w") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


def validate_grade(slot: Slot, grade: Grade) -> None:
    if type(grade.passed) is not int or type(grade.eligible) is not int or type(grade.veto) is not bool:
        raise ValueError("grade passed/eligible/veto fields have invalid types")
    if grade.slot_id != slot.slot_id:
        raise ValueError("grade slot_id mismatch")
    if not slot.initial_state_hash or grade.initial_state_hash != slot.initial_state_hash:
        raise ValueError("grade initial-state hash mismatch or unbound slot")
    if not slot.policy_version or grade.policy_version != slot.policy_version:
        raise ValueError("grade policy version mismatch or unbound slot")
    if not slot.verifier_version or grade.verifier_version != slot.verifier_version:
        raise ValueError("grade verifier version mismatch")
    if grade.passed < 0 or grade.eligible < 0 or grade.passed > grade.eligible:
        raise ValueError("grade counts must satisfy 0 <= passed <= eligible")
    if not grade.veto and grade.eligible == 0:
        raise ValueError("non-veto grade requires eligible checks")
    if grade.formatting_misses < 0:
        raise ValueError("formatting_misses must be non-negative")


def group_advantages(slots: Iterable[Slot], grades: dict[str, Grade]) -> dict[str, float]:
    """RLOO advantages for complete six-peer groups; reject missing/mixed peers."""
    groups: dict[str, list[Slot]] = {}
    for slot in slots:
        groups.setdefault(slot.group_id, []).append(slot)
    out: dict[str, float] = {}
    for group_id, peers in groups.items():
        if len(peers) != 6:
            raise ValueError(f"group {group_id} has {len(peers)} peers; expected six")
        if len({p.slot_id for p in peers}) != 6 or len({p.attempt for p in peers}) != 6:
            raise ValueError(f"group {group_id} has duplicate peers")
        if len({(p.template_id, p.initial_state_hash, p.environment_seed, p.policy_version, p.verifier_version) for p in peers}) != 1:
            raise ValueError(f"group {group_id} has mismatched provenance")
        missing = [p.slot_id for p in peers if p.slot_id not in grades]
        if missing:
            raise ValueError(f"group {group_id} has missing grades: {', '.join(missing)}")
        for peer in peers:
            validate_grade(peer, grades[peer.slot_id])
        if len({grades[p.slot_id].eligible for p in peers if not grades[p.slot_id].veto}) > 1:
            raise ValueError(f"group {group_id} has inconsistent productive totals")
        rewards = {p.slot_id: grades[p.slot_id].reward for p in peers}
        if len(set(rewards.values())) == 1:
            out.update({sid: 0.0 for sid in rewards})
        else:
            out.update(rloo_advantages(rewards))
    return out


def calibration_release_status(
    slots: Iterable[Slot], grades: dict[str, Grade], *, checklist_passed: bool
) -> dict[str, object]:
    """Return a review gate; this function never automatically approves release."""
    groups: dict[str, list[Slot]] = {}
    for slot in slots:
        groups.setdefault(slot.group_id, []).append(slot)
    varied = 0
    rows = [p for peers in groups.values() for p in peers]
    complete = (len(groups) == 3 and len(rows) == 18
                and {p.variant for p in rows} == set(VARIANTS)
                and len({p.policy_version for p in rows}) == 1
                and all(p.stage == "calibration" and p.family == "01-vendors" for p in rows))
    for peers in groups.values():
        if len(peers) != 6 or any(p.slot_id not in grades for p in peers):
            complete = False
            continue
        group_advantages(peers, grades)
        rewards = [grades[p.slot_id].reward for p in peers]
        varied += int(len(set(rewards)) > 1)
    ready = complete and checklist_passed and varied >= 2
    return {
        "status": "ready_for_human_review" if ready else "needs_human_review",
        "automatic_release": False,
        "complete": complete,
        "checklist_passed": checklist_passed,
        "groups_with_reward_variation": varied,
        "variation_threshold": 2,
    }
