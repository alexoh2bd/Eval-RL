"""CPU contracts for variable-length Handbook replay and resume."""

import pytest

torch = pytest.importorskip("torch")

from train.handbook.update import load_checkpoint, save_checkpoint, update_policy
from train.handbook.rehearse import run_rehearsal
from train.policy.notebook import ToyPolicy
from train.rollout.trajectory import Trajectory, TrajectoryStatus, Turn


def _turn(model, index, prompt, tokens):
    ids = torch.tensor([prompt + tokens])
    logits = model(input_ids=ids[:, :-1]).logits[0, -len(tokens):]
    logp = logits.float().log_softmax(-1).gather(1, ids[0, -len(tokens):, None]).squeeze(1)
    return Turn(turn_index=index, prompt_token_ids=prompt, completion_token_ids=tokens,
                completion_logprobs=logp.detach().tolist(), finish_reason="stop")


def _trajectory(model, rid, turns, *, version="policy-0000"):
    return Trajectory(rollout_id=rid, task_id="task", group_id="group", policy_version=version,
                      environment_seed=7, sampling_seed=len(rid), status=TrajectoryStatus.COMPLETED,
                      turns=[_turn(model, i, [i], tokens) for i, tokens in enumerate(turns)])


def _snapshot(model):
    return {name: value.detach().clone() for name, value in model.named_parameters()}


def test_variable_turn_replay_dry_feasibility_then_one_step_changes_adapter():
    torch.manual_seed(3)
    model = ToyPolicy()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.05, weight_decay=0)
    rows = [_trajectory(model, "short", [[1]]), _trajectory(model, "long", [[2, 3], [0, 1, 2]])]
    before = _snapshot(model)

    feasible = update_policy(model, optimizer, rows, {"short": 1.0, "long": -1.0},
                             parent_policy_version="policy-0000", dry_run=True)
    assert feasible["updated"] is False
    assert feasible["trajectory_count"] == 2
    assert feasible["turn_count"] == 3
    assert feasible["assistant_token_count"] == 6
    assert feasible["tokens_per_trajectory"] == {"short": 1, "long": 5}
    assert feasible["max_turn_tokens"] == 3
    assert feasible["max_turn_context_tokens"] == 4
    assert all(torch.equal(before[name], value) for name, value in model.named_parameters())

    changed = update_policy(model, optimizer, rows, {"short": 1.0, "long": -1.0},
                            parent_policy_version="policy-0000")
    assert changed["updated"] is True
    assert changed["grad_norm"] > 0
    assert changed["max_logp_error"] == pytest.approx(0, abs=1e-7)
    assert any(not torch.equal(before[name], value) for name, value in model.named_parameters())


def test_replay_rejects_policy_drift_and_parent_version_mismatch_without_step():
    model = ToyPolicy()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1)
    row = _trajectory(model, "r1", [[1]])
    with torch.no_grad():
        model.table.weight[0, 1] += 0.2
    before = _snapshot(model)
    with pytest.raises(RuntimeError, match="replay mismatch"):
        update_policy(model, optimizer, [row], {"r1": 1.0},
                      parent_policy_version="policy-0000", drift_tolerance=1e-4)
    assert all(torch.equal(before[name], value) for name, value in model.named_parameters())
    with pytest.raises(ValueError, match="sampled by"):
        update_policy(model, optimizer, [row], {"r1": 1.0}, parent_policy_version="policy-0001")


def test_nonfinite_advantage_is_rejected_before_backward():
    model = ToyPolicy()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1)
    row = _trajectory(model, "r1", [[1]])
    with pytest.raises(ValueError, match="nonfinite advantage"):
        update_policy(model, optimizer, [row], {"r1": float("inf")},
                      parent_policy_version="policy-0000")
    assert all(parameter.grad is None for parameter in model.parameters())


