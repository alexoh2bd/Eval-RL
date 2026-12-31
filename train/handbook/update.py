"""Per-turn replay, one-step updates, and resumable Handbook checkpoints.

The replay path deliberately forwards and backpropagates one unpadded turn at
a time. Prompt tokens are context only; only the recorded assistant completion
tokens contribute to the policy objective.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping, Sequence

import torch

from train.algorithms.loss import actor_loss, completion_logprobs
from train.rollout.trajectory import Trajectory


def _trainable_parameters(model: torch.nn.Module) -> dict[str, torch.nn.Parameter]:
    params = {name: value for name, value in model.named_parameters() if value.requires_grad}
    if not params:
        raise ValueError("model has no trainable parameters")
    return params


def _config_value(config: Any) -> Any:
    """Convert common config objects to a stable, torch-serializable value."""
    if config is None or isinstance(config, (str, int, float, bool, list, tuple, dict)):
        return config
    if hasattr(config, "model_dump"):
        return config.model_dump(mode="json")
    raise TypeError("config must be a mapping, JSON-like value, or Pydantic model")


def update_policy(
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    trajectories: Sequence[Trajectory],
    advantages: Mapping[str, float],
    *,
    parent_policy_version: str,
    max_grad_norm: float = 1.0,
    drift_tolerance: float = 1e-5,
    algorithm: str = "rloo",
    clip: float = 0.2,
    length_normalize: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Replay sampled assistant actions and optionally take exactly one step.

    `dry_run=True` runs the same replay, drift, backward, and finite-gradient
    checks but does not change model or optimizer state. Advantages are keyed
    by rollout ID and are supplied by the caller's separate controller.
    """
    if not trajectories:
        raise ValueError("cannot update from an empty trajectory batch")
    if max_grad_norm <= 0 or drift_tolerance < 0:
        raise ValueError("max_grad_norm must be positive and drift_tolerance nonnegative")
    if algorithm not in {"rloo", "grpo"}:
        raise ValueError(f"unknown algorithm {algorithm}")

    ids = [row.rollout_id for row in trajectories]
    if len(ids) != len(set(ids)):
        raise ValueError("rollout IDs must be unique")
    missing = set(ids) - set(advantages)
    if missing:
        raise ValueError(f"missing advantages for rollouts: {sorted(missing)}")
    extra = set(advantages) - set(ids)
    if extra:
        raise ValueError(f"advantages contain unknown rollouts: {sorted(extra)}")
    for row in trajectories:
        if row.policy_version != parent_policy_version:
            raise ValueError(f"{row.rollout_id} was sampled by {row.policy_version}, expected {parent_policy_version}")
        if not row.turns or not any(turn.completion_length for turn in row.turns):
            raise ValueError(f"{row.rollout_id} has no replayable assistant actions")
        if not torch.isfinite(torch.tensor(float(advantages[row.rollout_id]))):
            raise ValueError(f"nonfinite advantage for {row.rollout_id}")

    params = _trainable_parameters(model)
    optimizer.zero_grad(set_to_none=True)
    was_training = model.training
    # Transformers enables activation checkpointing only in train mode. The
    # Handbook config uses zero dropout. Disable explicit dropout layers too.
    dropout_modes = {m: m.training for m in model.modules() if isinstance(m, torch.nn.Dropout)}
    model.train(bool(getattr(model, "is_gradient_checkpointing", False)))
    for layer in dropout_modes:
        layer.eval()
    device = next(iter(params.values())).device
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    token_counts = {row.rollout_id: sum(t.completion_length for t in row.turns) for row in trajectories}
    total_tokens = sum(token_counts.values())
    max_turn_tokens = max(t.completion_length for r in trajectories for t in r.turns)
    max_turn_context = max(t.total_token_count for r in trajectories for t in r.turns)
    max_turns = max(len(r.turns) for r in trajectories)
    drift = 0.0

    try:
        for row in trajectories:
            n_actions = token_counts[row.rollout_id]
            denom = len(trajectories) * (n_actions if length_normalize else 1)
            for turn in row.turns:
                if not turn.completion_length:
                    continue
                logp = completion_logprobs(model, turn)
                old = logp.new_tensor(turn.completion_logprobs)
                delta = (logp.detach() - old).abs().max().item()
                if not torch.isfinite(logp).all() or delta > drift_tolerance:
                    raise RuntimeError(
                        f"replay mismatch in {row.rollout_id}, turn {turn.turn_index}: "
                        f"max log-probability error {delta:.8g} exceeds {drift_tolerance:.8g}"
                    )
                drift = max(drift, delta)
                (actor_loss(logp, old, float(advantages[row.rollout_id]), algorithm, clip) / denom).backward()

        for name, param in params.items():
            if param.grad is not None and not torch.isfinite(param.grad).all():
                raise RuntimeError(f"nonfinite gradient in {name}")
        norm = torch.nn.utils.clip_grad_norm_(list(params.values()), max_grad_norm,
                                              error_if_nonfinite=True).item()
        has_signal = any(float(advantages[rid]) != 0.0 for rid in ids)
        before = ({name: param.detach().clone() for name, param in params.items()}
                  if not dry_run and norm > 0 and has_signal else {})
        if before:
            optimizer.step()
        changed = bool(before) and any(not torch.equal(param, before[name]) for name, param in params.items())
        if changed is False and before:
            raise RuntimeError("nonzero gradients produced no trainable parameter change")

        metric: dict[str, Any] = {
            "updated": bool(changed),
            "dry_run": dry_run,
            "grad_norm": norm,
            "max_logp_error": drift,
            "trajectory_count": len(trajectories),
            "turn_count": sum(len(r.turns) for r in trajectories),
            "assistant_token_count": total_tokens,
            "tokens_per_trajectory": {rid: token_counts[rid] for rid in ids},
            "mean_tokens_per_trajectory": total_tokens / len(trajectories),
            "max_turn_tokens": max_turn_tokens,
            "max_turn_context_tokens": max_turn_context,
            "max_turns_per_trajectory": max_turns,
            "length_normalized": length_normalize,
            "advantage_weighted_token_mass": sum(abs(float(advantages[rid])) * token_counts[rid] for rid in ids),
            "peak_cuda_memory_bytes": torch.cuda.max_memory_allocated(device) if device.type == "cuda" else None,
        }
        return metric
    finally:
        optimizer.zero_grad(set_to_none=True)
        model.train(was_training)
        for layer, mode in dropout_modes.items():
            layer.train(mode)


