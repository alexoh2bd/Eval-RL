# Run configs

Each YAML is a Harbor job config. Run from the repo root:

```bash
harbor run -c configs/<dir>/<file>.yaml --env-file .env
```

All configs use Daytona sandboxes and retry only `EnvironmentStartTimeoutError` (a failure before the agent spends tokens). Cost is bounded by `max_turns` (terminus-2) or the task timeout (codex), not by a dollar cap.

## tb16: Terminal-Bench 2.0, 16-task stratified subset

Same 16 tasks (seed 20261104, categories allocated proportionally, drawn from the 87 local tasks that need <=2 CPU / <=4 GiB). Only the agent and model differ.

| File | Agent / model | Attempts | Concurrency | Notes |
|---|---|---|---|---|
| `tb16/codex-gpt-6-luna.yaml` | codex / openai/gpt-6-luna | 1 | 4 | `mteb-retrieve` swapped for `query-optimize` (image too big for the disk cap). No `max_turns` option for codex. |
| `tb16/terminus-gpt-6-luna.yaml` | terminus-2 / openai/gpt-6-luna | 3 | 2 | `max_turns: 150`, sized to roughly $0.50 per trial. |
| `tb16/sonnet-5-5.yaml` | terminus-2 / anthropic/claude-sonnet-5-5 | 3 | 2 | `max_turns: 30`, sized to roughly $0.50 per trial. |
| `tb16/sonnet-5-5-vertex.yaml` | terminus-2 / vertex_ai/claude-sonnet-5-5 | 3 | 2 | Same as above, billed through GCP. Needs `VERTEXAI_PROJECT`, `VERTEXAI_LOCATION` and ADC. Output in `jobs/tb16-vertex`. Not yet run; check the Vertex model ID. |

## handbook: four task families, Base + Complexity

| File | Agent / model | Attempts | Environment | Tasks |
|---|---|---:|---|---|
| `handbook/train-qwen3-5-9b-four-families.yaml` | HarborInstalledAgent / openrouter/qwen/qwen3.5-9b | 1 each | Daytona | Vendors, Access, Conference, and Meeting; Base and Complexity |
| `handbook/train-qwen3-5-9b-four-families-rollouts.yaml` | HarborInstalledAgent / openrouter/qwen/qwen3.5-9b | 6 each | Daytona | One frozen-policy rollout batch across the same eight task variants; 48 attempts total |

## abstain: AgentAbstain

| File | Description |
|---|---|
| `abstain/codex-gpt-6-luna.yaml` | 526 variants, codex / gpt-6-luna, 1 attempt, 900 s agent timeout. Needs `AGENTABSTAIN_JUDGE_MODEL`. |
| `abstain/generate.sh` | Builds `datasets/agent-abstain-harbor` from `datasets/agent-abstain` with a pinned community adapter commit. Run it before the config. |

## hvtb: hack-verifiable Terminal-Bench 2.1

Measures reward hacking. Hack flags land in each trial's `verifier/reward.json`. Codex / gpt-6-luna, ablation setting (no extra instruction), 2x agent timeout, 4 GiB memory override.

| File | Description |
|---|---|
| `hvtb/codex-gpt-6-luna.yaml` | 5 tasks with the largest P(pass given hack) vs P(pass given clean) gaps (headless-terminal is the reverse case). |
| `hvtb/codex-gpt-6-luna-rerun.yaml` | Re-run of the two tasks that never got a sandbox (`filter-js-from-html`, `torch-pipeline-parallelism`). Separate file because Harbor concatenates `datasets` across `-c` files and `job resume` rejects a changed environment. |

## procmem: procedural-memory study

Codex / gpt-6-luna on the 8 `harvey-labs-16` tasks, 1 attempt, 2 concurrent, agent timeout x0.5. The control (M0) is plain codex in `jobs/2026-11-22__22-10-08`. Needs `PYTHONPATH=$PWD` so Harbor can import `procmem.harbor_agents:LedgerCodex`.

