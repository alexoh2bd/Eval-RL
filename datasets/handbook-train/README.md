# Handbook train tasks

Sixteen Harbor packages in HANDBOOK.md v1.1 format. Each task uses a shared MCP runtime, seeded `/workdir` and `/data`, and the RewardKit/OpenCode LLM judge. The current builder copies runtime and prompt-template files from HR Crestwood. That provenance is under review and blocks training until cleared. Actor jobs use Surge DAYJOB `HarborInstalledAgent`. The four Complexity packages are compiled tasks under the same format; the earlier non-rollout packages remain available for regression.

| Task | Untouched | Oracle |
|---|---:|---:|
| `01-vendors` | 4/19 | 19/19 |
| `01-vendors-complexity` | 10/69 | 69/69* |
| `02-purchasing` | 4/21 | 21/21 |
| `02-purchasing-expired` | 4/21 | 21/21 |
| `04-access` | 5/17 | 17/17 |
| `04-access-complexity` | 5/25 | 25/25* |
| `14-conference` | 2/9 | 9/9 |
| `14-conference-complexity` | 3/10 | 10/10* |
| `14-conference-confirm` | 2/9 | 9/9 |
| `15-repairs` | 2/20 | 20/20 |
| `17-grants` | 7/30 | 30/30 |
| `17-grants-window` | 7/30 | 30/30 |
| `18-deposits` | 2/15 | 15/15 |
| `20-meeting` | 9/24 | 24/24 |
| `20-meeting-complexity` | 11/27 | 27/27* |
| `21-hr-complexity` | 76/82 | not yet run |

`*` Complexity reference totals are from task-local saved-state regression checks. Meeting Complexity also passed the local Docker MCP reference run with five events on the ops calendar. Conference still needs a live reference run. The Vendors script checks synthesized intervention and matched-control snapshots; the Access task-local check validates a synthesized oracle state and a negative mutation. HR is compiled, with its reference trajectory not yet replayed through MCP tools.

The [rollout plan](../../train/COLAB_PLAN.md) selects Vendors, Access, Meeting and [Relayforge HR](_source/21-hr-complexity/PLAN.md). Conference and Base packages remain available for historical regression. Vendors AP/AR oversight is also summarized in [`AP_AR_OPEN_ISSUES.md`](AP_AR_OPEN_ISSUES.md). Source specs and visible authoring artifacts live in `_source/`; the compiled task directories are what Harbor runs.

Build converted tasks from the repo root:

```sh
uv run python datasets/handbook-train/build.py
uv run python datasets/handbook-train/build.py 01-vendors
uv run python datasets/handbook-train/verify.py
uv run python datasets/handbook-train/verify.py --oracle-dir /tmp/oracle-01-vendors 01-vendors
uv run python datasets/handbook-train/verify.py --trial jobs/.../<trial_dir>
```

`build.py` reads `_source/NN-name/spec.json`. The schema is documented in that file's module docstring. Shared helpers include `criterion_name`, `adf`, `jira_user`, `jira_status`, `jira_comment`, `jira_issue`, `empty_slack`, `empty_calendar`, and `mailbox_seed`.

Write each LLM grading criterion in the `description` field of `spec.json`. Include the expected result and the evidence that establishes it. For evidence rules shared across criteria, add an optional `judge_guidance.md` beside the spec. The builder includes this file only in the private `tests/prompt_template.md`. Keep the rules needed by the task agent in its instructions or workspace guide.

For Vendors Complexity, run `uv run python datasets/handbook-train/01-vendors-complexity/tests/regression.py`. It makes synthetic saved-state examples and checks them with the deterministic offline evaluator in `verify.py`, including deliberate duplicate and settlement mutations. It checks that the rubric and known examples behave as intended. It is separate from the LLM-as-judge: live Harbor runs score the agent's saved artifacts with the rubric in that task's `tests/judge.toml`. The regression script neither calls nor replaces that judge, and it does not prove an agent can solve the task.

Actor runs use Surge DAYJOB `HarborInstalledAgent`. That harness loads `system_prompt.md`, starts the MCP proxy from executable `/app/scripts/start.sh`, and runs as `model`. Put mandatory task rules in the visible request or guide. Grading uses the copied rewardkit/OpenCode judge. Criterion `name` values are `uuid5(NAMESPACE_URL, handbook-train/{task}:{legacy_id})`. `verify.py` is an offline deterministic checker keyed by those UUIDs. It does not call the LLM judge.

