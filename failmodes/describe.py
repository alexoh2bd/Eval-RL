"""Describe failed trials from the whole trajectory: one-sentence failure, one-paragraph description, 1-3 key steps.

python -m failmodes.describe pick     [--n 100]      # choose failures, every failed task at least once -> jobs/failmodes/describe_queue.txt
python -m failmodes.describe show     ARM/TRIAL      # the prompt exactly as the model sees it
python -m failmodes.describe estimate                # count_tokens over the queue, print batch cost
python -m failmodes.describe submit                  # Message Batches API
python -m failmodes.describe collect  BATCH_ID       # -> jobs/failmodes/descriptions.jsonl
"""
import argparse
import collections
import json
import random
import sys
import time
from pathlib import Path

import anthropic
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request

from failmodes.casefile import (ROLLOUTS, TASKS, TRIALS, agent_steps, artifact_diff, failed, outcome, read_text,
                                references, test_index, test_source)

MODEL = "claude-sonnet-5-5"
PRICE_IN, PRICE_OUT = 1.0, 5.0  # $/MTok, batch
OUT_CHARS = 2000                # per tool output; head + tail kept
MAX_CHARS = 1_600_000           # <1M tokens even for dense output (hex dumps run ~0.45 tokens/char)
PILOT = {"production-planning", "sglang-qwen-burst", "vf2-speedup-networkx"}
QUEUE = Path("jobs/failmodes/describe_queue.txt")
OUT = Path("jobs/failmodes/descriptions.jsonl")
BATCH = Path("jobs/failmodes/describe_batch.json")

SYSTEM = """You are reading the full record of an AI coding agent that FAILED a graded task, to explain why it failed.

You get the task instruction, what the grader reported (failed tests, test output, the source of the failing tests; \
for some runs only the overall score is known), a reference solution, how often five agent setups passed this task, a \
diff of the agent's final files against a passing run when one exists, and the agent's whole run as a transcript. Each \
transcript step is headed "## step N"; long command outputs are cut in the middle.

Describe this failure in plain language, specific to this run. Do not classify it or use category names.

failure: ONE sentence, in the task's own terms, saying what went wrong. Name the concrete thing, e.g. "Ranked orders \
by revenue, but the grader expects the plan that maximises quantity shipped." If a number was missed (speed, accuracy, \
a size limit), give the target and what the agent reached.

description: ONE paragraph (roughly 5-8 sentences). What the agent did and how it read the task; the step where it went \
wrong and what it believed there, quoting its own words if they show its reasoning; what it saw and missed or set aside; \
how that led to the failing check (what the grader expected vs what it got); what would most likely have passed. Cite \
steps as "step N". If the grader or the environment is at fault rather than the agent, say so and why.

key_steps: 1 to 3 step numbers (the N in "## step N") where the failure was decided, most important first. Usually the \
step that committed to the wrong approach or assumption, or that stopped work too early.

Base every claim on the record. If the record cannot show why a check failed, say what is and is not known."""

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["failure", "description", "key_steps"],
    "properties": {"failure": {"type": "string"}, "description": {"type": "string"},
                   "key_steps": {"type": "array", "items": {"type": "integer"}}},
}


def cut(s: str, n: int) -> str:
    return s if len(s) <= n else f"{s[:n // 2]}\n...[{len(s) - n} chars cut]...\n{s[-n // 2:]}"


def transcript(traj: dict, out_chars: int = OUT_CHARS) -> str:
    parts = []
    for s in agent_steps(traj):
        p = [f"## step {s['step']}"]
        if s["stop_reason"]:
            p.append(f"[stopped: {s['stop_reason']}]")
        if s["reasoning"].strip():
            p.append("THINKING: " + s["reasoning"].strip())
        if s["msg"].strip():
            p.append("SAYS: " + s["msg"].strip())
        for c in s["calls"]:
            p.append(f"RUNS ({c['tool']}): {cut(c['cmd'], 6000)}")
            if c["out"]:
                o = c["out"].split('\n{"detailedContent"', 1)[0]  # Copilot repeats the output as JSON
                p.append("RESULT: " + cut(o, out_chars))
        parts.append("\n".join(p))
    return "\n\n".join(parts)


