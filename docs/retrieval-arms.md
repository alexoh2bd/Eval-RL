# Retrieval arms A0–A3: Harbor integration and runbook

Status, 2026-11-11: A0, A1 and A2 are built and tested offline (fake backend, no spend). A3 is config-only, because no Nexus workspace exists yet. Nothing in this document has run against a real LLM, a Daytona sandbox, or a Pinecone index. The commands for doing that are in [Runbook](#runbook).

All source references are to the installed package `.venv/lib/python3.12/site-packages/harbor/` (written `harbor/…` below). The installed version is **0.25.0** (`pyproject.toml` pins `harbor>=0.25.0`), not 0.22. Note that `datasets/frontiermemory/README.md` says 0.22, which is out of date.

## TL;DR: is it feasible?

Yes, with **claude-code** as the task agent. Harbor has first-class MCP support, but only agents with a native MCP client actually get the tools.

| Question | Answer |
|---|---|
| Where are MCP servers declared? | Task: `[[environment.mcp_servers]]` in task.toml (`harbor/models/task/config.py:463`). Job: `agents[].mcp_servers` (`harbor/models/trial/config.py:167`), or the CLI `--mcp-config` (`harbor/cli/jobs.py:771-775`, `harbor/cli/utils.py:182-227`). The trial merges task and agent lists by name, with the agent's entry winning (`harbor/trial/trial.py:1321-1325`, `harbor/models/task/config.py:683-690`). |
| Server schema | `name`, `transport` ∈ {`stdio`, `sse`, `streamable-http`} (`http` is an alias), `url`, `command`/`args` (stdio), `headers` (HTTP only). A credential header must be written as `${VAR}` and never as a literal (`harbor/models/task/config.py:632-680`). |
| claude-code | Native client. `capabilities mcp_servers=True, mcp_http_headers=True` (`harbor/agents/installed/claude_code.py:131-132`). It writes the servers into `$CLAUDE_CONFIG_DIR/.claude.json` as user-scoped, so no trust prompt appears (`claude_code.py:1920-1953`). Tools appear as `mcp__<server>__<tool>`. |
| terminus-2 | **No MCP client.** It declares `mcp_servers=True` (`harbor/agents/terminus_2/terminus_2.py:217`) but only appends "MCP Servers: name, transport, url" to the prompt (`terminus_2.py:1804-1812`). It cannot forward headers (`mcp_http_headers` is not set, and the trial rejects header-bearing servers for it: `harbor/trial/trial.py:1792-1797`). For A2 we install a `search_corpus` CLI in the sandbox instead (see below). terminus-2 is **not usable on FrontierMemory**: 7 of the 15 tasks expose their task tools as MCP sidecars (see [FrontierMemory specifics](#frontiermemory-specifics)). |
| Where does the MCP server process run? | **stdio**: inside the task sandbox, because the agent CLI spawns it there. **HTTP**: anywhere the sandbox can reach. Harbor has no host-side MCP proxy or tunnel. Its `bridges/` module is ACP-only. |
| How do header secrets travel? | At trial start, each `${VAR}` in a header is resolved from the agent's `extra_env` and then from the host `os.environ` (`harbor/agents/base.py:378-405`, `harbor/agents/mcp_headers.py:30-70`). The values are stored under generated `MCP_AUTH_<uuid>_i_j` variables. `.claude.json` references those variables, and their values reach the sandbox **only through the claude process's exec env** (`claude_code.py:2046`, `:2110`). After the trial, Harbor scrubs the resolved secrets from every text file in the trial dir (`harbor/trial/trial.py:1251-1300`). The consequence is that a header key never lands in a config file or a saved trajectory, but it **is** present in the sandbox env, so the agent could read it with `env`. |
| Network | `agents[].extra_allowed_hosts` (CLI: `--allow-agent-host`) is merged into the allowlist for the agent phase only (`harbor/models/trial/config.py:142`). Daytona enforces hostname allowlists only for single-container sandboxes. In compose/DinD mode (any task with `environment/docker-compose.yaml`) the allowlist is unsupported (`harbor/environments/daytona/environment.py:1000`, `:1114-1120`). |
| Putting the corpus in the sandbox (A1) | `environment.upload_dir()` (`harbor/environments/base.py:1134`; Daytona: `environment.py:402`, `:1879`). **Do not use `environment.mounts`** (`harbor/models/trial/config.py:236`). On Daytona, bind mounts are rewritten to *self-binds* on the VM (`environment.py:578-590`), so host data never arrives. |
| Per-arm prompt text | Job-level `extra_instruction_paths` / `extra_instructions` are appended to every task instruction as `instruction + "\n\n" + extra` (`harbor/models/job/config.py:444-456`, `harbor/models/task/task.py:221-232`). |

### Decision: run the retrieval server on the host, not in the sandbox

For A2, `retrieval/mcp_embedding_server.py` runs on the host (agent side) with `--transport streamable-http`. It is exposed to Daytona via a tunnel, and the sandbox reaches it with a **per-run proxy token** (`RETRIEVAL_PROXY_TOKEN`) that can only call search.

- `PINECONE_API_KEY` stays on the host. It never enters the sandbox, the trajectories, or `.claude.json`.
- Tool-call logs are written on the host straight to JSONL, so nothing has to be downloaded from the sandbox.
- The same server can serve both claude-code (native MCP over HTTP) and terminus-2 (the `search_corpus` CLI → `POST /search`).
- Alternative considered: a stdio server inside the sandbox. It would need Python, `mcp` and `pinecone` installed in every task image, plus network to `*.pinecone.io`, and the Pinecone key would sit in the sandbox env. Rejected.

For A3 (Nexus), the generated config connects claude-code **directly** to the Nexus MCP endpoint with `X-Pinecone-Api-Key: ${PINECONE_API_KEY}`. Per the header-flow row above, that key is scrubbed from saved output but **is visible in the sandbox env**. Mitigations, in order of preference:

1. Use a separate Pinecone project or API key scoped to the Nexus workspace (read-only if Nexus supports scoped keys), and revoke it after the study.
2. Proxy Nexus through the host server, adding a `--backend nexus` that forwards `list_contexts`/`query_context`/`get_query`. Not built yet: see [Open issues](#open-issues).

## What was built

| File | Purpose |
|---|---|
| `retrieval/chunking.py` | Deterministic corpus walk (sorted, skips `SHA256SUMS`/dotfiles). JSON/JSONL trajectories are flattened to `key.path: value` lines, and bookkeeping keys are dropped (uuid, timestamps, thinking `signature`, …). Line-packed chunks use `chunk_tokens`/`overlap_tokens`, measured as estimated tokens of 4 chars each. Chunk id = `sha256(source)[:12]-<ordinal>-sha256(text)[:16]`. |
| `retrieval/ingest_pinecone.py` | `--dry-run` prints file/chunk/token counts and a chunk-set digest. A real run creates the index if `--create-index` is passed: a serverless **integrated-embedding** index, `llama-text-embed-v2`, `field_map text→chunk_text`. It then upserts with `upsert_records` in batches of 96, skipping ids that already exist (fetch first). It writes `retrieval/manifests/<index>__<namespace>.json`, and `--prune` deletes ids that are no longer produced. `--dump-chunks` writes the chunks as JSONL for the fake backend. |
| `retrieval/mcp_embedding_server.py` | Official `mcp` SDK (v2.3, `MCPServer`). Exposes one tool, `search_corpus(query: str, k: int = 8)`, with k clamped to 1..20. Backends: `pinecone` (`index.search(inputs={"text": q})`, reporting usage `read_units`/`embed_total_tokens`/`rerank_units`) and `fake` (offline lexical TF-IDF over the same chunks). Transports: `stdio` and `streamable-http`. The HTTP transport requires a bearer token and adds `POST /search` and `GET /healthz`. |
| `retrieval/search_corpus_cli.py` | Stdlib-only CLI installed in the sandbox for terminus-2 (`search_corpus "query" -k 8`). |
| `retrieval/harbor_agents.py` | `RetrievalClaudeCode` and `RetrievalTerminus2`. The kwarg `arm` ∈ {a0, a1, a2, a3} selects the arm. In agent **setup** (so it does not count toward agent execution time), a1 uploads `corpus_dir` to `/corpus` with read-only permissions, and terminus-2 a2 installs the CLI. Each wrapper validates that only the right retrieval MCP server is present: task MCP servers are allowed in all arms. It sets `RETRIEVAL_TRIAL_ID` = trial dir name. claude-code gets web search/fetch disabled by default, as FrontierMemory does. |
| `retrieval/prompts/arm-*.md` | Per-arm text appended via `extra_instruction_paths`. All arm files share the same first paragraph and differ only in the final "Access:" sentence. A0 has no file. |
| `retrieval/make_arm_configs.py` | Generates `configs/retrieval/<agent>/arm-{a0..a3}.yaml` from one set of settings, so the arms cannot drift apart. |
| `configs/retrieval/claude-code/arm-a{0,1,2,3}.yaml`, `configs/retrieval/terminus-2/arm-a{0,1,2}.yaml` | Generated with placeholders `RETRIEVAL-TUNNEL-HOST` and `NEXUS-WORKSPACE-HOST`. Regenerate before running. |
| `tests/retrieval/` | 18 tests, all passing (`uv run pytest tests/retrieval`). |

What differs between arms, and nothing else:

| | A0 | A1 | A2 (claude-code) | A2 (terminus-2) | A3 |
|---|---|---|---|---|---|
| `kwargs.arm` | a0 | a1 (+ `corpus_dir`) | a2 | a2 (+ `retrieval_url`) | a3 |
| retrieval MCP server | none | none | `corpus-search` (HTTP) | none (CLI shim) | `nexus` (HTTP) |
| prompt file | none | `arm-a1.md` | `arm-a2-mcp.md` | `arm-a2-cli.md` | `arm-a3.md` |
| extra allowed host | none | none | tunnel host | tunnel host | Nexus host |

Everything else is shared: agent, model, `max_turns` (30), claude-code version (`2.1.284`, FrontierMemory's pin), dataset, attempts (3), environment, and grading model.

### Tool names (for `metrics --retrieval-tool-regex`)

- A2, claude-code: `mcp__corpus-search__search_corpus`
- A3, claude-code: `mcp__nexus__list_contexts`, `mcp__nexus__query_context`, `mcp__nexus__get_query`
- A2, terminus-2: shell command `search_corpus …` inside a keystrokes action
- A1: shell commands touching `/corpus` (`grep|rg|find|cat|head|tail|ls … /corpus`)
- Suggested regex for claude-code: `^mcp__(corpus-search|nexus)__`. Keep it anchored, because FrontierMemory tasks add their own MCP tools (`mcp__world__*`, `mcp__company__*`, `mcp__csm__*`, `mcp__teams__*`) in every arm.

### Tool-call log format (agreed with `metrics/`)

JSONL, written to `$RETRIEVAL_LOG_PATH` on the host, one object per call:

```json
{"ts": "2026-11-11T18:02:03.123+00:00", "arm": "a2", "tool": "search_corpus", "backend": "pinecone",
 "query": "...", "k": 8, "latency_ms": 212.4, "n_results": 8, "result_ids": ["..."],
 "backend_usage": {"read_units": 1, "embed_total_tokens": 9, "rerank_units": null},
 "trial_id": "cattrs-compositional-changelog__AbC123", "transport": "streamable-http", "error": null}
```

- `trial_id` is the Harbor trial dir name. The wrapper sets `RETRIEVAL_TRIAL_ID` in the agent env, and the MCP config sends it as header `X-Retrieval-Trial: ${RETRIEVAL_TRIAL_ID}`. The terminus CLI sends the same header from its config. In stdio mode it is read from `$RETRIEVAL_TRIAL_ID`. Joins therefore do not depend on timestamps, even with concurrent trials.
- `latency_ms` covers the whole backend call: the server-side query embedding plus the search. The agent also waits for network and tunnel round-trips. For true end-to-end time, use the tool-call timestamps in the claude-code trajectory.
- `backend_usage` is Pinecone's per-call usage. The fake backend reports `{"simulated": true}`. A failed search is logged with `error` set and `n_results: 0`, and is then returned to the agent as a tool error.
- **A3 is not covered by this log**, because claude-code talks to Nexus directly. Per the metrics request, A3 latency must be end-to-end *including the `get_query` polling loop*. Metrics should therefore compute it from the trajectory: for each `query_context` call, take the span from that call's start until the `get_query` result that returns the completed answer for the same query id. Nexus `usage` must be parsed from the `get_query` result payload. If we build the Nexus proxy backend (open issue 2), it will log one record per logical query, with polling included in `latency_ms`.

## FrontierMemory specifics

Local tasks: `datasets/frontiermemory/tasks/` (15 tasks, checksummed against `_repo/tasks.json`). They parse with harbor 0.25, and the extra arm instructions append correctly.

| Tasks | Sandbox | Task MCP sidecar | Agent-phase network |
|---|---|---|---|
| 3× apex-*, 3× automationbench-*, 2× enterpriseops-* | compose (DinD on Daytona) | `world` / `company` / `csm` / `teams` at `http://<svc>:8000/mcp` | public (no allowlist possible in compose mode) |
| awilix ×2, cattrs, cookie-store, customer-delivery | single container | none | **no-network** → only `extra_allowed_hosts` are reachable |
| build-word2vec-pipeline, dapt-intrusion-detection | single container | none | public |

Consequences:

- **claude-code only.** terminus-2 cannot call the task sidecar tools, so it would fail the 8 MCP tasks regardless of arm. The terminus-2 configs exist for corpora and tasks outside FrontierMemory (for example the TB subset).
- On the 5 no-network tasks, A2 and A3 depend on Daytona's hostname allowlist admitting `api.anthropic.com` plus the tunnel or Nexus host. FrontierMemory itself recommends Modal for network-restricted tasks, and says Docker can break DNS. **Smoke-test one no-network task per arm before the full run.**
- The APEX verifiers need `GRADING_MODEL=openai/gpt-5.6-sol` and `OPENAI_API_KEY`. The configs set the former via `verifier.env`. The latter comes from `.env`.
- The corpus is gated (HF terms: evaluation only, no republishing outside a gated repo) and **not downloaded yet** (`datasets/frontiermemory/README.md`). Uploading it into a private Pinecone index for evaluation looks consistent with those terms, but confirm. A1 uploads it into ephemeral sandboxes, which FrontierMemory's own memory task also does (`/evidence/inputs/`).
- Comparability: FrontierMemory's official task agent is `MemoryClaudeCode` with memory seeded into `~/.claude/projects/<cwd>/memory`. Our arms provide raw-corpus access instead. That is the planned A4 (official Letta memory folder), which can run through `frontier_memory.agents.claude_code:MemoryClaudeCode` with the same model, version and `max_turns`.

## Runbook

Nothing below has been run. Each step is marked FREE or $ (spends money).

```bash
cd /Users/alexoh/Developer/evalLab

# 0. FREE: tests, plus read-only Pinecone connectivity (ran 2026-11-11: OK, 0 indexes in the project)
uv run pytest tests/retrieval -q

# 1. Corpus: blocked on HF gate approval (see datasets/frontiermemory/README.md)
cd datasets/frontiermemory && _venv/bin/frontier-memory fetch-corpus --out corpus && cd -

# 2. FREE: chunk stats and token estimate for the real corpus
uv run python -m retrieval.ingest_pinecone --corpus datasets/frontiermemory/corpus \
    --namespace fm-joint674-c400-o50 --dry-run --dump-chunks jobs/retrieval/chunks-fm-c400-o50.jsonl

# 3. $: create the index and ingest (embed tokens ≈ tokens_est_total from step 2, plus write units)
uv run --env-file .env python -m retrieval.ingest_pinecone --corpus datasets/frontiermemory/corpus \
    --index evallab-retrieval --namespace fm-joint674-c400-o50 --create-index
#    Re-running is idempotent: it skips existing ids. Use --prune after changing chunk settings in the same namespace.

# 4. FREE: dry-run the whole A2 path on the host with the fake backend over the same chunks
export RETRIEVAL_PROXY_TOKEN=$(openssl rand -hex 24)        # per run; also needed by harbor's env
RETRIEVAL_LOG_PATH=jobs/retrieval/tool-calls/a2-fake.jsonl \
  uv run python -m retrieval.mcp_embedding_server --backend fake \
    --chunks-jsonl jobs/retrieval/chunks-fm-c400-o50.jsonl --arm a2 --transport streamable-http --port 8765 &
curl -s localhost:8765/healthz
curl -s -X POST localhost:8765/search -H "Authorization: Bearer $RETRIEVAL_PROXY_TOKEN" \
     -H 'Content-Type: application/json' -d '{"query":"changelog conventions","k":3}'

# 5. $ (Pinecone read units only): the real backend on the host
RETRIEVAL_LOG_PATH=jobs/retrieval/tool-calls/a2-$(date +%Y%m%d).jsonl \
  uv run --env-file .env python -m retrieval.mcp_embedding_server --backend pinecone \
    --index evallab-retrieval --namespace fm-joint674-c400-o50 --arm a2 \
    --transport streamable-http --port 8765

# 6. FREE: expose it to Daytona (any HTTPS tunnel works; cloudflared quick tunnel shown)
cloudflared tunnel --url http://127.0.0.1:8765        # prints https://<random>.trycloudflare.com

# 7. FREE: regenerate configs with the real URLs (A3: once a Nexus workspace exists)
uv run python -m retrieval.make_arm_configs --agent claude-code --dataset-path datasets/frontiermemory/tasks \
    --retrieval-url https://<random>.trycloudflare.com [--nexus-url https://<workspace-host>/mcp]

# 8. $$: smoke test, 1 task x 1 attempt per arm. Pick a no-network task to exercise the allowlist,
#    then an MCP-sidecar task. RETRIEVAL_PROXY_TOKEN must be in harbor's env (export it, or put it in .env).
for arm in a0 a1 a2; do
  PYTHONPATH=$PWD uv run --env-file .env python -m harbor.cli.main run -c configs/retrieval/claude-code/arm-$arm.yaml \
      -k 1 -i cattrs-compositional-changelog --job-name smoke-$arm
done
#    Check: jobs/retrieval/claude-code/smoke-a2/*/agent/ trajectory has mcp__corpus-search__search_corpus calls,
#    and the tool-call JSONL has rows whose trial_id matches the trial dir name.

# 9. $$$: full run, 15 tasks x 3 attempts per arm
for arm in a0 a1 a2; do
  PYTHONPATH=$PWD uv run --env-file .env python -m harbor.cli.main run -c configs/retrieval/claude-code/arm-$arm.yaml
done
```

`PYTHONPATH=$PWD` is required because Harbor imports `retrieval.harbor_agents` via `import_path`, and the project is not installed as a package. The flags are `-k/--n-attempts`, `-i/--include-task-name` and `--job-name` (`harbor/cli/jobs.py:464`, `:485`, `:1244`).

**Use `python -m harbor.cli.main`, not `harbor`.** `.venv/bin/harbor` has a stale shebang (`#!/Users/alexoh/Downloads/evalLab/.venv/bin/python3`; the venv was moved), and `uv run harbor --version` printed **0.22.0**, meaning a different harbor ran (`~/.local/bin/harbor` is on PATH). The venv's package is 0.25.0. `uv sync --reinstall-package harbor` should rewrite the script. This also affects the existing `configs/tb16` instructions.

## Open issues

1. **The corpus is not downloaded** (HF gate). Every count and estimate above for the real corpus is pending. The smoke corpus (`_repo/smoke/corpus`, 1 Claude Code JSONL) chunks into 5 chunks / ~1.7k estimated tokens.
2. **Nexus (A3)** has no workspace. In the direct config, the key is visible in the sandbox env, and the server-side JSONL does not log the calls. Options: (a) accept this with a scoped, revocable key and compute A3 cost and latency from trajectories, or (b) add `--backend nexus` to the host server as a pass-through proxy that keeps the three Nexus tools and logs end-to-end latency, polling included, plus Nexus `usage`. Option (b) keeps the key on the host and gives uniform logs. Decide once the Nexus MCP tool schemas can be inspected.
3. **Daytona and allowlists**: not yet verified that a no-network single-container task on Daytona can reach a `*.trycloudflare.com` host via `extra_allowed_hosts`. Compose tasks are public, so they are unaffected. If this fails, run those 5 tasks on Modal (as FrontierMemory recommends) or use a stable tunnel host.
4. **Tunnel latency** adds to the agent's wait but not to the logged `latency_ms`. For latency comparisons against A1 and A3, use trajectory tool-call spans.
5. **Proxy token in the sandbox** (terminus-2 config file, claude-code exec env). It only grants search over the same corpus, so the risk is low. Rotate it per run.
6. **Chunking choices** (400/50 estimated tokens, JSON flattening, dropped keys) are untuned. Check with `--dump-chunks` once the corpus lands. `llama-text-embed-v2` accepts up to 2048 tokens, so larger chunks are possible.
7. **Index type**: the SDK (pinecone 10.3) labels `create_index_for_model` + `upsert_records`/`search` as the "legacy integrated" Records API. It is still supported and is the simplest integrated-embedding path. The newer schema-based document index (`index.documents`) would add full-text/hybrid search, which could be a future A2b.
8. **Harbor 0.25 vs FrontierMemory's 0.24 pin**: the tasks parse under 0.25, but no trial has been run yet.
