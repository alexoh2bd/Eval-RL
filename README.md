# evalLab

Agent evaluation experiments on [Harbor](https://github.com/laude-institute/harbor): Terminal-Bench, Harvey LAB legal tasks and HANDBOOK. The repo holds run configs, agent wrappers, trajectory verifiers, an HTML dashboard for reading the results, and an EvalLab CLI that imports Harbor jobs into Inspect Scout so any dataset or trajectory can be browsed and scanned.

## Handbook.md experiment

The goal is to train and evaluate models on realistic, multi-step office work: read an operational handbook, reconcile evidence across email and Slack, then make the right changes in Jira and Calendar and leave a concise handover. We want to learn whether training on these procedural tasks improves reliable execution when rules, authority, and case details are spread across several sources.

The training plan uses three complex tasks—Vendors, Access, and Meeting—plus a new HR recruiting, onboarding, and offboarding task. HR is designed as a separate training task and is checked for leakage against the HR Crestwood validation set. The tasks use realistic inboxes, operating procedures, Slack threads, tickets, and calendars. Their checks score the saved outcomes as well as whether the agent followed the governing instructions.

The local [Desk](#desk-handbook-practice-ui) is the review surface for these tasks. It lets a reviewer work directly in the seeded tools, flag unclear instructions, and compare saved state with the rubric. The training plan and runbook are in [train/COLAB_PLAN.md](train/COLAB_PLAN.md) and [train/README.md](train/README.md); the task packages and validation notes are in [datasets/handbook-train/README.md](datasets/handbook-train/README.md).

![Desk handbook task workspace with instructions, source files, and a live Mail pane](docs/assets/handbook-desk.png)

*The Desk workspace brings the task instructions, files, and tool-backed apps together for a manual review.*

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

Run tests with `.venv/bin/python -m pytest tests`. Without `tests`, pytest also collects the task sets in `datasets/` and fails.

## Layout

| Path | What it is |
|---|---|
| `configs/` | Harbor job configs and Jev verifier configs. [configs/README.md](configs/README.md) lists every config. |
| `datasets/` | Local task sets (gitignored). |
| `jobs/` | Run output (gitignored). Contains benchmark data, so don't publish it. |
| `procmem/` | Procedural-memory study: the `matter` ledger CLI, the `LedgerCodex` and `LedgerTerminus` agents, and the Jev verifier. |
| `jev_trials/` | Which saved runs each Jev config judges, and which trajectory steps it shows the judge. Labels saved from the dashboard go to `jev_trials/labels.jsonl`. |
| `dashboard/` | Builds one self-contained HTML dashboard from jobs and verifier reports. |
| `desk/` | Local UI to work handbook or Harvey tasks by hand (real MCP tool calls). Sessions land in `jobs/desk/`. |
| `evallab/` | Imports Harbor jobs into a Scout transcript DB, runs scanner suites, and opens Scout View. |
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

- `configs/jev-trajectory-verifiers/harvey-1.1/<name>.toml` holds the judging rules, reference documents and criteria.
- `jev_trials/harvey/<name>.toml` holds the runs to judge, the trajectory steps to show the judge, and optional hand labels. The config points to it with `trials_file`.

Check that the evidence resolves, without calling the API:

```bash
.venv/bin/python -m procmem.jev_verifier configs/jev-trajectory-verifiers/harvey-1.1/tsa.toml --dry-run
```

Run one config:

```bash
uv run --no-project --python 3.12 --with 'typesafe-sdk>=0.7' --env-file .env \
  python -m procmem.jev_verifier configs/jev-trajectory-verifiers/harvey-1.1/tsa.toml \
  --output jobs/jev/my-run/tsa.json
```

Run them all:

```bash
out=jobs/jev/my-run; mkdir -p $out
for f in configs/jev-trajectory-verifiers/harvey-1.1/*.toml; do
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

[docs/jev-widened-evidence.md](docs/jev-widened-evidence.md) compares the first 1.2 evidence rules with the current, wider ones, and lists the criteria whose rules still need a fix.

## Trajectory import and scanners

The static dashboard is built from the job dirs you pass on the command line. To browse any imported dataset or trajectory, import the jobs into Scout and open Scout View:

```bash
.venv/bin/python -m evallab import jobs/freecad-demo jobs/2026-11-04__10-06-26 --db transcripts
.venv/bin/python -m evallab view --db transcripts --port 7575
```

Scout View is at http://127.0.0.1:7575/. Each transcript is tagged with `dataset`, `task`, `arm`, and `trial_id`, so you can filter to one job.

Run the integrity suite, then print violation rates with task-bootstrapped 95% CIs:

```bash
.venv/bin/python -m evallab scan --suite configs/suites/integrity.yaml --db transcripts --model openai/gpt-4.1-mini -o scans/integrity
.venv/bin/python -m evallab report scans/integrity
```

`--dataset`, `--task`, and `--arm` limit a scan to one imported slice. Hybrid scanners need `--model`. `transcripts/` and `scans/` are gitignored because they hold benchmark trajectories.

## Desk (handbook practice UI)

The desk dashboard lets you run a handbook or Harvey task yourself, flag unclear instructions, and compare your work with the packaged rubric. Handbook tasks run in their task Docker image. Each action is a real MCP tool call, so the saved state matches what the grader reads.

Start the server from the repo root (Docker must be running for handbook tasks):

```bash
uv run python -m desk.serve
```

Open [http://127.0.0.1:8770](http://127.0.0.1:8770). Use `--port` to change the listen port. Stop with Ctrl-C so any task container is removed.

Each session is saved under `jobs/desk/` in the Harbor trial layout. Grade it offline with the deterministic checker:

```bash
uv run python datasets/handbook-train/verify.py --trial jobs/desk/<session_dir>
```

For full agent evals on Daytona (build sandbox, MCP proxy, LLM judge), see [datasets/handbook-train/README.md](datasets/handbook-train/README.md) and [configs/README.md](configs/README.md).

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
- **Criterion page:** click a square to open its criterion. The top shows the task prompt, the source conflict, the ground-truth document with its quote, the questions Jev was asked and the sources Jev sees. Below that is every trajectory judged on the criterion (Jev labels with confidence, your labels, the reviewer's read) and the selected run's Jev evidence package, each piece labelled and with the criterion's figures and names highlighted. The evidence is recomputed from the report's config; if the config changed after Jev ran, the page says so.
- **Cases file:** the conflict, ground truth, per-trial for/against and hand labels come from `--verifier-cases` (for 1.2: `configs/jev-trajectory-verifiers/harvey-1.2-cases.toml`). Jev never reads it. It also holds the pass and fail conditions (`checks`) shown on the page. Add new labels in the Label tab, described below, not in this file.

To make the "Open trajectory" links work, and to get the agent-behavior tabs, pass the job folders before `--verifier-reports`:

```bash
.venv/bin/python -m dashboard.build jobs/2026-11-22__22-10-08 jobs/procmem/m1b jobs/procmem/m2 \
  --verifier-reports jobs/jev/my-run -o jobs/jev/dashboard.html
```

For the 1.2 batch, with the criterion reviews and the Label tab (later report folders win ties, so `previews-current` shows the current packets):

```bash
J=jobs/jev/criteria-1.2
C=configs/jev-trajectory-verifiers/harvey-1.2
.venv/bin/python -m dashboard.build jobs/procmem/m1b jobs/procmem/m2 jobs/procmem-terminus/terminus2-qwen38-27b-rest15 \
  jobs/procmem-terminus/terminus2-qwen38-27b-turns120 jobs/procmem-terminus/m0-qwen3-14b \
  --verifier-reports $J/scored $J/rescored-widened $J/previews-current \
  --verifier-cases configs/jev-trajectory-verifiers/harvey-1.2-cases.toml \
  --label-configs $C/epa-C-005.toml $C/epa-C-019.toml $C/feis-C-003.toml $C/*.toml -o $J/dashboard.html
```

### Label runs by hand

`--label-configs` adds a Label tab. Criteria appear in the order given. Saving needs the local server:

```bash
.venv/bin/python -m dashboard.serve jobs/jev/criteria-1.2/dashboard.html
```

Open http://127.0.0.1:8766/#view=label. For each run, read the criterion and the evidence, choose Pass, Fail or Can't tell for both gates, and give a reason. Cmd+Enter or Ctrl+Enter saves and opens the next run. The tab hides the model, the setup, Jev's score and the reviewer's read. The Verifiers tab shows them, so label first.

Each save adds a line to `jev_trials/labels.jsonl`. The newest line for a run counts, and older lines stay as history. A label is tied to the exact evidence it was made on. If an evidence rule changes, the tab asks you to check the label again, and the label is not compared with Jev scores made on other evidence.

Restarting the server is not needed after a rebuild. Refresh the page.

For job folders alone: `python -m dashboard.build <job dirs> --baseline <arm> -o jobs/dashboard.html`. Run `python -m dashboard.build -h` for all options. The page embeds trajectories, so keep it under `jobs/`.