def save_checkpoint(
    path: str | Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    *,
    config: Any,
    batch_id: int,
    parent_policy_version: str,
    policy_version: str,
    metrics: Mapping[str, Any] | None = None,
) -> None:
    """Atomically save adapter/trainable weights, optimizer, and RNG states."""
    if batch_id < -1:
        raise ValueError("batch_id must be -1 (initial) or nonnegative")
    params = _trainable_parameters(model)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".part")
    state = {
        "schema_version": 1,
        "config": _config_value(config),
        "batch_id": batch_id,
        "parent_policy_version": parent_policy_version,
        "policy_version": policy_version,
        "weights": {name: param.detach().cpu().clone() for name, param in params.items()},
        "optimizer": optimizer.state_dict(),
        "cpu_rng": torch.get_rng_state(),
        "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
        "metrics": dict(metrics or {}),
    }
    try:
        torch.save(state, temporary)
        os.replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


def load_checkpoint(
    path: str | Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    *,
    expected_config: Any,
    expected_batch_id: int,
    expected_parent_policy_version: str,
) -> tuple[str, dict[str, Any]]:
    """Restore a checkpoint only when its experiment and parent chain match."""
    state = torch.load(Path(path), map_location="cpu", weights_only=True)
    if state.get("schema_version") != 1:
        raise ValueError("unsupported checkpoint schema")
    expected = (_config_value(expected_config), expected_batch_id, expected_parent_policy_version)
    observed = (state.get("config"), state.get("batch_id"), state.get("parent_policy_version"))
    if observed != expected:
        raise ValueError("checkpoint config, batch, or parent policy does not match")
    params = _trainable_parameters(model)
    weights = state.get("weights", {})
    if weights.keys() != params.keys():
        raise ValueError("checkpoint trainable parameter names do not match model")
    for name, param in params.items():
        if weights[name].shape != param.shape:
            raise ValueError(f"checkpoint shape mismatch for {name}")
    with torch.no_grad():
        for name, param in params.items():
            param.copy_(weights[name].to(device=param.device, dtype=param.dtype))
    optimizer.load_state_dict(state["optimizer"])
    torch.set_rng_state(state["cpu_rng"])
    if state.get("cuda_rng") is not None and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(state["cuda_rng"])
    return state["policy_version"], dict(state.get("metrics", {}))