**01-vendors** now post-processes the 19 raw checks with [Treasury violation gates](../../docs/handbook-nemotron-qc/vendors-qc.md). The table above shows raw diagnostics. The gated training reward is −1 for a confirmed hard violation and otherwise the fraction of 14 eligible actions completed. The untouched state earns 0. Use `verify.py --trial` to see both scores. Edit `vendor_qc.py` here and rebuild 01 to update the private Harbor copy.

Other packages use the [shadow-mode](../../docs/handbook-nemotron-qc/shadow-qc.md) post-grader where a family gate is registered. Harbor writes `handbook-qc.json` and leaves `reward.json` as the raw judge mean. `verify.py --trial` prints that family report.

Install the pinned DAYJOB runner once with `bash scripts/setup-handbook-harbor.sh`. Actor jobs use Harbor 0.22.0, OpenHands SDK 1.43.1, the published 60-minute agent timeout, 1,000 turns, and the task 4 GiB memory limit. Shared defaults live in [configs/handbook/surge-v1.1.yaml](../../configs/handbook/surge-v1.1.yaml). Harbor oracle runs still use the repo Harbor 0.25 env and [configs/handbook/train-oracle.yaml](../../configs/handbook/train-oracle.yaml). Nemotron 3.5 Super on Daytona with the LLM judge uses [configs/handbook/train-nemotron-3-5-super.yaml](../../configs/handbook/train-nemotron-3-5-super.yaml) (all eleven tasks). Qwen3.5-9B uses [configs/handbook/train-qwen3-5-9b.yaml](../../configs/handbook/train-qwen3-5-9b.yaml) for one attempt per task and [configs/handbook/train-qwen3-5-9b-3x.yaml](../../configs/handbook/train-qwen3-5-9b-3x.yaml) for three attempts per task. Single-task smoke: [configs/handbook/train-01-vendors-judge.yaml](../../configs/handbook/train-01-vendors-judge.yaml).

```sh
bash scripts/setup-handbook-harbor.sh
PYTHONPATH=$PWD .venv/bin/harbor run -c configs/handbook/train-oracle.yaml --env-file .env
PYTHONPATH=$PWD vendor/dayjob/.venv/bin/harbor run -c configs/handbook/train-nemotron-3-5-super.yaml --env-file .env
PYTHONPATH=$PWD vendor/dayjob/.venv/bin/harbor run -c configs/handbook/train-qwen3-5-9b.yaml --env-file .env
PYTHONPATH=$PWD vendor/dayjob/.venv/bin/harbor run -c configs/handbook/train-qwen3-5-9b-3x.yaml --env-file .env
PYTHONPATH=$PWD vendor/dayjob/.venv/bin/harbor run -c configs/handbook/train-01-vendors-judge.yaml --env-file .env
```

Mail and Jira addresses use `unit.example` because the mock EmailStr validator rejects `.test`. Jira keys follow `PROJECT-N`, so tickets are `VEND-1`, `BUY-1`, `ACC-1`, `GRANT-1`, `FIX-70`, and `ACT-8`. Action IDs live in labels. `jira_core` create and update tools reject `duedate`, so `20-meeting` stores due dates as `due:YYYY-MM-DD` labels. `17-grants` scores evidence comments with `jira_comment`.

Harbor oracle trials on Daytona finished with no exceptions for the original five packages. `verify.py --trial` scored those artifacts 19/19, 17/17, 20/20, 15/15, and 24/24. Local `verify.py` on synthesized final snapshots scores the six new packages and the extended `04-access` and `20-meeting` oracles at full credit. The `01-vendors` HandbookOpenHands smoke with Nemotron 3.5 Super returned LLM-judge reward 0.8421 (16/19). The deterministic checker on the same snapshots also scored 16/19, failing BANK-01, BANK-02, and BANK-14. After the Repairs checker fix, the Qwen `15-repairs` trial scores 15/20 offline, with FIX-04 and FIX-18 passing.

Hold out both public samples and resolve the [derived-material usage question](../handbook-v1.1/README.md#intended-use) before training. These packages copy the sample Dockerfile, `environment/base/`, and judge runner.
