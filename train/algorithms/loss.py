"""Unpadded, per-turn replay for the single-model notebook."""

import torch


def completion_logprobs(model, turn):
    """Use the final prompt token to predict the first action token."""
    if not turn.prompt_length or not turn.completion_length:
        raise ValueError("replay requires a prompt and a nonempty action")
    ids = torch.tensor([turn.prompt_token_ids + turn.completion_token_ids],
                       device=next(model.parameters()).device)
    n = turn.completion_length
    # Drop the final input. Only project hidden states predicting action tokens.
    logits = model(input_ids=ids[:, :-1], use_cache=False, logits_to_keep=n).logits
    return logits[0, -n:].float().log_softmax(-1).gather(1, ids[0, -n:, None]).squeeze(1)


def actor_loss(logp, old_logp, advantage, algorithm, clip=0.2):
    """RLOO sums token scores. GRPO returns a sum for trajectory normalization."""
    if algorithm == "rloo":
        return -advantage * logp.sum()
    if algorithm == "grpo":
        ratio = (logp - old_logp.detach()).exp()
        clipped = ratio.clamp(1 - clip, 1 + clip)
        return -torch.minimum(ratio * advantage, clipped * advantage).sum()
    raise ValueError(f"unknown algorithm {algorithm}")