def case_text(arm: str, trial: str, rows: list[dict], refs: dict) -> str:
    r = next(x for x in rows if x["arm"] == arm and x["trial"] == trial)
    task = r["task"]
    traj = json.loads((ROLLOUTS / arm / trial / "trajectory.json").read_text())
    out = outcome(arm, trial, r["reward"])
    idx = test_index(task)
    names = [t["name"] for t in out["failed_tests"]] or [c["name"] for c in out["criteria"]]
    rates = collections.defaultdict(lambda: [0, 0])
    for x in rows:
        if x["task"] == task:
            rates[x["arm"]][0] += not failed(x)
            rates[x["arm"]][1] += 1

    sec = [f"# Task: {task}\n\n{read_text(TASKS / task / 'instruction.md', 12000)}",
           f"# Grader result\nscore: {r['reward']}"]
    if out["failed_tests"]:
        sec.append("failed tests:\n" + "\n".join(f"- {t['name']} [{t['status']}] {t['message']}\n  {t['trace'][-800:]}".rstrip()
                                                 for t in out["failed_tests"][:30]))
    if out["criteria"]:
        sec.append("failed criteria:\n" + json.dumps(out["criteria"], ensure_ascii=False, indent=1))
    if out["stdout_tail"]:
        sec.append("test output (end):\n" + out["stdout_tail"])
    if not out["has_verifier"]:
        sec.append("(Only the overall score is known for this run; which tests failed is not recorded.)")
    srcs = {n: s for n in names if (s := test_source(idx, n))}
    if srcs:
        sec.append("# Source of the failing tests\n" + "\n\n".join(s[:4000] for s in list(srcs.values())[:6]))
    else:  # unknown failing tests: show the test files themselves
        files = sorted((TASKS / task / "tests").rglob("*.py"))
        sec.append("# Test files\n" + cut("\n\n".join(f"### {p.relative_to(TASKS / task)}\n{p.read_text(errors='replace')}" for p in files), 20000))
    sol = sorted(p for p in (TASKS / task / "solution").rglob("*") if p.is_file())
    sec.append("# Reference solution\n" + cut("\n\n".join(f"### {p.name}\n{p.read_text(errors='replace')}" for p in sol
                                                          if p.stat().st_size < 200_000), 12000))
    sec.append("# Pass rates on this task\n" + ", ".join(f"{a}: {p}/{n}" for a, (p, n) in sorted(rates.items())))
    d = artifact_diff(arm, trial, refs.get(task), limit=8000)
    if d:
        sec.append(f"# Agent's final files vs a passing run ({'/'.join(refs[task])})\n{d}")
    t = transcript(traj)
    if len(t) > MAX_CHARS:
        t = cut(transcript(traj, 300), MAX_CHARS)
    sec.append(f"# Agent run: {arm}\n\n{t}")
    return "\n\n".join(sec)


