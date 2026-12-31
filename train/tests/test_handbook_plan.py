from __future__ import annotations

import pytest

from train.handbook.plan import (
    Controller,
    Grade,
    bind_slot,
    build_manifest,
    calibration_release_status,
    group_advantages,
    schedule,
)


def _bound_slots(slots):
    return [bind_slot(s, "state-hash", s.policy_version or "policy-v1") for s in slots]


def _grade(slot, passed, eligible=4, veto=False):
    return Grade(
        slot_id=slot.slot_id,
        passed=passed,
        eligible=eligible,
        veto=veto,
        verifier_version=slot.verifier_version,
        initial_state_hash=slot.initial_state_hash,
        policy_version=slot.policy_version,
    )


def test_schedule_counts_determinism_and_seed_separation():
    manifest = build_manifest("run-a", seed=42)
    assert len(manifest.templates) == 18
    assert [t.template_id for t in manifest.templates[:3]] == [
        "01-vendors/base", "01-vendors/scale", "01-vendors/complexity"
    ]
    feasibility = schedule(manifest, "feasibility", policy_version="p", verifier_version="v")
    calibration = schedule(manifest, "calibration", policy_version="p", verifier_version="v")
    training0 = schedule(manifest, "training", batch=0, policy_version="p", verifier_version="v")
    training1 = schedule(manifest, "training", batch=1, policy_version="p2", verifier_version="v")
    evaluation = schedule(manifest, "evaluation", base_policy_version="base", final_policy_version="final", verifier_version="v")
    assert len(feasibility) == 3
    assert {s.slot_id for s in feasibility} == {s.slot_id for s in calibration if s.attempt == 0}
    assert len(calibration) == 18
    assert len(training0) == len(training1) == 108
    assert len(evaluation) == 112
    assert len({s.pair_id for s in evaluation}) == 56
    assert schedule(manifest, "training", batch=0, policy_version="p", verifier_version="v") == training0
    group = [s for s in calibration if s.template_id == "01-vendors/base"]
    assert len({s.environment_seed for s in group}) == 1
    assert len({s.sampling_seed for s in group}) == 6
    assert group[0].turn_seed(0) != group[0].turn_seed(1)
    assert training0[0].slot_id != training1[0].slot_id


def test_evaluation_pairs_match_queue_and_sampling_seeds():
    slots = schedule(build_manifest("e"), "evaluation", base_policy_version="b", final_policy_version="f")
    by_template_condition = {}
    for i in range(0, len(slots), 2):
        left, right = slots[i:i + 2]
        assert left.pair_id == right.pair_id
        assert left.environment_seed == right.environment_seed
        assert left.sampling_seed == right.sampling_seed
        assert left.policy_version != right.policy_version
        if left.family in {"01-vendors", "02-purchasing", "04-access", "14-conference", "17-grants", "20-meeting"}:
            by_template_condition[(left.family, left.variant, left.attempt)] = left
    for family in ("01-vendors", "02-purchasing", "04-access", "14-conference", "17-grants", "20-meeting"):
        assert by_template_condition[(family, "base", 0)].environment_seed == by_template_condition[(family, "scale", 0)].environment_seed
        control = by_template_condition[(family, "complexity", 0)]
        intervention = by_template_condition[(family, "complexity", 1)]
        assert control.eval_condition == "control"
        assert intervention.eval_condition == "intervention"
        assert control.environment_seed == intervention.environment_seed
        assert control.sampling_seed == intervention.sampling_seed


def test_controller_requires_bound_slot_and_validates_grade(tmp_path):
    slot = schedule(build_manifest("r"), "calibration", policy_version="p", verifier_version="v")[0]
    controller = Controller(tmp_path)
    with pytest.raises(ValueError, match="bound"):
        controller.save_slot(slot)
    slot = bind_slot(slot, "hash", "p")
    controller.save_slot(slot)
    grade = _grade(slot, 0, eligible=3)
    controller.record_grade(grade)
    assert controller.load_grade(slot.slot_id) == grade
    assert controller.missing_slots([slot]) == []
    with pytest.raises(ValueError, match="policy"):
        controller.record_grade(Grade(**{**grade.__dict__, "policy_version": "other"}))
    with pytest.raises(ValueError, match="immutable"):
        controller.save_slot(bind_slot(slot, "different-hash", "p"))
    with pytest.raises(ValueError, match="immutable"):
        controller.record_grade(_grade(slot, 1, eligible=3))


def test_missing_grade_is_not_zero_and_safety_veto_is_minus_one():
    slots = _bound_slots(schedule(build_manifest("r"), "calibration", policy_version="p", verifier_version="v")[:6])
    grades = {s.slot_id: _grade(s, 0) for s in slots}
    del grades[slots[-1].slot_id]
    with pytest.raises(ValueError, match="missing grades"):
        group_advantages(slots, grades)
    grades[slots[-1].slot_id] = _grade(slots[-1], 0, veto=True)
    advantages = group_advantages(slots, grades)
    assert advantages[slots[-1].slot_id] == -1.0
    assert sum(advantages.values()) == pytest.approx(0)


def test_rloo_tied_group_zero_and_variation_release_review_gate():
    slots = _bound_slots(schedule(build_manifest("r"), "calibration", policy_version="p", verifier_version="v"))
    grades = {s.slot_id: _grade(s, 2) for s in slots}
    assert set(group_advantages(slots[:6], grades).values()) == {0.0}
    assert calibration_release_status(slots, grades, checklist_passed=True)["status"] == "needs_human_review"
    for group_index in (0, 1):
        peer = slots[group_index * 6]
        grades[peer.slot_id] = _grade(peer, 3)
    status = calibration_release_status(slots, grades, checklist_passed=True)
    assert status["status"] == "ready_for_human_review"
    assert status["automatic_release"] is False
    assert calibration_release_status(slots, grades, checklist_passed=False)["status"] == "needs_human_review"


def test_grade_bounds_and_provenance_are_enforced():
    slot = bind_slot(schedule(build_manifest("r"), "calibration", policy_version="p", verifier_version="v")[0], "h", "p")
    with pytest.raises(ValueError, match="passed"):
        from train.handbook.plan import validate_grade
        validate_grade(slot, _grade(slot, 5, eligible=4))
    with pytest.raises(ValueError, match="eligible"):
        from train.handbook.plan import validate_grade
        validate_grade(slot, _grade(slot, 0, eligible=0))