def test_nonfinite_accumulated_gradient_is_rejected():
    class ScalarLogits(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.scale = torch.nn.Parameter(torch.tensor(0.0))

        def forward(self, input_ids, **kwargs):
            logits = torch.stack((self.scale, self.scale * 0, self.scale * 0, self.scale * 0))
            return type("Output", (), {"logits": logits.view(1, 1, 4).expand(1, input_ids.shape[1], 4)})()

    model = ScalarLogits()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.01)
    turn = Turn(turn_index=0, prompt_token_ids=[0], completion_token_ids=[1, 1],
                completion_logprobs=[-1.38629436, -1.38629436], finish_reason="stop")
    row = Trajectory(rollout_id="large", task_id="task", group_id="group",
                     policy_version="policy-0000", environment_seed=1, sampling_seed=1,
                     status=TrajectoryStatus.COMPLETED, turns=[turn])
    with pytest.raises(RuntimeError, match="nonfinite gradient"):
        update_policy(model, optimizer, [row], {"large": 3.3e38},
                      parent_policy_version="policy-0000")
    assert model.scale.grad is None


def test_checkpoint_restores_adapter_optimizer_rng_and_checks_lineage(tmp_path):
    torch.manual_seed(17)
    config = {"name": "tiny", "context": 20}
    model = ToyPolicy()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.02)
    row = _trajectory(model, "r1", [[1]])
    update_policy(model, optimizer, [row], {"r1": 1.0}, parent_policy_version="policy-0000")
    expected_weights = _snapshot(model)
    expected_optimizer = optimizer.state_dict()
    expected_rng = torch.get_rng_state().clone()
    expected_random = torch.rand(1)
    torch.set_rng_state(expected_rng)
    target = tmp_path / "after-0000.pt"
    save_checkpoint(target, model, optimizer, config=config, batch_id=0,
                    parent_policy_version="policy-0000", policy_version="policy-0001",
                    metrics={"updated": True})

    with torch.no_grad():
        for parameter in model.parameters():
            parameter.add_(4)
    torch.rand(10)
    restored_version, metrics = load_checkpoint(target, model, optimizer, expected_config=config,
                                                expected_batch_id=0,
                                                expected_parent_policy_version="policy-0000")
    assert restored_version == "policy-0001"
    assert metrics == {"updated": True}
    assert all(torch.equal(expected_weights[name], value) for name, value in model.named_parameters())
    assert torch.equal(torch.rand(1), expected_random)
    assert optimizer.state_dict()["state"].keys() == expected_optimizer["state"].keys()
    with pytest.raises(ValueError, match="does not match"):
        load_checkpoint(target, model, optimizer, expected_config={"name": "changed"},
                        expected_batch_id=0, expected_parent_policy_version="policy-0000")
    with pytest.raises(ValueError, match="does not match"):
        load_checkpoint(target, model, optimizer, expected_config=config,
                        expected_batch_id=1, expected_parent_policy_version="policy-0000")


def test_offline_two_batch_rehearsal_resume_repeats_no_fixture_work(tmp_path):
    first = run_rehearsal(tmp_path / "rehearsal")
    assert first["planned_trajectories"] == 216
    assert first["new_trajectories_this_invocation"] == 216
    assert first["reused_batches"] == 0
    assert [batch["metrics"]["trajectory_count"] for batch in first["batches"]] == [108, 108]
    assert all(batch["metrics"]["updated"] for batch in first["batches"])
    assert all(batch["metrics"]["max_turn_tokens"] >= 2 for batch in first["batches"])

    second = run_rehearsal(tmp_path / "rehearsal")
    assert second["new_trajectories_this_invocation"] == 0
    assert second["reused_batches"] == 2
    assert second["final_policy_version"] == first["final_policy_version"]
    saved = (tmp_path / "rehearsal" / "rehearsal-report.json").read_text()
    assert '"new_trajectories_this_invocation": 0' in saved
    assert "separate from calibration" in saved
