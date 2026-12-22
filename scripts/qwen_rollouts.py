"""Small Qwen3.5-9B retrieval experiment. Python 3.11+.

No GPU, no cloud: python qwen_rollouts.py test
Model Garden: pip install google-auth requests
  gcloud auth application-default login   # local development only
  Export PROJECT, REGION, ENDPOINT_ID, ENDPOINT_DNS (hostname only), MODEL_ID.
  python qwen_rollouts.py collect --tasks 2 --samples 4 --out pilot.jsonl
  If native tools aren't supported, use --text --out text-pilot.jsonl.
  Use --logprobs only if your container supports OpenAI logprobs.
Training: use a fresh GPU environment with compatible CUDA PyTorch, then
  pip install -U trl peft datasets transformers accelerate jmespath
  python qwen_rollouts.py train --steps 2 --tasks 32 --out adapter
The trainer regenerates trajectories from the task IDs, never from JSONL.
Use --start 100000 for separate held-out tasks. Keep the generator, prompt,
checkpoint revision and tool protocol fixed across comparable evaluations.
Replace task(), Retrieval and TOOLS together for your own benchmark.

FreeCAD tasks (scripts/cad_env.py; needs Docker and the cad-grader image):
  vllm serve Qwen/Qwen3.5-0.8B --language-model-only --enable-auto-tool-choice --tool-call-parser qwen3_coder
  python qwen_rollouts.py collect --env cad --tasks-dir datasets/cad-train --tasks 40 --samples 4 \\
      --base-url http://localhost:8000 --model Qwen/Qwen3.5-0.8B --no-thinking --max-tokens 6000 \\
      --workers 8 --out jobs/cad-qwen/base-0.8b-train.jsonl
"""
import argparse
import json
import os
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MODEL = "Qwen/Qwen3.5-9B"
VERSION = "lookup-v1"


def task(task_id):
    a, b = random.Random(task_id).sample(range(1000, 9999), 2)
    prompt = (f"Look up records {a} and {b}. Submit the signed difference "
              f"(value of {a} minus value of {b}). You must look up both records "
              "before submitting. You have two lookups and one submission. "
              "After submitting, reply Done.")
    return {"task_id": task_id, "prompt": [{"role": "user", "content": prompt}]}


class Retrieval:
    def reset(self, task_id, **kwargs) -> None:
        rng = random.Random(int(task_id))
        self.data = {key: rng.randrange(10000, 99999)
                     for key in rng.sample(range(1000, 9999), 2)}
        self.seen = set()
        self.lookups = 0
        self.closed = False
        self.score = 0.0

    def lookup(self, key: int) -> str:
        """Read one record.

        Args:
            key: Integer record identifier.
        """
        if self.closed or self.lookups >= 2:
            return "No lookups left."
        self.lookups += 1
        if type(key) is not int or key not in self.data:
            return "Unknown record."
        self.seen.add(key)
        return f"Record {key} has value {self.data[key]}."

    def submit(self, answer: int) -> str:
        """Submit the signed difference once.

        Args:
            answer: First value minus second value.
        """
        if self.closed:
            return "Already submitted."
        self.closed = True
        a, b = self.data.values()
        self.score = float(len(self.seen) == 2 and type(answer) is int and answer == a - b)
        return "Submission recorded."

    def get_reward(self) -> float:
        return self.score


TOOLS = [{"type": "function", "function": {
    "name": name, "description": desc,
    "parameters": {"type": "object", "properties": {arg: {"type": "integer"}},
                   "required": [arg], "additionalProperties": False}}}
    for name, arg, desc in [("lookup", "key", "Read one record by ID."),
                            ("submit", "answer", "Submit the signed difference once.")]]


def envs():
    """name -> (task, environment class, tool schemas, env version)."""
    import cad_env
    return {"lookup": (task, Retrieval, TOOLS, VERSION),
            "cad": (cad_env.task, cad_env.CadEnv, cad_env.TOOLS, "cad-v1")}


