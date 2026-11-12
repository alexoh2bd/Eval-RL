# metrics/

Per-trial and per-arm metrics for the retrieval-arm A/B (A0 none, A1 grep, A2 embedding
RAG, A3 Nexus, A4 Letta memory folder). The goal is to count every cost, including
cost that a retrieval backend moves off the agent's bill (plan critique 4), and to
report accuracy both ITT and conditioned on tool use (critique 5) with task-level
paired bootstrap CIs (critique 7).

```
uv run python -m metrics.collect <job_dir>... --arm A3 \
    [--retrieval-log logs/a3.jsonl] [--build-cost A3=USD] [--lifetime-queries A3=N] \
    [--bash-retrieval-regex '/corpus'] [--config metrics.yaml] -o out/a3.parquet
uv run python -m metrics.compare out/a0.parquet out/a3.parquet --a A0 --b A3
uv run pytest tests/metrics
```

Files: `collect.py` (job dir -> one row per trial), `compare.py` (paired two-arm table),
`stats.py` (task-level bootstrap; the Day-2 `analysis/statistics.py` did not exist, so it
lives here), `pricing.yaml` (fallback prices, all unverified/null by design).

## Harbor job-dir schema (as found in `jobs/`, written by Harbor 0.22.0)

```
jobs[/<jobs_dir>]/<job_name>/            job_name = start time, e.g. 2026-11-04__14-56-22
  config.json      job config: agents[{name, model_name, kwargs}], datasets, n_attempts, retry
  lock.json        resolved config + harbor version + task digests
  result.json      job aggregate (see below)
  job.log
  <task>__<7-char id>/                   one dir per trial (attempts are separate dirs)
    config.json    trial config: task, agent{name, model_name}, environment, job_id
    result.json    TrialResult (see below)
    trial.log
    exception.txt  traceback, only on errored trials
    agent/trajectory.json   ATIF-v1.7 trajectory
    agent/recording.cast, agent/terminus_2.pane   terminal recording / pane (terminus-2)
    verifier/reward.txt, verifier/ctrf.json, verifier/test-stdout.txt
    artifacts/manifest.json, artifacts/logs/
```

Job `result.json`: `started_at/finished_at` (naive **local** time), `n_total_trials`,
`stats.{n_completed_trials, n_errored_trials, n_input_tokens, n_cache_tokens,
n_output_tokens, cost_usd}`, and `stats.evals["<agent>__<model>__<dataset>"]` with
`metrics[{mean}]`, `reward_stats.reward{"1.0":[trial...], "0.0":[...]}` and
`exception_stats{ExceptionType:[trial...]}`.

Trial `result.json` (`harbor.models.trial.result.TrialResult`), the fields collect.py uses:

