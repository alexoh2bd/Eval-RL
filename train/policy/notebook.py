"""Direct sampling for Colab. No separate serving process or public endpoint."""

from types import SimpleNamespace

import torch

from train.rollout.trajectory import Turn


class ToyPolicy(torch.nn.Module):
    """Four categorical distributions, one per task and round, for CPU checks."""

    def __init__(self):
        super().__init__()
        self.table = torch.nn.Embedding(4, 4)
        torch.nn.init.zeros_(self.table.weight)

    def forward(self, input_ids, **kwargs):
        return SimpleNamespace(logits=self.table(input_ids))

    @torch.no_grad()
    def sample(self, messages, task_index, turn_index, seed):
        prompt = [task_index * 2 + turn_index]
        logits = self.table.weight[prompt[0]]
        token = torch.multinomial(logits.softmax(0), 1, generator=torch.Generator().manual_seed(seed))
        turn = Turn(turn_index=turn_index, prompt_token_ids=prompt,
                    completion_token_ids=token.tolist(),
                    completion_logprobs=logits.log_softmax(0)[token].tolist(),
                    finish_reason="stop")
        return turn, "ABCD"[token.item()]


def load_qwen(name, revision, lora):
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Select a BF16-capable GPU runtime for the live run.")
    tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
    base = AutoModelForCausalLM.from_pretrained(
        name, revision=revision, dtype=torch.bfloat16, device_map={"": 0},
    )
    model = get_peft_model(base, LoraConfig(
        task_type="CAUSAL_LM", r=lora.rank, lora_alpha=lora.alpha,
        lora_dropout=lora.dropout, target_modules=["q_proj", "v_proj"],
    ))
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.print_trainable_parameters()
    return model, tokenizer


@torch.no_grad()
def sample_qwen(model, tokenizer, messages, turn_index, seed, context_limit, max_new):
    """Record sampled IDs before decoding. Override checkpoint sampling defaults."""
    from transformers import GenerationConfig

    ids = tokenizer.apply_chat_template(
        messages, tokenize=True, add_generation_prompt=True, enable_thinking=False,
        return_dict=False, return_tensors="pt",
    ).to(model.device)
    if ids.shape[1] + max_new > context_limit:
        raise ValueError("Prompt exceeds the configured budget. No truncation applied.")
    torch.manual_seed(seed)
    options = GenerationConfig(
        do_sample=True, temperature=1.0, top_p=1.0, top_k=0, max_new_tokens=max_new,
        eos_token_id=tokenizer.eos_token_id, pad_token_id=tokenizer.pad_token_id,
        return_dict_in_generate=True, output_scores=True, use_cache=True,
    )
    result = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                            generation_config=options)
    tokens = result.sequences[0, ids.shape[1]:]
    scores = torch.cat(result.scores).float().log_softmax(-1)
    selected = scores.gather(1, tokens[:, None]).squeeze(1)
    turn = Turn(turn_index=turn_index, prompt_token_ids=ids[0].tolist(),
                completion_token_ids=tokens.tolist(), completion_logprobs=selected.tolist(),
                finish_reason="stop" if tokens[-1].item() == tokenizer.eos_token_id else "length")
    return turn, tokenizer.decode(tokens, skip_special_tokens=True).strip()
