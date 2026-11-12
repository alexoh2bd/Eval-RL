"""Generate one Harbor job config per (agent, retrieval arm) from a single set of settings.

All arms for an agent share model, turn budget, dataset, attempts, environment and
sandbox size; they differ only in ``kwargs.arm`` (plus the corpus upload for a1
and the memory folder for a4), the MCP server (a2/a3, Codex), the arm's prompt
file and the extra allowed hosts. Re-run this instead of hand-editing the YAMLs
so the arms cannot drift apart.

    uv run python -m retrieval.make_arm_configs --agent codex \\
        --retrieval-url https://<tunnel-host> [--nexus-url https://<workspace-host>/mcp] \\
        [--memory-dir datasets/frontiermemory/memory]

Writes ``configs/retrieval/<agent>/arm-<arm>.yaml``.

Daytona network allowlist (``agents[].extra_allowed_hosts``): an explicit list
*replaces* Harbor's inferred model host on network-restricted tasks
(``harbor/trial/trial.py`` network plan), so for Codex, which calls the model
API from inside the sandbox, the model host is always listed. terminus-2 calls
the model from the host and needs no sandbox egress for it; only the retrieval
host is allowed (a2). On tasks whose agent phase is already public, the list is a
no-op. FrontierMemory's network-restricted tasks are all single-container, where
Daytona's hostname allowlist works.

Sandbox size: the Daytona quota is 10 vCPU / 10 GiB RAM / 30 GiB disk in total,
and at most 10 GB disk per sandbox. Trials run one at a time (``--n-concurrent 1``)
so every task gets its own CPU/RAM ask (largest: 2 vCPU / 8 GiB); disk is capped at
10240 MB (``--storage-mb``) because several tasks ask for 20 GiB, which Daytona
rejects at sandbox creation.

Agent budget: ``--agent-timeout`` (default 900 s = 15 min) for both harnesses;
terminus-2 also has ``--max-turns``. Codex has no turn option.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urlparse

import yaml

REPO = Path(__file__).resolve().parents[1]
PROMPTS = Path("retrieval/prompts")
AGENT_CLASSES = {
    "codex": "retrieval.harbor_agents:RetrievalCodex",
    "terminus-2": "retrieval.harbor_agents:RetrievalTerminus2",
}
AGENT_ARMS = {"codex": ("a0", "a1", "a2", "a3", "a4"), "terminus-2": ("a0", "a1", "a2", "a4")}
DEFAULT_MODELS = {"codex": "openai/gpt-6-luna", "terminus-2": "anthropic/claude-sonnet-5-5"}
# Agents that call the model API from inside the sandbox and so need its host allowed.
SANDBOX_INFERENCE = {"codex"}
MODEL_HOSTS = {"anthropic": "api.anthropic.com", "openai": "api.openai.com"}
# FrontierMemory tasks whose tools are MCP sidecars (world/company/csm/teams). terminus-2
# cannot call MCP tools, so it only runs the other seven tasks.
MCP_TOOL_TASKS = {
    "apex-brightpath-market-share", "apex-brightpath-seat-surplus", "apex-eurogrid-curtailment",
    "automationbench-marketing-content-gap-analysis", "automationbench-sales-chatgpt-proposal-customization",
    "automationbench-sales-partnership-contract", "enterpriseops-csm-26d1b04a", "enterpriseops-teams-2725d17f",
}
RETRIEVAL_PLACEHOLDER = "https://RETRIEVAL-TUNNEL-HOST"
NEXUS_PLACEHOLDER = "https://NEXUS-WORKSPACE-HOST/mcp"
MEMORY_PLACEHOLDER = "datasets/frontiermemory/memory"


def host_of(url: str) -> str:
    return urlparse(url).hostname or url


def task_names_for(agent: str, dataset_path: str | None, explicit: list[str] | None) -> list[str] | None:
    if explicit:
        return explicit
    if agent != "terminus-2" or not dataset_path:
        return None
    root = REPO / dataset_path
    if not root.is_dir():
        raise SystemExit(f"--dataset-path {dataset_path} not found; needed to pick terminus-2's non-MCP tasks")
    return sorted(p.name for p in root.iterdir() if (p / "task.toml").is_file() and p.name not in MCP_TOOL_TASKS)


def build(args: argparse.Namespace, arm: str) -> dict:
    agent_kwargs: dict = {"arm": arm}
    # Turn caps exist only in terminus-2; Codex has no turn option, so its budget is the agent timeout.
    if args.max_turns and args.agent == "terminus-2":
        agent_kwargs["max_turns"] = args.max_turns
    if args.reasoning_effort and args.agent == "codex":
        agent_kwargs["reasoning_effort"] = args.reasoning_effort
    allowed = list(args.allow_host)
    if args.agent in SANDBOX_INFERENCE:
        provider = args.model.split("/", 1)[0]
        if provider not in MODEL_HOSTS:
            raise SystemExit(f"unknown model host for provider {provider!r}; pass --allow-host")
        allowed.insert(0, MODEL_HOSTS[provider])
    mcp_servers: list[dict] = []
    prompt: Path | None = None

    if arm == "a1":
        agent_kwargs["corpus_dir"] = str(args.corpus)  # relative to the repo root (cwd of harbor run)
        prompt = PROMPTS / "arm-a1.md"
    elif arm == "a2":
        allowed.append(host_of(args.retrieval_url))
        if args.agent == "codex":
            mcp_servers.append({
                "name": "corpus-search",
                "transport": "streamable-http",
                "url": args.retrieval_url.rstrip("/") + "/mcp",
                "headers": {
                    "Authorization": "Bearer ${RETRIEVAL_PROXY_TOKEN}",
                    "X-Retrieval-Trial": "${RETRIEVAL_TRIAL_ID}",
                },
            })
            prompt = PROMPTS / "arm-a2-mcp.md"
        else:
            agent_kwargs["retrieval_url"] = args.retrieval_url
            prompt = PROMPTS / "arm-a2-cli.md"
    elif arm == "a3":
        allowed.append(host_of(args.nexus_url))
        mcp_servers.append({
            "name": "nexus",
            "transport": "streamable-http",
            "url": args.nexus_url,
            "headers": {"X-Pinecone-Api-Key": "${PINECONE_API_KEY}"},
        })
        prompt = PROMPTS / "arm-a3.md"
    elif arm == "a4":
        agent_kwargs["memory_dir"] = str(args.memory_dir)
        # Codex loads the folder natively as memories, with no prompt text (as in FrontierMemory).
        prompt = None if args.agent == "codex" else PROMPTS / "arm-a4-files.md"

    agent: dict = {"import_path": AGENT_CLASSES[args.agent], "model_name": args.model, "kwargs": agent_kwargs}
    if mcp_servers:
        agent["mcp_servers"] = mcp_servers
    if allowed:
        agent["extra_allowed_hosts"] = sorted(set(allowed))
    if args.agent_timeout:
        agent["override_timeout_sec"] = args.agent_timeout

    dataset: dict = {"path": args.dataset_path} if args.dataset_path else {"name": args.dataset_name, "version": args.dataset_version}
    names = task_names_for(args.agent, args.dataset_path, args.task_names)
    if names:
        dataset["task_names"] = names

    environment: dict = {"type": args.env, "delete": True}
    if args.memory_mb:
        environment["override_memory_mb"] = args.memory_mb
    if args.storage_mb:
        environment["override_storage_mb"] = args.storage_mb

    config: dict = {
        "jobs_dir": f"jobs/retrieval/{args.agent}",
        "n_attempts": args.n_attempts,
        "n_concurrent_trials": args.n_concurrent,
        "retry": {"max_retries": 2, "include_exceptions": ["EnvironmentStartTimeoutError"]},
        "environment": environment,
        "agents": [agent],
        "datasets": [dataset],
    }
    if args.grading_model:
        config["verifier"] = {"env": {"GRADING_MODEL": args.grading_model}}
    if prompt:
        config["extra_instruction_paths"] = [str(prompt)]
    return config


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--agent", choices=sorted(AGENT_CLASSES), default="codex")
    p.add_argument("--model", default=None, help="default: openai/gpt-6-luna (codex), anthropic/claude-sonnet-5-5 (terminus-2)")
    p.add_argument("--max-turns", type=int, default=30, help="terminus-2 turn budget, identical across arms (0 = default)")
    p.add_argument("--reasoning-effort", default=None, help="codex model_reasoning_effort, identical across arms")
    p.add_argument("--agent-timeout", type=float, default=900, help="agent phase timeout in seconds (0 = task default)")
    p.add_argument("--corpus", default="datasets/frontiermemory/corpus")
    p.add_argument("--memory-dir", default=MEMORY_PLACEHOLDER, help="FrontierMemory memory folder for a4")
    p.add_argument("--retrieval-url", default=RETRIEVAL_PLACEHOLDER)
    p.add_argument("--nexus-url", default=NEXUS_PLACEHOLDER)
    p.add_argument("--allow-host", action="append", default=[])
    p.add_argument("--dataset-path", default="datasets/frontiermemory/tasks", help="local task dir ('' = Hub dataset)")
    p.add_argument("--dataset-name", default="letta-ai/frontier-memory")
    p.add_argument("--dataset-version", default="v1.0")
    p.add_argument("--task-names", nargs="*", default=None)
    p.add_argument("--grading-model", default="openai/gpt-5.6-sol", help="FrontierMemory APEX judge; '' to omit")
    p.add_argument("--n-attempts", type=int, default=3)
    p.add_argument("--n-concurrent", type=int, default=1)
    p.add_argument("--memory-mb", type=int, default=0, help="per-sandbox RAM override (0 = task's own)")
    p.add_argument("--storage-mb", type=int, default=10240, help="per-sandbox disk override; Daytona max is 10 GB (0 = task's own)")
    p.add_argument("--env", default="daytona")
    p.add_argument("--arms", nargs="*", default=None, help="default: every arm the agent supports")
    p.add_argument("--out-dir", type=Path, default=None)
    args = p.parse_args(argv)
    args.model = args.model or DEFAULT_MODELS[args.agent]
    args.dataset_path = args.dataset_path or None

    out_dir = args.out_dir or REPO / "configs" / "retrieval" / args.agent
    out_dir.mkdir(parents=True, exist_ok=True)
    for arm in args.arms or AGENT_ARMS[args.agent]:
        if arm not in AGENT_ARMS[args.agent]:
            print(f"skip {arm} for {args.agent}: unsupported")
            continue
        config = build(args, arm)
        rel_dir = out_dir.relative_to(REPO) if out_dir.is_relative_to(REPO) else out_dir
        header = (
            f"# Retrieval study, arm {arm.upper()} -- agent {args.agent} / {args.model}\n"
            f"# GENERATED by retrieval/make_arm_configs.py; do not edit by hand.\n"
            f"# Run: PYTHONPATH=$PWD uv run --env-file .env python -m harbor.cli.main run -c {rel_dir}/arm-{arm}.yaml\n"
        )
        text = str(config)
        if any(ph in text for ph in (RETRIEVAL_PLACEHOLDER, NEXUS_PLACEHOLDER)) or (
            arm == "a4" and args.memory_dir == MEMORY_PLACEHOLDER
        ):
            header += "# NOTE: contains a placeholder (URL or memory folder); regenerate before running.\n"
        path = out_dir / f"arm-{arm}.yaml"
        path.write_text(header + "\n" + yaml.safe_dump(config, sort_keys=False, width=100))
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