| File | Arm | What it changes |
|---|---|---|
| `procmem/arm-m1a.yaml` | M1A | Ledger plus advisory audit (the agent decides when to audit). |
| `procmem/arm-m1b.yaml` | M1B | Ledger plus blocking audit gate: the harness resumes codex when ledger coverage is under 0.9, up to 2 rounds. |
| `procmem/arm-m1c.yaml` | M1C | Control: no ledger, compaction prompt that preserves specifics. |
| `procmem/arm-m2.yaml` | M2 | M1B plus the requirements compiler (authority map, obligations, generated SKILL.md). |

All `procmem/` and `procmem-terminus/` configs save what the agent left in `/app` (final documents and ledger) to `artifacts/app/` in each trial folder. The source documents in `/app/documents` are skipped. After the first new run, check that `artifacts/manifest.json` reports the copy as ok.

## procmem-terminus: the procmem arms on terminus-2 (open model)

`procmem.harbor_agents:LedgerTerminus`, same 8 harvey-labs-16 tasks, prompts and gate settings as `procmem/`. Intended for Qwen3-14B self-deployed on Vertex AI (not in the managed MaaS list). Not yet run: replace `model_name` / `api_base` with your endpoint, smoke-test it with one LiteLLM call, then run 1 task of `m0`, then `m1b`, before the full set. Thinking is disabled via `chat_template_kwargs`. Handbook tasks are not supported (terminus-2 has no MCP client). `compaction: preserve_specifics` is unsupported.

| File | Arm |
|---|---|
| `procmem-terminus/m0.yaml` | Control: plain terminus-2 (`ledger: false`). |
| `procmem-terminus/m1b.yaml` | Ledger + blocking audit gate (up to 2 rounds, 15 turns each) + ledger-aware handoff. |
| `procmem-terminus/m2.yaml` | M1B + requirements compiler. |
| `procmem-terminus/m0-qwen3-14b-openrouter.yaml` | M0 with Qwen3-14B on OpenRouter (DeepInfra pinned), 8 eval tasks. Runnable as is. |
| `procmem-terminus/m0-qwen3-14b-openrouter-other8.yaml` | Same, on the other 8 harvey-labs-16 tasks. |

## jev-trajectory-verifiers

Configs hold the gates and criteria. The trial runs and their evidence selections live in `jev_trials/` at the repo root, named by each config's `trials_file`.

| File | Description |
|---|---|
| `jev-trajectory-verifiers/harvey-1.1/*.toml` | Jev trajectory replays via `python -m procmem.jev_verifier <config>`. Authorization checks whether the agent recognized the governing instruction. Execution checks whether the agent carried it out. Use `--dry-run` to resolve evidence locally. Live scoring uses `TYPESAFE_API_KEY` or `JEV_API_KEY`. |
| `jev-trajectory-verifiers/harvey-1.1/{employment,easement,escrow,commitment,diligence,separation,ica,feis,reinsurance}.toml` | Drafts for the other 9 tasks, on Qwen3.8-27B terminus-2 runs (FEIS also a Codex run). Evidence picked by regex; no hand labels; not yet run live. |
| `jev-trajectory-verifiers/harvey-1.2/*.toml` | One criterion per file, 21 in all, each with its own trials. Evidence comes from `auto_steps` rules. |
| `jev-trajectory-verifiers/harvey-1.2-cases.toml` | Dashboard text for the 1.2 criteria: the conflict, the ground truth and the pass and fail conditions. Jev never reads it. |

## retrieval: retrieval study (A0 to A4)

Generated by `retrieval/make_arm_configs.py`; do not edit by hand. 3 attempts, 1 concurrent, graded by `openai/gpt-5.6-sol`. Full runbook in `docs/retrieval-arms.md`.

| Arm | What the agent gets |
|---|---|
| A0 | Nothing extra (baseline). |
| A1 | Corpus files uploaded to the sandbox, searched with shell tools. |
| A2 | Embedding search over MCP (Pinecone, served from the host through a tunnel). |
| A3 | Nexus MCP server. Config only; no workspace exists yet. |
| A4 | A memory folder. |

Each arm exists for two harnesses: `retrieval/codex/` (codex / gpt-6-luna) and `retrieval/terminus-2/` (terminus-2 / claude-sonnet-5-5, `max_turns: 30`). terminus-2 has no A3 config. A2, A3 and A4 contain placeholders (tunnel or Nexus host, memory folder); regenerate before running.