| field | meaning |
|---|---|
| `task_name`, `trial_name` | task id (dataset-qualified for registry tasks, e.g. `org/task`) and unique trial id |
| `config.agent.{name, model_name, kwargs, mcp_servers}` | agent + `provider/model`; MCP servers attached to the agent |
| `agent_result.n_input_tokens` | prompt tokens **including** cache reads (per Harbor's field docs) |
| `agent_result.n_cache_tokens` | cache-read tokens; cache *writes* are not reported |
| `agent_result.n_output_tokens` | completion tokens |
| `agent_result.cost_usd` | agent $ from litellm's price table; **yes, Harbor records cost per trial** |
| `agent_result.metadata.{n_episodes, api_request_times_msec[], summarization_count}` | terminus-2 turn count and per-LLM-call latency |
| `verifier_result.rewards.reward` | float reward; `null` verifier_result when the verifier failed |
| `exception_info.exception_type` | e.g. `AgentTimeoutError`, `VerifierTimeoutError`, `RateLimitError`, `CancelledError` |
| `started_at`, `finished_at` | trial wall clock, UTC with `Z` |
| `environment_setup`, `agent_setup`, `agent_execution`, `verifier` | `{started_at, finished_at}` per phase, UTC |

`agent_result` is `null` for trials cancelled before the agent ran (seen in the
harvey-labs jobs), so tokens/cost are missing there (`agent_cost_source=missing`).
An `AgentTimeoutError` trial still runs the verifier and usually gets reward 0.0; a
`VerifierTimeoutError` trial has no reward.

ATIF trajectory: `{schema_version, session_id, agent{name, version, model_name},
steps[], final_metrics{total_prompt_tokens, total_completion_tokens,
total_cached_tokens, total_cost_usd}}`. Each step has `source`
(`user|agent|system`), `timestamp`, `message`, `tool_calls[{tool_call_id,
function_name, arguments}]`, `observation.results[]`, and per-LLM-call
`metrics{prompt_tokens, completion_tokens, cached_tokens, cost_usd}`.
terminus-2's tool names are `bash_command` (one per keystroke batch item) and
`mark_task_complete`. MCP tools will show up under their own `function_name`.

## Output columns (collect.py)

Identity: `job_dir, job_id, trial_name, trial_dir, task, agent_name, model_name,
agent_label (agent__model), arm, attempt` (1..n by start time within job/arm/task).

Arm resolution order: `--arm`, `--arm-map agent_label=ARM` (or agent name),
`agent.kwargs.arm`, else `agent_label`.

Outcome: `reward, reward_missing, passed` (reward >= `--pass-threshold`, default 1.0;
a missing reward counts as a fail, i.e. ITT), `exception_type`.

Agent bill: `n_input_tokens` (incl. cache), `n_cache_tokens, n_uncached_input_tokens,
n_output_tokens, agent_cost_usd, agent_cost_source` (`harbor` | `pricing_table` |
`missing`), `agent_pricing_verified` (null when Harbor's number is used).

Time (seconds): `trial_duration_s` (env setup + agent + verifier),
`env_setup_s, agent_setup_s, agent_exec_s, verifier_s, llm_api_time_s` (sum of
per-call LLM latency), plus raw `started_at, finished_at, agent_exec_*_at`.

Behaviour: `n_turns` (agent LLM steps in the trajectory, falling back to `n_episodes`),
`n_tool_calls`, `tool_calls_json` and one `tool__<name>` column per tool name,
`n_retrieval_calls_traj` (tool names matching `--retrieval-tool-regex`),
`n_bash_retrieval_cmds` (bash args matching `--bash-retrieval-regex`, for A1).

Retrieval (from JSONL logs): `n_retrieval_calls_log, retrieval_latency_ms_total,
retrieval_latency_ms_max, retrieval_n_results_total, backend_input_tokens,
backend_output_tokens, backend_read_units, backend_cost_usd,
backend_cost_usd_priced_part, backend_unpriced_calls, backend_pricing_verified,
retrieval_tools_json`.

Derived: `n_retrieval_calls` (log count, else trajectory count), `used_retrieval`,
`amortized_build_cost_usd, build_cost_per_query_usd`,
`total_cost_usd = agent + backend + amortized build` (NaN if any part is unpriced),
`cost_complete`.

## Retrieval log join

Record format (agreed with `retrieval/`): one JSON object per line,
`{ts, arm, tool, query, k, latency_ms, n_results, result_ids, backend_usage}`.
`ts` is ISO-8601 (naive = UTC) or epoch s/ms. `backend_usage` may be
`{"backend": "nexus", "usage": {"input_tokens", "output_tokens"}}`, `{"read_units": n}`,
`{"cost_usd": x}`, or prompt/completion token names. It is priced through
`pricing.yaml: backends`, keyed by `backend_usage.backend`, then `tool`, then `arm`.
`latency_ms` should be end-to-end for the call, including Nexus `get_query` polling.

Attribution to trials, in order:
1. any `retrieval*.jsonl` inside the trial dir belongs to that trial;
2. a record field `trial_name | trial | session_id | trial_id` equal to a trial name;
3. `ts` inside exactly one same-arm trial's agent-execution window (+/- `--join-slack-s`, 5 s);
4. if windows overlap (concurrent trials), the trial whose trajectory tool-call
   arguments contain the record's `query` string.
Records that are still ambiguous or have no window are counted
(`df.attrs["join_stats"]`, printed to stderr) and dropped. **Ask `retrieval/` to
stamp a trial id** (e.g. pass Harbor's trial name or ATIF `session_id` via env)
so step 2 handles everything.

## Corpus build cost amortisation

`--build-cost ARM=USD` is a one-off curation/ingest cost (e.g. Nexus curate, Pinecone
upsert + embedding, Letta memory-agent run for A4). Default `--amortize queries`:
per-query share = cost / (observed queries for that arm, or `--lifetime-queries ARM=N`);
each trial pays share x its queries, so the arm's trials sum to the full cost when no
lifetime is given. `--amortize trials` splits it evenly per trial. An arm with a build
cost but no queries (A4's memory folder is read with plain file tools) falls back to
per-trial. Report both the experiment-only view and a lifetime view: they answer
different questions.

## compare.py

Averages each metric per task within each arm, keeps tasks in both arms, and reports
mean A, mean B, B - A and a 95% percentile bootstrap CI from resampling **tasks** (10k
draws, seeded). Rows: pass rate ITT, pass rate conditioned on use (descriptive only;
arms with zero uptake stay unconditioned), uptake, total/agent/backend/build $ per
trial, agent and trial wall clock, retrieval latency and calls, agent tokens, turns.
`--exclude-errored` drops missing-reward trials (default keeps them as fails).
Unpriced $ rows are dropped per trial, and `n_tasks` shows how many tasks remain.

## Known gaps

- Harbor's `cost_usd` is litellm's price table, not the invoice. For the 2026-11-04 jobs,
  the per-step costs imply $2.50 / $0.10 / $10.00 per Mtok (uncached in / cached in / out)
  for `claude-sonnet-5-5` and $0.12 / $0.01 / $0.50 for `gpt-6-luna`. Check both against
  the provider price pages before quoting $ numbers.
- Cache-write tokens are not recorded by Harbor, so cache-write premiums are invisible.
- Nexus's internal LLM and Pinecone read-unit prices are not published for trial/BYOC.
  Until they are, `backend_cost_usd` is NaN for those arms (`backend_unpriced_calls`),
  while the token and read-unit counts are still reported.
- Wall clock includes sandbox setup and verifier time (`trial_duration_s`). Use
  `agent_exec_s` for agent-side latency. Both include tool latency.
