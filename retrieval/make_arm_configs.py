"""Generate one Harbor job config per retrieval arm from a single set of settings.

All arms share agent, model, turn budget, dataset, attempts and environment;
they differ only in ``kwargs.arm`` (plus the corpus upload for a1), the MCP
server (a2/a3), the arm's prompt file and the extra allowed host. Re-run this
instead of hand-editing the YAMLs so the arms cannot drift apart.

    uv run python -m retrieval.make_arm_configs \\
        --agent claude-code --model anthropic/claude-opus-5-5 \\
        --corpus datasets/frontiermemory/corpus \\
        --retrieval-url https://<tunnel-host> [--nexus-url https://<workspace-host>/mcp]

Writes ``configs/retrieval/<agent>/arm-{a0,a1,a2,a3}.yaml`` (a3 only for claude-code).
"""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import urlparse

import yaml

REPO = Path(__file__).resolve().parents[1]
PROMPTS = Path("retrieval/prompts")
AGENT_CLASSES = {
    "claude-code": "retrieval.harbor_agents:RetrievalClaudeCode",
    "terminus-2": "retrieval.harbor_agents:RetrievalTerminus2",
}
RETRIEVAL_PLACEHOLDER = "https://RETRIEVAL-TUNNEL-HOST"
NEXUS_PLACEHOLDER = "https://NEXUS-WORKSPACE-HOST/mcp"
MODEL_HOSTS = {"anthropic": "api.anthropic.com", "openai": "api.openai.com"}


def host_of(url: str) -> str:
    return urlparse(url).hostname or url


def build(args: argparse.Namespace, arm: str) -> dict:
    agent_kwargs: dict = {"arm": arm, **({"max_turns": args.max_turns} if args.max_turns else {})}
    if args.agent_version and args.agent == "claude-code":
        agent_kwargs["version"] = args.agent_version
    allowed = list(args.allow_host)
    provider = args.model.split("/", 1)[0]
    if provider in MODEL_HOSTS:
        allowed.insert(0, MODEL_HOSTS[provider])
    mcp_servers: list[dict] = []
    prompt: Path | None = None

    if arm == "a1":
        agent_kwargs["corpus_dir"] = str(args.corpus)  # relative to the repo root (cwd of harbor run)
        prompt = PROMPTS / "arm-a1.md"
    elif arm == "a2":
        allowed.append(host_of(args.retrieval_url))
        if args.agent == "claude-code":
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

    agent: dict = {"import_path": AGENT_CLASSES[args.agent], "model_name": args.model, "kwargs": agent_kwargs}
    if mcp_servers:
        agent["mcp_servers"] = mcp_servers
    if allowed:
        agent["extra_allowed_hosts"] = sorted(set(allowed))
    if args.agent_timeout:
        agent["override_timeout_sec"] = args.agent_timeout

    dataset: dict = {"path": args.dataset_path} if args.dataset_path else {"name": args.dataset_name, "version": args.dataset_version}
    if args.task_names:
        dataset["task_names"] = args.task_names

    config: dict = {
        "job_name": None,  # filled below
        "jobs_dir": f"jobs/retrieval/{args.agent}",
        "n_attempts": args.n_attempts,
        "n_concurrent_trials": args.n_concurrent,
        "retry": {"max_retries": 2, "include_exceptions": ["EnvironmentStartTimeoutError"]},
        "environment": {"type": args.env, "delete": True},
        "agents": [agent],
        "datasets": [dataset],
    }
    if args.grading_model:
        config["verifier"] = {"env": {"GRADING_MODEL": args.grading_model}}
    if prompt:
        config["extra_instruction_paths"] = [str(prompt)]
    config.pop("job_name")
    return config


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--agent", choices=sorted(AGENT_CLASSES), default="claude-code")
    p.add_argument("--model", default="anthropic/claude-opus-5-5")
    p.add_argument("--agent-version", default="2.1.284", help="claude-code CLI version (FrontierMemory pins 2.1.284)")
    p.add_argument("--max-turns", type=int, default=30, help="turn budget, identical across arms (0 = agent default)")
    p.add_argument("--agent-timeout", type=float, default=None)
    p.add_argument("--corpus", default="datasets/frontiermemory/corpus")
    p.add_argument("--retrieval-url", default=RETRIEVAL_PLACEHOLDER)
    p.add_argument("--nexus-url", default=NEXUS_PLACEHOLDER)
    p.add_argument("--allow-host", action="append", default=[])
    p.add_argument("--dataset-path", default=None, help="local task dir (default: Hub dataset)")
    p.add_argument("--dataset-name", default="letta-ai/frontier-memory")
    p.add_argument("--dataset-version", default="v1.0")
    p.add_argument("--task-names", nargs="*", default=None)
    p.add_argument("--grading-model", default="openai/gpt-5.6-sol", help="FrontierMemory APEX judge; '' to omit")
    p.add_argument("--n-attempts", type=int, default=3)
    p.add_argument("--n-concurrent", type=int, default=2)
    p.add_argument("--env", default="daytona")
    p.add_argument("--arms", nargs="*", default=["a0", "a1", "a2", "a3"])
    p.add_argument("--out-dir", type=Path, default=None)
    args = p.parse_args(argv)

    out_dir = args.out_dir or REPO / "configs" / "retrieval" / args.agent
    out_dir.mkdir(parents=True, exist_ok=True)
    for arm in args.arms:
        if arm == "a3" and args.agent != "claude-code":
            print(f"skip a3 for {args.agent}: no native MCP client")
            continue
        config = build(args, arm)
        header = (
            f"# Retrieval study, arm {arm.upper()} -- agent {args.agent} / {args.model}\n"
            f"# GENERATED by retrieval/make_arm_configs.py; do not edit by hand.\n"
            f"# Run: PYTHONPATH=$PWD uv run --env-file .env python -m harbor.cli.main run -c {out_dir.relative_to(REPO) if out_dir.is_relative_to(REPO) else out_dir}/arm-{arm}.yaml\n"
        )
        if RETRIEVAL_PLACEHOLDER in str(config) or NEXUS_PLACEHOLDER in str(config):
            header += "# NOTE: contains a placeholder URL; regenerate with --retrieval-url / --nexus-url before running.\n"
        path = out_dir / f"arm-{arm}.yaml"
        path.write_text(header + "\n" + yaml.safe_dump(config, sort_keys=False, width=100))
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
