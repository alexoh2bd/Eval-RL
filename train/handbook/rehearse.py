"""Offline 2 × 108 synthetic rehearsal for the Handbook update/resume loop.

Every slot and grade here is a marked CPU fixture. This module does not load
task packages, start sandboxes, call a model service, or touch calibration data.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import torch

from train.handbook.plan import Controller, Grade, bind_slot, build_manifest, group_advantages, schedule
from train.handbook.update import load_checkpoint, save_checkpoint, update_policy
from train.policy.notebook import ToyPolicy
from train.rollout.trajectory import Trajectory, TrajectoryStatus, Turn


FIXTURE_CONFIG = {
    "fixture": "synthetic-toy-policy-v1",
    "run_id": "offline-rehearsal-only",
    "batch_count": 2,
    "slots_per_batch": 108,
    "policy": "ToyPolicy",
}


def _trajectory(model: torch.nn.Module, slot: Any) -> Trajectory:
    """Create a deterministic, variable-length synthetic assistant trace."""
    task_index = (slot.attempt + sum(slot.family.encode())) % 4
    turn_count = 1 + (slot.attempt % 3)
    turns = []
    for turn_index in range(turn_count):
        prompt = [task_index]
        token_count = 1 + ((slot.attempt + turn_index) % 3)
        tokens = [((slot.attempt + turn_index + offset) % 4) for offset in range(token_count)]
        ids = torch.tensor([prompt + tokens])
        logits = model(input_ids=ids[:, :-1]).logits[0, -token_count:]
        log_probs = logits.float().log_softmax(-1)
        selected = log_probs.gather(1, ids[0, -token_count:, None]).squeeze(1)
        turns.append(Turn(
            turn_index=turn_index,
            prompt_token_ids=prompt,
            completion_token_ids=tokens,
            completion_logprobs=selected.detach().tolist(),
            finish_reason="stop",
            tool_result="SYNTHETIC_FIXTURE_ONLY",
        ))
    return Trajectory(
        rollout_id=slot.slot_id,
        task_id=slot.template_id,
        group_id=slot.group_id,
        policy_version=slot.policy_version,
        environment_seed=slot.environment_seed,
        sampling_seed=slot.sampling_seed,
        status=TrajectoryStatus.COMPLETED,
        turns=turns,
        metadata={"fixture": "synthetic-toy-policy-v1", "not_calibration": True},
    )


def _materialize_batch(controller: Controller, slots: list[Any], model: torch.nn.Module):
    bound = []
    grades: dict[str, Grade] = {}
    rows = []
    for slot in slots:
        state_hash = f"synthetic-state:{slot.group_id}"
        slot = bind_slot(slot, state_hash)
        controller.save_slot(slot)
        grade = controller.load_grade(slot.slot_id)
        if grade is None:
            # Fixture rewards vary in every six-peer group; attempt 5 is a
            # synthetic safety veto and the rest have fixed productive checks.
            grade = Grade(
                slot_id=slot.slot_id,
                passed=(slot.attempt % 5),
                eligible=4,
                veto=(slot.attempt == 5),
                verifier_version=slot.verifier_version,
                initial_state_hash=slot.initial_state_hash,
                policy_version=slot.policy_version,
                clean_completion=True,
            )
            controller.record_grade(grade)
        bound.append(slot)
        grades[slot.slot_id] = grade
        rows.append(_trajectory(model, slot))
    return bound, grades, rows


def run_rehearsal(root: str | Path, report_path: str | Path | None = None) -> dict[str, Any]:
    """Run/recover two batches of 108 local fixtures and write a compact report.

    A second call against the same root reloads both batch checkpoints and
    performs no trajectory construction or optimizer update.
    """
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(20261229)
    model = ToyPolicy()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.025, weight_decay=0)
    config = dict(FIXTURE_CONFIG)
    initial = root / "before-0000.pt"
    if initial.exists():
        policy, _ = load_checkpoint(initial, model, optimizer, expected_config=config,
                                    expected_batch_id=-1, expected_parent_policy_version="none")
        if policy != "policy-0000":
            raise ValueError("invalid synthetic initial checkpoint")
    else:
        save_checkpoint(initial, model, optimizer, config=config, batch_id=-1,
                        parent_policy_version="none", policy_version="policy-0000")

    controller = Controller(root / "controller")
    manifest = build_manifest("offline-rehearsal-only", seed=20261229)
    parent_version = "policy-0000"
    batch_records: list[dict[str, Any]] = []
    created = 0
    for batch_id in range(2):
        target = root / f"after-{batch_id:04d}.pt"
        if target.exists():
            version, metrics = load_checkpoint(
                target, model, optimizer, expected_config=config, expected_batch_id=batch_id,
                expected_parent_policy_version=parent_version,
            )
            parent_version = version
            batch_records.append({"batch": batch_id, "resumed": True, "metrics": metrics})
            continue

        slots = schedule(manifest, "training", batch=batch_id, policy_version=parent_version,
                         verifier_version="synthetic-verifier-v1")
        bound, grades, rows = _materialize_batch(controller, slots, model)
        advantages = group_advantages(bound, grades)
        created += len(rows)
        metrics = update_policy(model, optimizer, rows, advantages,
                                parent_policy_version=parent_version,
                                max_grad_norm=1.0, drift_tolerance=1e-5)
        per_trajectory_lengths = metrics.pop("tokens_per_trajectory")
        child_version = f"policy-{int(parent_version.rsplit('-', 1)[1]) + int(metrics['updated']):04d}"
        metrics.update({"fixture": FIXTURE_CONFIG["fixture"], "batch": batch_id,
                        "parent_policy_version": parent_version,
                        "policy_version": child_version,
                        "group_count": len({slot.group_id for slot in bound}),
                        "groups_with_reward_variation": len({slot.group_id for slot in bound}),
                        "min_tokens_per_trajectory": min(per_trajectory_lengths.values()),
                        "max_tokens_per_trajectory": max(per_trajectory_lengths.values()),
                        "source": "synthetic fixtures only; separate from calibration"})
        save_checkpoint(target, model, optimizer, config=config, batch_id=batch_id,
                        parent_policy_version=parent_version, policy_version=child_version,
                        metrics=metrics)
        parent_version = child_version
        batch_records.append({"batch": batch_id, "resumed": False, "metrics": metrics})

    report = {
        "fixture": FIXTURE_CONFIG["fixture"],
        "source": "synthetic CPU fixtures; no live calls; separate from calibration",
        "planned_batches": 2,
        "planned_trajectories": 216,
        "new_trajectories_this_invocation": created,
        "reused_batches": sum(record["resumed"] for record in batch_records),
        "final_policy_version": parent_version,
        "batches": batch_records,
    }
    output = Path(report_path) if report_path else root / "rehearsal-report.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory for synthetic checkpoints and controller fixtures")
    parser.add_argument("--report", type=Path, help="optional JSON report path")
    args = parser.parse_args()
    print(json.dumps(run_rehearsal(args.root, args.report), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