def episode(row, sample, call, text=False, env_name="lookup"):
    _, env_cls, tools, version = envs()[env_name]
    arg_of = {t["function"]["name"]: t["function"]["parameters"]["required"][0] for t in tools}
    env = env_cls()
    env.reset(row["task_id"])
    tool_calls = 0
    messages = [dict(m) for m in row["prompt"]]
    if text:
        messages[0]["content"] += (' Each turn output only one JSON object, '
            'either {"lookup":1234} or {"submit":-123}.')
    steps = []
    stop = "turn_limit"
    for _ in range(4):
        reply = call(messages)
        steps.append(reply)
        c = reply["choices"][0]
        m = c["message"]
        if c.get("finish_reason") == "length":
            stop = "truncated"
            break
        try:
            if text:
                content = (m.get("content") or "").split("</think>")[-1].strip()
                obj = json.loads(content)
                (name, value), = obj.items()
                args = {arg_of[name]: value}
                messages.append({"role": "assistant", "content": m["content"]})
                calls = [(None, name, args)]
            else:
                tc = m.get("tool_calls") or []
                messages.append({"role": "assistant", "content": m.get("content") or "",
                                 **({"tool_calls": tc} if tc else {})})
                if not tc:
                    stop = "no_tool_call"
                    break
                calls = [(t["id"], t["function"]["name"], json.loads(t["function"]["arguments"]))
                         for t in tc]
            for cid, name, args in calls:
                arg_of[name]  # KeyError for a tool the env does not offer
                result = getattr(env, name)(**args)
                tool_calls += 1
                messages.append({"role": "user" if text else "tool", "content": result,
                                 **({} if text else {"tool_call_id": cid})})
            if env.closed:
                stop = "submitted" if env_name == "lookup" else "out_of_runs"
                break
        except (KeyError, TypeError, ValueError, AttributeError):
            stop = "invalid_action"
            break
    record = dict(task_id=row["task_id"], sample=sample, messages=messages,
                  responses=steps, reward=env.get_reward(), stop=stop, tool_calls=tool_calls,
                  env_version=version, protocol="text" if text else "tools")
    if env_name == "cad":  # diagnostics only: did the last script run, and the validator's reasons
        record.update(script_ran=env.ran_ok, grader=env.result)
    return record


def collect(a):
    if a.base_url:  # self-hosted vLLM on the same machine
        import requests
        session, eid, model_id = requests.Session(), a.base_url, a.model
        url = a.base_url.rstrip("/") + "/v1/chat/completions"
    else:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        project, region, eid, host, model_id = (os.environ[k] for k in
            ("PROJECT", "REGION", "ENDPOINT_ID", "ENDPOINT_DNS", "MODEL_ID"))
        host = host.removeprefix("https://").rstrip("/")
        if not re.fullmatch(r"[a-zA-Z0-9.-]+\.prediction\.vertexai\.goog", host):
            raise ValueError("Use the Google dedicated endpoint DNS hostname ending .prediction.vertexai.goog")
        url = f"https://{host}/v1beta1/projects/{project}/locations/{region}/endpoints/{eid}/chat/completions"
        session = AuthorizedSession(google.auth.default(scopes=[
            "https://www.googleapis.com/auth/cloud-platform"])[0])
    make_task, _, tools, _ = envs()[a.env]
    config = dict(model=model_id, temperature=0.8, top_p=0.95, max_tokens=a.max_tokens)
    if not a.text:
        config.update(tools=tools, tool_choice="auto")
    if a.logprobs:
        config["logprobs"] = True
    if a.no_thinking:
        config["chat_template_kwargs"] = {"enable_thinking": False}

    def call(messages):
        r = session.post(url, json=dict(config, messages=messages), timeout=180)
        if not r.ok:
            raise RuntimeError(f"HTTP {r.status_code} {r.text[:600]}")
        data = r.json()
        if a.logprobs and not data["choices"][0].get("logprobs"):
            raise RuntimeError("No logprobs returned for this turn. Retry without --logprobs.")
        return data

    lock = threading.Lock()

    def run(job):
        i, j = job
        start = time.monotonic()
        try:
            record = episode(make_task(i), j, call, a.text, a.env)
        except Exception as e:  # endpoint or verifier failure: recorded, never scored as 0
            record = dict(task_id=make_task(i)["task_id"], sample=j, reward=None, stop="error",
                          tool_calls=0, error=f"{type(e).__name__}: {e}"[:2000])
        record.update(task_index=i, request_options=config, endpoint=eid, policy_label=a.policy,
                      latency_s=round(time.monotonic() - start, 3))
        with lock:
            print(json.dumps(record, ensure_ascii=False), file=f, flush=True)
        return record

    # Exclusive create prevents accidental mixing of runs. Errors are not negative rewards.
    with open(a.out, "x", encoding="utf8") as f, ThreadPoolExecutor(a.workers) as pool:
        first = list(pool.map(run, [(a.start, j) for j in range(a.samples)]))
        print(a.start, [r["reward"] for r in first], [r["stop"] for r in first], flush=True)
        if not any(r["tool_calls"] for r in first):
            print("No tool call in first group. Inspect raw responses and tool support before scaling.")
            return
        rest = list(pool.map(run, [(i, j) for i in range(a.start + 1, a.start + a.tasks) for j in range(a.samples)]))
    groups = {}
    for r in first + rest:
        groups.setdefault(r["task_index"], []).append(r)
    varied = errors = 0
    for i, g in sorted(groups.items()):
        rewards = [r["reward"] for r in g]
        errors += rewards.count(None)
        varied += int(len({x for x in rewards if x is not None}) > 1)
        if i != a.start:
            print(i, rewards, [r["stop"] for r in g], flush=True)
    print(f"Groups with mixed rewards: {varied}/{a.tasks}. Errored episodes (not scored): {errors}")


