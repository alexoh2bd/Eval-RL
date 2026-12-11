# Retrieval arms A0–A4: Harbor integration and runbook

Status, 2026-11-12: The harnesses are **Codex** and **terminus-2**; Claude Code was dropped. A0, A1, A2 and A4 are built and tested offline (fake backend, no spend). A3 is config-only, because no Nexus workspace exists yet. Nothing in this document has run against a real LLM, a Daytona sandbox, or a Pinecone index. The commands for doing that are in [Runbook](#runbook). Every run is on **Daytona, one trial at a time**, with a **15-minute agent timeout**.

All source references are to the installed package `.venv/lib/python3.12/site-packages/harbor/` (written `harbor/…` below), version **0.25.0**.

## TL;DR

| Question | Answer |
|---|---|
| How does each harness search natively? | **Codex**: one shell tool. The agent runs `rg`/`grep`/`sed`/`cat` itself; `web_search` is disabled. **terminus-2**: keystrokes into a tmux shell (`grep`/`find`/`cat`); no web tool. So A1 (corpus files + shell) is each harness's native agentic search. |
| MCP | **Codex** has a native MCP client with header support (`capabilities mcp_servers=True, mcp_http_headers=True`, `harbor/agents/installed/codex.py:139-140`). Servers are written into Codex's `config.toml` as `[mcp_servers.<name>]` with `env_http_headers` (`codex.py:1875-1905`). **terminus-2 has no MCP client.** It only appends "MCP Servers: name, transport, url" to the prompt (`terminus_2.py:1804-1812`) and cannot send headers (`trial.py:1792-1797`). For A2 it gets a `search_corpus` CLI instead; it has no A3. |
| Where inference runs | Codex runs **inside the sandbox** and calls the model API from there. terminus-2 runs **on the host** (litellm), so its sandbox needs no egress for the model. This matters for the allowlist (below). |
| Native memory | Codex: `$CODEX_HOME/memories/memory_summary.md` is injected when the `memories` feature is on (FrontierMemory's `MemoryCodex`, vendored). terminus-2: none, so A4 uploads the folder to `/memory` and the prompt points at it. |

| Question | Answer |
|---|---|
| Where are MCP servers declared? | Task: `[[environment.mcp_servers]]` in task.toml (`harbor/models/task/config.py:463`). Job: `agents[].mcp_servers` (`harbor/models/trial/config.py:167`). The trial merges task and agent lists by name and passes them to the agent factory (`harbor/trial/trial.py:1320-1337`). |
| Server schema | `name`, `transport` ∈ {`stdio`, `sse`, `streamable-http`}, `url`, `command`/`args` (stdio), `headers` (HTTP only). A credential header must be written as `${VAR}` (`harbor/models/task/config.py:632-680`). |
| How do header secrets travel? | Each `${VAR}` is resolved from the agent's `extra_env`, then from the host env (`harbor/agents/base.py:394-406`, `harbor/agents/mcp_headers.py:30-70`), into generated `MCP_AUTH_<uuid>_i_j` variables. Codex's `config.toml` references those variable names (`env_http_headers`); the values reach the sandbox only through Codex's exec env. Harbor scrubs resolved secrets from the trial dir afterwards (`harbor/trial/trial.py:1251-1300`). A header key never lands in a file or trajectory, but it **is** in the sandbox env while the agent runs. |
| Network | `agents[].extra_allowed_hosts` is merged into the agent-phase allowlist (`harbor/models/trial/config.py:142`). **An explicit list replaces Harbor's inferred model host** (`harbor/trial/trial.py:305-309`), so Codex configs always list the model host. Daytona enforces hostname allowlists only for single-container sandboxes (`harbor/environments/daytona/environment.py:1000`, `:1114-1120`). All FrontierMemory tasks with a restricted agent phase are single-container; the compose tasks are public. |
| Corpus in the sandbox (A1) | `environment.upload_dir()` (`harbor/environments/base.py:1134`). **Do not use `environment.mounts`**: on Daytona they become self-binds on the VM (`daytona/environment.py:578-590`). |
| Per-arm prompt text | Job-level `extra_instruction_paths` are appended to every task instruction (`harbor/models/job/config.py:444-456`, `harbor/models/task/task.py:221-232`). |
| Sandbox size | `environment.override_memory_mb` / `override_storage_mb` / `override_cpus` (`harbor/models/trial/config.py:226-228`). |

### Decision: run the embedding search server on the host

For A2, `retrieval/mcp_embedding_server.py` runs on the host with `--transport streamable-http`. It is exposed to Daytona via a tunnel, and the sandbox reaches it with a **per-run proxy token** (`RETRIEVAL_PROXY_TOKEN`) that can only call search.

- `PINECONE_API_KEY` stays on the host.
- Tool-call logs are written on the host straight to JSONL.
- The same server serves Codex (MCP over HTTP) and terminus-2 (`search_corpus` CLI → `POST /search`).

For A3 (Nexus), the generated config connects Codex **directly** to the Nexus MCP endpoint with `X-Pinecone-Api-Key: ${PINECONE_API_KEY}`, so that key is in the sandbox env during the run. Mitigations: (1) a separate, revocable key scoped to the Nexus workspace; (2) a `--backend nexus` pass-through on the host server (not built).

## Embedding method (A2)

**Pinecone integrated embedding with `llama-text-embed-v2`, dense only, no reranking.** Chunks are about 400 estimated tokens with 50 overlapping (`retrieval/chunking.py`); the search returns the top k=8.

- Pinecone hosts the model, so there is no embedding key or model in the sandbox, and A2 and A3 (Nexus) use the same vendor's hosted embedding stack. The A2–A3 difference is then the retrieval approach (plain chunk search vs compiled knowledge), not who embeds.
- It accepts 2048-token inputs, so 400-token chunks are well inside the limit.
- Dense-only top-k is the plain "agentic RAG" baseline that Nexus is marketed against. Reranking (`--rerank-model`, already supported by the server) and hybrid search are possible later variants (A2b). They are not in the baseline, so it stays simple.
- Revisit chunk size once the corpus is downloaded: dump chunks (`--dump-chunks`) and check that a typical chunk holds one coherent step of a trajectory.

## What was built

| File | Purpose |
|---|---|
| `retrieval/chunking.py` | Deterministic corpus walk. JSON/JSONL trajectories are flattened to `key.path: value` lines, with bookkeeping keys dropped. Line-packed chunks; chunk ids are content hashes. |
| `retrieval/ingest_pinecone.py` | `--dry-run` prints file/chunk/token counts. A real run creates a serverless integrated-embedding index (`--create-index`) and upserts in batches of 96, skipping ids that already exist. `--prune`, `--dump-chunks`. |
| `retrieval/mcp_embedding_server.py` | `mcp` SDK server with one tool, `search_corpus(query, k=8)`. Backends `pinecone` and `fake`; transports `stdio` and `streamable-http` (bearer token, `POST /search`, `GET /healthz`). |
| `retrieval/search_corpus_cli.py` | Standard-library CLI installed in the sandbox for terminus-2 A2. |
| `retrieval/vendor/frontier_memory/` | FrontierMemory's `MemoryCodex` and memory-format check, copied at commit `9af28c2` (Apache-2.0). Copied because `frontier-memory` pins `harbor==0.24.0`. Only import paths were changed. |
| `retrieval/harbor_agents.py` | `RetrievalCodex` (built on `MemoryCodex`: memories feature on in every arm, web search off) and `RetrievalTerminus2`. The kwarg `arm` selects the arm. Setup uploads the corpus (a1) or memory (terminus-2 a4) read-only, or installs the CLI (terminus-2 a2). Each wrapper checks that only that arm's retrieval MCP server is present. Sets `RETRIEVAL_TRIAL_ID`. |
| `retrieval/prompts/arm-*.md` | Per-arm prompt text; the same first paragraph, differing only in the "Access:" sentence. A0 and Codex A4 have no file. |
| `retrieval/make_arm_configs.py` | Generates `configs/retrieval/<agent>/arm-<arm>.yaml`. It handles per-agent arms, allowed hosts, terminus-2's task list and sandbox caps. |
| `configs/retrieval/codex/arm-a{0..4}.yaml`, `configs/retrieval/terminus-2/arm-a{0,1,2,4}.yaml` | Generated with placeholders `RETRIEVAL-TUNNEL-HOST`, `NEXUS-WORKSPACE-HOST` and `datasets/frontiermemory/memory`. Regenerate before running. |
| `tests/retrieval/` | Offline tests, including building every generated config through Harbor's `AgentFactory` as a trial does. |

### What differs between arms

| | A0 | A1 | A2 | A3 (Codex only) | A4 |
|---|---|---|---|---|---|
| `kwargs` | `arm: a0` | + `corpus_dir` | Codex: MCP server `corpus-search`. terminus-2: + `retrieval_url` (CLI) | MCP server `nexus` | + `memory_dir` |
| prompt file | none | `arm-a1.md` | `arm-a2-mcp.md` / `arm-a2-cli.md` | `arm-a3.md` | Codex: none (native memory). terminus-2: `arm-a4-files.md` |
| allowed hosts, Codex | model host | model host | + tunnel host | + Nexus host | model host |
| allowed hosts, terminus-2 | none | none | tunnel host | n/a | none |

Shared within each harness: model, dataset and task list, attempts (3), environment and sandbox caps, grading model.
- **terminus-2**: `max_turns: 30`.
- **Both**: `override_timeout_sec: 900` (15 min agent timeout; `--agent-timeout`).
- **Codex**: version `0.160.1` (FrontierMemory's pin, via `MemoryCodex`). Codex has no turn cap, so the timeout is its only budget. Pass `--reasoning-effort` to pin one effort level across arms.

### Tool names (for `metrics --retrieval-tool-regex`)

- Codex A2: `mcp__corpus-search__search_corpus`. Codex A3: `mcp__nexus__{list_contexts,query_context,get_query}`. These are the names the vendored `codex_events_atif` writes into `trajectory.json`.
- Suggested regex: `^mcp__(corpus-search|nexus)__`. Keep it anchored, because FrontierMemory tasks add `mcp__world__*`, `mcp__company__*`, `mcp__csm__*`, `mcp__teams__*` in every arm.
- terminus-2 A2: the shell command `search_corpus …`. A1: shell commands touching `/corpus`. Codex shell calls appear as `exec_command`.

### Tool-call log format (agreed with `metrics/`)

JSONL, written to `$RETRIEVAL_LOG_PATH` on the host, one object per call:

```json
{"ts": "2026-11-11T18:02:03.123+00:00", "arm": "a2", "tool": "search_corpus", "backend": "pinecone",
 "query": "...", "k": 8, "latency_ms": 212.4, "n_results": 8, "result_ids": ["..."],
 "backend_usage": {"read_units": 1, "embed_total_tokens": 9, "rerank_units": null},
 "trial_id": "cattrs-compositional-changelog__AbC123", "transport": "streamable-http", "error": null}
```

- `trial_id` is the Harbor trial dir name, sent as header `X-Retrieval-Trial` (Codex MCP config, terminus CLI config).
- `latency_ms` covers the backend call only. Tunnel round-trips are not included, so use trajectory tool-call spans for end-to-end time.
- **A3 is not covered by this log**, because Codex talks to Nexus directly. Compute A3 latency from the trajectory, from `query_context` until the completed `get_query`, and parse Nexus `usage` from the `get_query` results.

## FrontierMemory specifics

Local tasks: `datasets/frontiermemory/tasks/` (15 tasks).

| Tasks | Sandbox | Task MCP sidecar | Agent-phase network | Requested RAM / disk |
|---|---|---|---|---|
| 3× apex-* | compose | `world`/`company` | public | 8 GiB / 20 GiB |
| 3× automationbench-*, 2× enterpriseops-* | compose | `world`/`csm`/`teams` | public | 4 GiB / default |
| awilix ×2, cattrs, cookie-store, customer-delivery | single | none | **no-network** → only `extra_allowed_hosts` | 8 GiB / 20 GiB |
| build-word2vec-pipeline, dapt-intrusion-detection | single | none | see task.toml | 4 GiB / 10 GiB, 2 GiB / 10 GiB |

### The task tools (MCP sidecars) in the 8 tool tasks

These are the task's own tools, present in every arm. They are not retrieval tools. Codex calls them as `mcp__<server>__<tool>`; terminus-2 can't call them.

| Tasks | MCP server | Tools | Source |
|---|---|---|---|
| automationbench-marketing-content-gap-analysis, -sales-chatgpt-proposal-customization, -sales-partnership-contract | `company` (`http://company:8000/mcp`) | `api_search(query, top_k=5)`: find simulated SaaS API endpoints. `api_fetch(...)`: call one (capped at 400 calls). `base64_encode`. Services per task: gmail, google_drive, google_sheets, slack / chatgpt, gmail, google_drive, google_sheets, linkedin, salesforce / calendly, chatgpt, docusign, gmail, salesforce, slack | `environment/automationbench-server/server.py:167-225`, `task.json` |
| apex-brightpath-market-share, apex-brightpath-seat-surplus, apex-eurogrid-curtailment | `world` (`http://world:8000/mcp`) | An aggregate of 9 app servers: calendar, chat, code_execution, sheets, filesystem, mail, pdf, slides, docs. Per-tool names live in the prebuilt image, not in the task files. | `environment/world/mcp_config.json`; image `public.ecr.aws/k4t1e3r5/harbor-hub@sha256:7918eec7…` |
| enterpriseops-csm-26d1b04a | `csm` (`http://csm:8000/mcp`) | Every tool of the upstream `sn-csm-server` (simulated ServiceNow customer-service management: locations, installed products, entitlements, …), proxied by a gateway with a 200-call cap. No tools hidden. Names live in the upstream image. | `environment/csm/gateway.py`, `gym.json` |
| enterpriseops-teams-2725d17f | `teams` (`http://teams:8000/mcp`) | Every tool of the upstream `gym-teams-mcp` (simulated Microsoft Teams), same gateway and cap. Names live in the upstream image. | `environment/teams/gateway.py`, `gym.json` |

Exact tool names for APEX and EnterpriseOps need the images running (build or pull the sidecar, then `tools/list`), or the first smoke-run trajectory (Codex logs every tool call).

Consequences:

- **Codex runs all 15 tasks. terminus-2 runs only the 7 tasks without MCP sidecars**, because it can't call the task's own tools. The generator sets that task list automatically (`MCP_TOOL_TASKS`). Compare harnesses only on those 7 tasks.
- **Daytona quota** (10 vCPU / 10 GiB / 30 GiB total, **10 GB disk per sandbox**): trials run **one at a time** (`n_concurrent_trials: 1`), so every task gets its own CPU/RAM ask (largest: 2 vCPU / 8 GiB). Disk is capped with `override_storage_mb: 10240` because Daytona rejects the 20 GiB ask of 8 tasks at sandbox creation (`DaytonaBadRequestError: Disk request 20GB exceeds maximum allowed per sandbox (10GB)`). Image builds on Daytona can take ~9 min (build-word2vec: 555 s), close to the 600 s environment-start timeout. A sandbox that fails to delete would still block the next one, so check Daytona if a run stalls at environment start.
- **Time cost of running one at a time**: about 15 tasks × 3 attempts × up to 15 min ≈ 11 h of agent time per Codex arm, worst case (plus setup and verification), so 4 Codex arms is up to roughly 2 days. Run the smoke test first, and consider 1 attempt per arm for a first pass.
- The APEX verifiers need `GRADING_MODEL=openai/gpt-5.6-sol` (set in `verifier.env`) and `OPENAI_API_KEY` (from `.env`).
- The corpus is gated and **not downloaded yet** (`datasets/frontiermemory/README.md`).

## Runbook

Nothing below has been run. Each step is marked FREE or $ (spends money).

```bash
cd /Users/alexoh/Developer/evalLab

# 0. FREE: tests
uv run pytest tests -q

# 1. Corpus: blocked on HF gate approval (see datasets/frontiermemory/README.md)
cd datasets/frontiermemory && _venv/bin/frontier-memory fetch-corpus --out corpus && cd -

# 2. FREE: chunk stats and token estimate for the real corpus
uv run python -m retrieval.ingest_pinecone --corpus datasets/frontiermemory/corpus \
    --namespace fm-joint674-c400-o50 --dry-run --dump-chunks jobs/retrieval/chunks-fm-c400-o50.jsonl

# 3. $: create the index and ingest (embedding tokens ≈ tokens_est_total from step 2)
uv run --env-file .env python -m retrieval.ingest_pinecone --corpus datasets/frontiermemory/corpus \
    --index evallab-retrieval --namespace fm-joint674-c400-o50 --create-index

# 4. $ (Pinecone read units only): run the search server on the host
export RETRIEVAL_PROXY_TOKEN=$(openssl rand -hex 24)        # per run; harbor's env needs it too
RETRIEVAL_LOG_PATH=jobs/retrieval/tool-calls/a2-$(date +%Y%m%d).jsonl \
  uv run --env-file .env python -m retrieval.mcp_embedding_server --backend pinecone \
    --index evallab-retrieval --namespace fm-joint674-c400-o50 --arm a2 \
    --transport streamable-http --port 8765

# 5. FREE: expose it to Daytona (any HTTPS tunnel works)
cloudflared tunnel --url http://127.0.0.1:8765        # prints https://<random>.trycloudflare.com

# 6. FREE: regenerate configs with the real URLs / memory folder
for agent in codex terminus-2; do
  uv run python -m retrieval.make_arm_configs --agent $agent \
      --retrieval-url https://<random>.trycloudflare.com [--nexus-url https://<workspace-host>/mcp] \
      [--memory-dir <memory folder>] [--reasoning-effort medium]   # defaults: 1 at a time, 900 s timeout
done

# 7. $$: smoke test, 1 task x 1 attempt per arm. Start with a no-network task (cattrs) to test the
#    allowlist, then a compose task (automationbench-*) for Codex.
for arm in a0 a1 a2; do
  PYTHONPATH=$PWD uv run --env-file .env python -m harbor.cli.main run -c configs/retrieval/codex/arm-$arm.yaml \
      -k 1 -i cattrs-compositional-changelog --job-name smoke-$arm
done
#    Check: the trajectory has mcp__corpus-search__search_corpus calls, and the tool-call JSONL has rows
#    whose trial_id matches the trial dir name.

# 8. $$$: full runs, 3 attempts per arm (Codex: 15 tasks; terminus-2: 7 tasks)
for arm in a0 a1 a2 a4; do
  PYTHONPATH=$PWD uv run --env-file .env python -m harbor.cli.main run -c configs/retrieval/codex/arm-$arm.yaml
done
```

`PYTHONPATH=$PWD` is required because Harbor imports `retrieval.harbor_agents` via `import_path`.

**Use `python -m harbor.cli.main`, not `harbor`, until the venv is fixed.** `.venv/bin/harbor` has a stale shebang (`~/Downloads/evalLab`), so `harbor` runs a different 0.22.0 install. `uv sync --reinstall-package harbor` should fix it.

## Open issues

1. **The corpus is not downloaded** (HF gate).
2. **Nexus (A3)**: no workspace. Direct config puts the key in the sandbox env; `--backend nexus` host proxy not built.
3. **Daytona allowlist** is untested for a no-network task reaching a `*.trycloudflare.com` host and `api.openai.com`.
4. **15-minute timeout** is a starting point. Check how many trials hit `AgentTimeoutError` in the smoke run before the full run; a timeout counts as a fail in `metrics/`.
5. **Codex budget**: no turn cap. Budgets differ between harnesses (terminus-2: 30 turns + 15 min; Codex: 15 min), so compare arms within a harness, not across harnesses.
6. **A4 needs a memory folder.** Generate it with FrontierMemory's `generate-memory` (up to a 6 h sandbox) or use a published one.
7. **Proxy token in the sandbox** (terminus-2 CLI config, Codex exec env). It only grants search; rotate it per run.
