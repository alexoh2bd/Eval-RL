"""The notebook's tensor checks are optional in the CPU contracts environment."""

import pytest

torch = pytest.importorskip("torch")

from train.algorithms.loss import actor_loss, completion_logprobs
from train.policy.notebook import ToyPolicy
from train.rollout.trajectory import Turn


@pytest.mark.parametrize("method", ["rloo", "grpo"])
@pytest.mark.parametrize("advantage", [-1.0, 1.0])
def test_sampled_actions_and_causal_shift(method, advantage):
    policy = ToyPolicy()
    turn = Turn(turn_index=0, prompt_token_ids=[0, 1], completion_token_ids=[2, 3],
                completion_logprobs=[-1.38629436] * 2, finish_reason="stop")
    scores = completion_logprobs(policy, turn)
    old = torch.tensor(turn.completion_logprobs)
    torch.testing.assert_close(scores, old)
    loss = actor_loss(scores, old, advantage, method)
    loss.backward()
    grad = policy.table.weight.grad
    # Only the final prompt token and first generated token predict actions.
    assert torch.count_nonzero(grad[[0, 3]]) == 0
    assert grad[1, 2] * advantage < 0 and grad[2, 3] * advantage < 0
    torch.optim.SGD(policy.parameters(), lr=0.1).step()
    assert ((completion_logprobs(policy, turn) - old) * advantage > 0).all()


@pytest.mark.parametrize(("ratio", "advantage"), [(1.5, 1.0), (0.5, -1.0)])
def test_grpo_clips_improvement(ratio, advantage):
    old = torch.tensor([-2.0])
    new = (old + torch.tensor(ratio).log()).requires_grad_()
    actor_loss(new, old, advantage, "grpo").backward()
    assert new.grad.item() == 0
