"""Durable Vendors calibration. A missing grade never triggers resampling."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from time import monotonic

from train.handbook.plan import Controller, Grade, bind_slot, build_manifest, schedule, validate_grade
from train.handbook.runtime import daytona_trial, rollout, state_hash
from train.handbook.vendors import build_vendor_task, grade_vendor_task
from train.rollout.trajectory import Trajectory

REVISION = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"


def freeze(path, value):
    if path.exists():
        if json.loads(path.read_text()) != json.loads(json.dumps(value)):
            raise ValueError(f"Different experiment at {path}. Use a new run directory.")
    else:
        Controller._write(path, value)


def prepare(run, config, policy, verifier):
    run.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest(config.experiment.name, config.experiment.seed)
    root = Path(__file__).parent
    files = sorted(root.glob("*.py")) + [root / "environment/Dockerfile", root.parent / "policy/notebook.py"]
    settings = {"config": config.model_dump(mode="json"), "revision": REVISION,
                "policy": policy, "verifier": verifier, "manifest": asdict(manifest),
                "source": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    freeze(run / "manifest.json", settings)
    planned = schedule(manifest, "calibration", policy_version=policy, verifier_version=verifier)
    store = Controller(run)
    slots = []
    for slot in planned:
        task = run / "tasks" / slot.group_id
        if slot.attempt == 0:
            if not task.exists():
                task.parent.mkdir(parents=True, exist_ok=True)
                staging = task.with_suffix(".preparing")
                build_vendor_task(staging, slot.variant, slot.environment_seed)
                staging.rename(task)
            report = grade_vendor_task(task, task / "actor/initial_workspace", task / "private/initial_services")
            if ((slot.variant in {"base", "scale"} and report["passed"])
                    or report["veto"] or report["verifier_version"] != verifier):
                raise ValueError("Untouched queue or verifier version failed preflight")
        bound = bind_slot(slot, state_hash(task))
        store.save_slot(bound)
        slots.append(bound)
    return slots


async def attempt(run, slot, config, sample, *, trial=daytona_trial):
    store = Controller(run)
    task = run / "tasks" / slot.group_id
    if store.load_slot(slot.slot_id) != slot or state_hash(task) != slot.initial_state_hash:
        raise ValueError("Slot provenance mismatch")
    folder = run / "attempts" / slot.slot_id
    target = folder / "trajectory.json"
    output = folder / "final"
    if not target.exists():
        if store.load_grade(slot.slot_id) or folder.exists():
            raise RuntimeError(f"Interrupted trial at {folder}. Inspect before retrying.")
        folder.mkdir(parents=True)
        started = monotonic()
        async with trial(task, output) as act:
            row = await rollout(slot, task, act, sample, max_turns=config.rollout.max_turns,
                                context_limit=config.model.max_context_length)
            Controller._write(folder / "sampled.json", row.model_dump(mode="json"))
        row.metadata["sandbox_seconds"] = monotonic() - started
        Controller._write(target, row.model_dump(mode="json"))
    row = Trajectory.model_validate_json(target.read_text())
    if (row.rollout_id, row.group_id, row.task_id, row.policy_version, row.environment_seed,
        row.sampling_seed, row.metadata["initial_state_hash"], row.metadata["verifier_version"]) != (
        slot.slot_id, slot.group_id, slot.template_id, slot.policy_version, slot.environment_seed,
        slot.sampling_seed, slot.initial_state_hash, slot.verifier_version
    ):
        raise ValueError("Saved trajectory does not match the bound slot")
    # Regrading uses the exact saved effects, even after an interrupted verifier.
    report = grade_vendor_task(task, output / "workspace", output / "services")
    grade = Grade(slot.slot_id, report["passed"], report["eligible"], report["veto"],
                  report["verifier_version"], slot.initial_state_hash, slot.policy_version,
                  report["clean_completion"], len(report["formatting_misses"]))
    validate_grade(slot, grade)
    freeze(folder / "verifier.json", report)
    freeze(folder / "reward.json", {"reward": grade.reward})
    store.record_grade(grade)
    row.reward = grade.reward
    row.reward_components = {key: float(report[key]) for key in ("passed", "eligible", "veto")}
    Controller._write(target, row.model_dump(mode="json"))
    return row
