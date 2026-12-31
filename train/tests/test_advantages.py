"""Step 3 tests for rloo_advantages() using pytest and hand-calculated groups.

Assert the two-peer case, zero sum, ties and rejection of undersized groups.
When GRPO is added, check normalization and zero variance on the same data.
"""

import pytest

from train.algorithms.rloo import rloo_advantages


def test_two_peer_advantages_are_reward_minus_the_other():
    advantages = rloo_advantages({"a": 0.2, "b": 0.8})
    assert advantages["a"] == pytest.approx(-0.6)
    assert advantages["b"] == pytest.approx(0.6)


def test_advantages_sum_to_zero():
    advantages = rloo_advantages({"a": 0.0, "b": 0.0, "c": 1.0, "d": 0.0})
    assert advantages["a"] == pytest.approx(-1.0 / 3.0)
    assert advantages["c"] == pytest.approx(1.0)
    assert sum(advantages.values()) == pytest.approx(0.0)


def test_equal_rewards_have_zero_advantage():
    advantages = rloo_advantages({"a": 0.5, "b": 0.5, "c": 0.5})
    assert advantages == {"a": 0.0, "b": 0.0, "c": 0.0}


def test_mixed_signs_keep_reward_order():
    advantages = rloo_advantages({"low": -1.0, "mid": 0.25, "high": 0.75})
    assert advantages["low"] < 0
    assert advantages["high"] > 0
    assert advantages["low"] < advantages["mid"] < advantages["high"]


def test_missing_grades_stay_out_of_the_group_mean():
    advantages = rloo_advantages({"a": 0.0, "b": None, "c": 1.0})
    assert set(advantages) == {"a", "c"}
    assert advantages["a"] == pytest.approx(-1.0)
    assert advantages["c"] == pytest.approx(1.0)


def test_rejects_groups_with_fewer_than_two_graded_rewards():
    with pytest.raises(ValueError, match="at least two"):
        rloo_advantages({"a": 0.4})
    with pytest.raises(ValueError, match="at least two"):
        rloo_advantages({"a": 0.4, "b": None})


def test_grpo_population_scaling_and_ties():
    from train.algorithms.grpo import grpo_advantages

    assert grpo_advantages({"a": 0.0, "b": 1.0, "c": None}) == pytest.approx({"a": -1, "b": 1})
    assert grpo_advantages({"a": 0.0, "b": 0.0}) == {"a": 0.0, "b": 0.0}
    with pytest.raises(ValueError):
        grpo_advantages({"a": 1.0, "b": float("nan")})
