# evalLab

Agent evaluation experiments on [Harbor](https://github.com/laude-institute/harbor): Terminal-Bench, Harvey LAB legal tasks and HANDBOOK. The repo holds run configs, agent wrappers, trajectory verifiers and an HTML dashboard for reading the results.

## Setup

Python 3.12 or newer.

```bash
uv sync     # or: python -m venv .venv && .venv/bin/pip install -e . pytest
```

Create a `.env` file in the repo root with your API keys. Which ones a run needs depends on the config:

| Key | Used for |
|---|---|
| `OPENAI_API_KEY` | Codex agents and the Harvey/HANDBOOK rubric graders |
| `OPENROUTER_API_KEY` | Open models through OpenRouter (Qwen) |
| `ANTHROPIC_API_KEY` | Claude agents |
| `VERTEXAI_PROJECT`, `VERTEXAI_LOCATION` | Models on Vertex AI (plus Google application default credentials) |
| `DAYTONA_API_KEY` | Daytona sandboxes |
| `JEV_API_KEY` or `TYPESAFE_API_KEY` | The Jev trajectory verifier |

Run tests with `.venv/bin/python -m pytest`.

## Layout

| Path | What it is |
|---|---|
| `configs/` | Harbor job configs and Jev verifier configs. [configs/README.md](configs/README.md) lists every config. |
| `datasets/` | Local task sets (gitignored). |
| `jobs/` | Run output (gitignored). Contains benchmark data, so don't publish it. |
| `procmem/` | Procedural-memory study: the `matter` ledger CLI, the `LedgerCodex` and `LedgerTerminus` agents, and the Jev verifier. |
| `jev_trials/` | Which saved runs each Jev config judges, and which trajectory steps it shows the judge. |
| `dashboard/` | Builds one self-contained HTML dashboard from jobs and verifier reports. |
| `metrics/` | Per-trial cost, token and timing metrics, and paired arm comparisons. See [metrics/README.md](metrics/README.md). |
| `failmodes/` | Case files and descriptions for failed trials. |
| `retrieval/` | Retrieval study: corpus chunking, Pinecone ingest, MCP search server. See [docs/retrieval-arms.md](docs/retrieval-arms.md). |
| `docs/` | Study notes and write-ups. |

## Running agents

Every config runs from the repo root. Configs that import a wrapper from this repo (`import_path: procmem...`) need the repo on `PYTHONPATH`:

```bash
PYTHONPATH=$PWD harbor run -c configs/<dir>/<file>.yaml --env-file .env
```

For example, plain Terminus-2 with Qwen3.8-27B on the Harvey LAB tasks:

```bash
harbor run -c configs/procmem-terminus/terminus2-qwen38-27b-openrouter-rest15.yaml --env-file .env
```

Results land in the config's `jobs_dir`. Each trial folder has `result.json` (reward, tokens, cost), `agent/trajectory.json` (every step) and `verifier/` (the grader's output). `harbor view <job_dir>` replays a run in the terminal.

## Procedural-memory arms

These arms test whether a fact ledger helps an agent keep the specifics it read. The same arms run on Codex (`LedgerCodex`) and Terminus-2 (`LedgerTerminus`); see `procmem/harbor_agents.py`.

| Arm | What the agent gets |
|---|---|
| M0 | Nothing extra: the control. |
| M1b | The `matter` ledger, a summary prompt that keeps specifics, and a blocking audit. If the deliverable is unreadable or misses logged facts, the agent is sent back, up to 2 rounds. |
| M2 | M1b plus a requirements compiler: the agent maps which documents are binding and writes a checklist (`SKILL.md`) before drafting. |

## Jev verifier

Jev judges a saved run on specific instructions, with two yes/no questions per instruction:

- **Authorization:** did the agent recognize which source governs (for example a client playbook over the counterparty's draft)?
- **Execution:** did its deliverable actually carry the instruction out?

Use the [authority evaluation rubric](docs/authority-evaluation-rubric.md) to select criteria, freeze evidence, and hand-label runs before judging them with Jev.

Each verifier has two files:

- `configs/jev-trajectory-verifiers/harvey/<name>.toml` holds the judging rules, reference documents and criteria.
- `jev_trials/harvey/<name>.toml` holds the runs to judge, the trajectory steps to show the judge, and optional hand labels. The config points to it with `trials_file`.

Check that the evidence resolves, without calling the API:

```bash
.venv/bin/python -m procmem.jev_verifier configs/jev-trajectory-verifiers/harvey/jev-harvey-tsa.toml --dry-run
```

Run one config:

```bash
uv run --no-project --python 3.12 --with 'typesafe-sdk>=0.7' --env-file .env \
  python -m procmem.jev_verifier configs/jev-trajectory-verifiers/harvey/jev-harvey-tsa.toml \
  --output jobs/jev/my-run/jev-harvey-tsa.json
```

Run them all:

```bash
out=jobs/jev/my-run; mkdir -p $out
for f in configs/jev-trajectory-verifiers/harvey/*.toml; do
  uv run --no-project --python 3.12 --with 'typesafe-sdk>=0.7' --env-file .env \
    python -m procmem.jev_verifier $f --output $out/$(basename $f .toml).json
done
```

The 9 configs added most recently (employment, easement, escrow, commitment, diligence, separation, ica, feis, reinsurance) are drafts. Their evidence was picked by regex and they have no hand labels yet.

The 1.2 batch is in `configs/jev-trajectory-verifiers/harvey-1.2/`. It uses the saved Qwen and Codex trajectories referenced under `jobs/` and keeps the generated reports there:

```bash
out=jobs/jev/criteria-1.2/scored
mkdir -p "$out"
for config in configs/jev-trajectory-verifiers/harvey-1.2/*.toml; do
  name=$(basename "$config" .toml)
  uv run --no-project --python 3.12 --with 'typesafe-sdk>=0.7' --env-file .env \
    python -m procmem.jev_verifier "$config" --output "$out/$name.json" || break
done
```

Add `--dry-run` and use a separate output directory to inspect the packets before calling Jev.

## Dashboard

Build the page, then open it in a browser:

```bash
.venv/bin/python -m dashboard.build --verifier-reports jobs/jev/my-run -o jobs/jev/dashboard.html
open jobs/jev/dashboard.html
```

Or serve it locally and open http://127.0.0.1:8765/dashboard.html (rebuild and refresh after changes):

```bash
.venv/bin/python -m http.server 8765 --directory jobs/jev --bind 127.0.0.1
```

With only verifier reports loaded, the page opens on the Verifiers tab:

- **Outcomes by run type:** for each model and arm, how many criteria the agent recognized and applied, recognized but did not apply, applied without stating why, or neither. Tick "Only criteria judged for every run type" to compare like with like.
- **Criteria × runs:** one row per canvas and criterion, one column per model and arm. Filter by criteria version and model. Each square is a run, with **A** for authorization and **E** for execution. A question mark indicates an evidence gap, a dash indicates an unscored gate, and an orange border means Jev disagrees with your hand label.
- **Detail:** click a square to see the governing source text next to what the agent wrote, each piece labelled ("Builds memo.docx (step 21)", "Agent's message (step 20)") and with the criterion's figures and names highlighted. The text is recomputed from the current config; if the config changed after Jev ran, the page says so.

To make the "Open trajectory" links work, and to get the agent-behavior tabs, pass the job folders before `--verifier-reports`:

```bash
.venv/bin/python -m dashboard.build jobs/2026-11-22__22-10-08 jobs/procmem/m1b jobs/procmem/m2 \
  --verifier-reports jobs/jev/my-run -o jobs/jev/dashboard.html
```

For job folders alone: `python -m dashboard.build <job dirs> --baseline <arm> -o jobs/dashboard.html`. Run `python -m dashboard.build -h` for all options. The page embeds trajectories, so keep it under `jobs/`.