def params(text: str) -> dict:
    return {"model": MODEL, "max_tokens": 16000,
            "system": [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
            "output_config": {"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
            "messages": [{"role": "user", "content": text}]}


def pick(rows: list[dict], n: int, seed: int = 0) -> list[tuple[str, str]]:
    """Round-robin over failed tasks (pilot tasks excluded) so every task appears before any appears twice;
    within a task, rotate arms."""
    rng = random.Random(seed)
    by_task = collections.defaultdict(list)
    for x in rows:
        if failed(x) and x["task"] not in PILOT and x["has_traj"] and (ROLLOUTS / x["arm"] / x["trial"] / "trajectory.json").is_file():
            by_task[x["task"]].append(x)
    for xs in by_task.values():
        rng.shuffle(xs)
        arms = collections.defaultdict(list)
        for x in xs:
            arms[x["arm"]].append(x)
        order = sorted(arms, key=lambda a: rng.random())
        xs[:] = [arms[a][i] for i in range(len(xs)) for a in order if i < len(arms[a])]  # one per arm per round
    out, depth = [], 0
    tasks = sorted(by_task, key=lambda t: rng.random())
    while len(out) < n and any(len(v) > depth for v in by_task.values()):
        out += [(by_task[t][depth]["arm"], by_task[t][depth]["trial"]) for t in tasks if len(by_task[t]) > depth]
        depth += 1
    return out[:n]


def queue() -> list[tuple[str, str]]:
    return [tuple(l.split("/", 1)) for l in QUEUE.read_text().split()]


def cid(arm: str, trial: str) -> str:
    return (arm.split("-")[0] + "_" + trial.replace(".", "_"))[-64:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pick", "show", "estimate", "submit", "collect"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--n", type=int, default=100)
    a = ap.parse_args()
    rows = json.loads(TRIALS.read_text())
    refs = references(rows)
    if a.cmd == "pick":
        q = pick(rows, a.n)
        QUEUE.write_text("\n".join(f"{arm}/{t}" for arm, t in q) + "\n")
        print(len(q), "cases,", len({t.split("__")[0] for _, t in q}), "tasks", collections.Counter(arm for arm, _ in q))
    elif a.cmd == "show":
        print(SYSTEM, "\n\n=====\n\n", case_text(*a.arg.split("/", 1), rows, refs))
    elif a.cmd == "estimate":
        client, tot = anthropic.Anthropic(), 0
        for arm, t in queue():
            p = params(case_text(arm, t, rows, refs))
            tot += client.messages.count_tokens(model=MODEL, system=p["system"], messages=p["messages"]).input_tokens
        n = len(queue())
        print(f"{n} cases, {tot:,} input tokens; est ${(tot * PRICE_IN + n * 6000 * PRICE_OUT) / 1e6:.2f} at batch price (6k output each)")
    elif a.cmd == "submit":
        client, q = anthropic.Anthropic(), queue()
        reqs = [Request(custom_id=cid(arm, t), params=MessageCreateParamsNonStreaming(**params(case_text(arm, t, rows, refs))))
                for arm, t in q]
        b = client.messages.batches.create(requests=reqs)
        BATCH.write_text(json.dumps({"id": b.id, "ids": {cid(arm, t): [arm, t] for arm, t in q}}, indent=1))
        print(b.id, b.processing_status, len(reqs), "requests")
    elif a.cmd == "collect":
        client, meta = anthropic.Anthropic(), json.loads(BATCH.read_text())
        while (b := client.messages.batches.retrieve(a.arg)).processing_status != "ended":
            print(b.processing_status, b.request_counts, flush=True)
            time.sleep(60)
        done = {json.loads(l)["custom_id"] for l in OUT.read_text().splitlines()} if OUT.exists() else set()
        use = [0, 0]
        with OUT.open("a") as f:
            for r in client.messages.batches.results(a.arg):
                if r.custom_id in done:
                    continue
                arm, t = meta["ids"][r.custom_id]
                row = {"custom_id": r.custom_id, "arm": arm, "trial": t, "task": t.split("__")[0], "judge": MODEL}
                msg = r.result.message if r.result.type == "succeeded" else None
                if msg and msg.stop_reason == "refusal":  # batches reject `fallbacks`; re-run with them
                    msg = client.beta.messages.create(**params(case_text(arm, t, rows, refs)),
                                                      betas=["server-side-fallback-2026-07-01"], fallbacks="default")
                if msg is None or msg.stop_reason in ("refusal", "max_tokens"):
                    f.write(json.dumps({**row, "error": msg.stop_reason if msg else r.result.type}) + "\n")
                    continue
                u = msg.usage
                use[0] += u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)
                use[1] += u.output_tokens
                lab = json.loads(next(b.text for b in msg.content if b.type == "text"))
                f.write(json.dumps({**row, "label": lab}, ensure_ascii=False) + "\n")
        print(f"tokens in {use[0]:,}, out {use[1]:,}; ~${(use[0] * PRICE_IN + use[1] * PRICE_OUT) / 1e6:.2f}")


if __name__ == "__main__":
    sys.exit(main())