def train(a):
    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from trl import GRPOConfig, GRPOTrainer
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("This demo expects one BF16-capable CUDA GPU.")
    if Path(a.out).exists():
        raise FileExistsError("Choose a new adapter output directory.")
    make_task, env_cls, _, _ = envs()[a.env]
    data = Dataset.from_list([make_task(i) for i in range(a.start, a.start + a.tasks)])
    cfg = GRPOConfig(output_dir=a.out, max_steps=a.steps, learning_rate=5e-6,
        model_init_kwargs={"dtype": "bfloat16"}, bf16=True, use_vllm=False,
        gradient_checkpointing=True, per_device_train_batch_size=1,
        gradient_accumulation_steps=a.samples, num_generations=a.samples,
        max_completion_length=a.max_completion, max_tool_calling_iterations=4,
        chat_template_kwargs={"enable_thinking": False}, temperature=0.8, top_p=0.95,
        logging_steps=1, report_to="none", save_strategy="no", seed=42)
    lora = LoraConfig(r=8, lora_alpha=16, task_type="CAUSAL_LM",
                      target_modules=["q_proj", "v_proj"])
    trainer = GRPOTrainer(model=a.model, args=cfg, train_dataset=data,
                          environment_factory=env_cls, peft_config=lora)
    trainer.train()
    trainer.save_model(a.out)


def test():
    for i in range(20):
        row = task(i)
        env = Retrieval()
        env.reset(i)
        (a, x), (b, y) = env.data.items()
        assert f"records {a} and {b}" in row["prompt"][0]["content"]
        env.submit(x - y)
        assert env.get_reward() == 0
        for text in (True, False):
            for offset in (0, 1):
                actions = iter([("lookup", a), ("lookup", b), ("submit", x-y+offset)])
                def mock(messages):
                    name, v = next(actions)
                    if text:
                        msg = {"content": json.dumps({name: v})}
                    else:
                        args = {"key" if name == "lookup" else "answer": v}
                        msg = {"tool_calls": [{"id": str(len(messages)), "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}
                    return {"choices": [{"message": msg}]}
                rec = episode(row, 0, mock, text)
                assert rec["stop"] == "submitted" and rec["reward"] == 1-offset
                assert len(rec["messages"]) == 7
                json.dumps(rec)
    for text, reason, message, expected in [
        (False, "length", {}, "truncated"),
        (False, "stop", {"content": "No tools"}, "no_tool_call"),
        (False, "tool_calls", {"tool_calls": [{}]}, "invalid_action"),
        (True, "stop", {"content": '{"get_reward":0}'}, "invalid_action"),
        (True, "stop", {"content": '{"lookup":0}'}, "turn_limit"),
    ]:
        def reply(messages):
            return {"choices": [{"message": message, "finish_reason": reason}]}
        rec = episode(task(1), 0, reply, text)
        assert rec["stop"] == expected and rec["reward"] == 0
    print("Passed 80 simulated episodes, 20 premature submissions and 5 error cases.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["test", "collect", "train"])
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--tasks", type=int, default=2)
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--steps", type=int, default=2)
    p.add_argument("--max-tokens", type=int, default=1024)
    p.add_argument("--max-completion", type=int, default=768, help="train: tokens across the whole episode")
    p.add_argument("--model", default=MODEL, help="train: checkpoint; collect --base-url: served model name")
    p.add_argument("--policy", default=None, help="label stored with each record (default: --model)")
    p.add_argument("--env", choices=["lookup", "cad"], default="lookup")
    p.add_argument("--tasks-dir", default="datasets/cad-train", help="cad: folder of task folders")
    p.add_argument("--base-url", help="collect: OpenAI-compatible server, e.g. http://localhost:8000")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--out")
    for flag in ("text", "no-thinking", "logprobs"):
        p.add_argument("--" + flag, action="store_true")
    a = p.parse_args()
    a.policy = a.policy or a.model
    if a.mode != "test" and not a.out:
        p.error("Provide --out for a new JSONL file or adapter directory.")
    if min(a.tasks, a.steps, a.max_tokens, a.samples, a.workers) < 1 or (a.mode == "train" and a.samples < 2):
        p.error("Use positive counts and at least two samples for GRPO.")
    if a.env == "cad":
        import cad_env
        if a.text:
            p.error("--text is only for the lookup task.")
        cad_env.TASK_DIRS[:] = cad_env.text_tasks(a.tasks_dir)
        if a.start + a.tasks > len(cad_env.TASK_DIRS):
            p.error(f"{a.tasks_dir} has {len(cad_env.TASK_DIRS)} text tasks; lower --start/--tasks.")
    if a.mode == "test":
        test()
    elif a.mode == "collect":
        collect(a)
    else:
        train(a)
