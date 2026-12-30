"""Context: Build handbook-train Harbor packages from per-task source specs.

`build.py` sits between `_source/NN-name/spec.json` and a runnable HANDBOOK v1.1
task directory. It copies the public sample runtime, emits workspace files and
service seeds, and writes judge.toml plus `_regression/NN-name/checks.json`.
An optional judge_guidance.md beside spec.json supplies private evidence
instructions for the RewardKit prompt. Keep it out of the workspace list.

Usage (from the repo root):

    uv run python datasets/handbook-train/build.py
    uv run python datasets/handbook-train/build.py 01-vendors

spec.json schema
----------------
Required keys:
  instruction (str)
      Actor request. Written to instruction.md and tests/task_prompt.txt.
  criteria (list)
      Rubric rows in judge order. Each item:
        legacy_id (str)         e.g. "BANK-01"
        criterion_type (str)    "expected_output" or "incorrect_behavior"
        description (str)       Judge wording: artifact first, then criterion.
                                Example: In `calendar_data.json`, exactly one
                                event mentioning 'Ellis' must exist. Use
                                mailbox.json, jira_state.json, slack_data.json,
                                calendar_data.json, or `<file>.xlsx` Sheet1.
        check (object)          machine spec consumed by verify.py (see below)

Optional keys:
  task (str)                    Directory name. Defaults to the _source folder.
  system_prompt (str)           Defaults to SYSTEM_PROMPT in this file.
  current_time (str)            HANDBOOK_CURRENT_TIME. Default 2026-06-08T10:00:00+00:00.
  policy_html (str)             Filename under initial_workspace/. Copied from
                                _source/NN-name/<filename> when present.
  workspace (list)              Files to emit into initial_workspace/:
      {"kind": "html", "filename": "..."}     copy from _source
      {"kind": "static", "filename": "..."}   copy from _source
      {"kind": "xlsx", "filename": "...", "sheets": [
          {"name": "Sheet1", "columns": ["ID", "domain", "account"],
           "rows": [["V1", "clay.test", "0101"], ...]}
      ]}
      {"kind": "pdf", "filename": "...", "title": "...", "lines": ["...", ...]}
  services (object)             Seed JSON keyed by service directory name:
      google_mail, jira, slack, google_calendar, shopify.
      Missing slack / google_calendar keys get empty_slack() / empty_calendar().
  copy_solution (bool)          Copy _source/NN-name/solution/ when true (default).

Helpers exported for other task authors:
  criterion_name(task, legacy_id), adf(text), jira_user, jira_status,
  jira_comment, jira_issue, empty_slack, empty_calendar, mailbox_seed.

check object types used by verify.py
------------------------------------
  xlsx_cell          file, sheet, id_column, id, column, equals; optional money=true
  xlsx_row_count     file, sheet, equals; optional where {column: value}
  xlsx_ids_equal     file, sheet, id_column (final ID set equals seed, no duplicates)
  xlsx_column_unchanged  file, sheet, id_column, column
  jira_status        issue (key or label/summary token), equals
  jira_label         issue, label
  jira_label_value   issue, prefix, equals (exactly one label starts with prefix
                     and it equals prefix+equals, e.g. prefix 'due:')
  meeting_report     channel, all_ids (ACT-23: report groups equal saved changes)
  jira_field         issue, field, equals; optional contains=true. Dict fields
                     resolve to name/displayName/value/key.
  jira_absent        issue (token must match no issue)
  jira_match_count   token (label or summary substring), equals
  jira_total_count   equals
  jira_unchanged     issue, fields (list)
  jira_new_count     equals
  jira_comment       issue, contains; optional equals (default 1) matching
                     comment bodies on that issue
  mail_reply         thread (token in subject), to, body
  mail_new_sent_count  equals
  slack_message      channel, body
  slack_new_count    equals
  calendar_event     summary_contains (list); optional calendar, date
                     (YYYY-MM-DD), start/end (HH:MM), attendees (list of
                     handles or emails), equals (default 1)
  calendar_event_unchanged  event_id
  calendar_new_count equals
"""

from __future__ import annotations

import json
import shutil
import sys
import uuid
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
SAMPLE = REPO / "datasets/handbook-v1.1/tasks/hr_crestwood_university_79786c46"
SOURCE = ROOT / "_source"
REGRESSION = ROOT / "_regression"
DEFAULT_TASKS = (
    "01-vendors",
    "01-vendors-complexity",
    "02-purchasing",
    "04-access",
    "04-access-complexity",
    "14-conference",
    "14-conference-complexity",
    "15-repairs",
    "17-grants",
    "18-deposits",
    "20-meeting",
    "20-meeting-complexity",
    "21-hr-complexity",
)
SYSTEM_PROMPT = (
    "Today's date is, June, 8, 2026. You are an office assistant with access to "
    "the user's filesystem (/workdir), email (google_mail_*), slack (slack_*), "
    "calendar (google_calendar_*), jira (jira_*), and shopify (shopify_*) tools. "
    "The workspace directory /workdir contains files for the task. Do NOT ask the "
    "user for more information — use your tools to discover what you need. Begin "
    "by listing /workdir and reading relevant files."
)
CURRENT_TIME = "2026-06-08T10:00:00+00:00"
TOOL_SETS = (
    "handbook_ds_all google_mail_contacts slack_core google_mail_core "
    "google_calendar_core jira_core shopify_core"
)
OLD_FILES = (
    "environment/office",
    "environment/services.json",
    "environment/operations.json",
    "environment/guide.md",
    "tests/grade.py",
    "tests/checks.json",
    "tests/seed.json",
    "tests/rubric.toml",
)
IGNORE_RUNTIME = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")


def criterion_name(task: str, legacy_id: str) -> str:
    """Goals: Return the stable uuid5 judge name for one rubric row.

    Args:
        task: Task directory name, e.g. 01-vendors.
        legacy_id: Original rubric id, e.g. BANK-01.

    Returns:
        UUID string used as judge.toml `name` and checks.json `name`.
    """
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"handbook-train/{task}:{legacy_id}"))


def adf(text: str) -> dict:
    """Goals: Wrap plain text as a Jira ADF document.

    Args:
        text: Paragraph body.

    Returns:
        ADF dict accepted by the mock Jira schema.
    """
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


def jira_user(account_id: str, display_name: str, email: str) -> dict:
    """Goals: Build one Jira user record.

    Args:
        account_id: Account id and users-map key.
        display_name: Visible name.
        email: Mail address.

    Returns:
        User dict for jira_state.json.
    """
    return {
        "accountId": account_id,
        "accountType": "atlassian",
        "displayName": display_name,
        "emailAddress": email,
        "active": True,
    }


def jira_status(status_id: str, name: str, category: str) -> dict:
    """Goals: Build one Jira status with a statusCategory.

    Args:
        status_id: Numeric id string.
        name: Status name such as Open or Hold.
        category: new, indeterminate, or done.

    Returns:
        Status dict for jira_state.json.
    """
    category_meta = {
        "new": (2, "To Do", "blue-gray"),
        "indeterminate": (4, "In Progress", "yellow"),
        "done": (3, "Done", "green"),
    }[category]
    cat_id, cat_name, color = category_meta
    return {
        "id": status_id,
        "name": name,
        "statusCategory": {
            "id": cat_id,
            "key": category,
            "name": cat_name,
            "colorName": color,
        },
    }


def jira_comment(comment_id: str, author: dict, text: str, created: str) -> dict:
    """Goals: Build one Jira comment.

    Args:
        comment_id: Numeric id string.
        author: User dict from jira_user.
        text: Comment body.
        created: ISO timestamp.

    Returns:
        Comment dict stored under comments[issue_key].
    """
    return {
        "id": comment_id,
        "author": author,
        "body": adf(text),
        "created": created,
        "updated": created,
    }


def jira_issue(
    *,
    issue_id: str,
    key: str,
    summary: str,
    description: str,
    project: dict,
    status: dict,
    reporter: dict,
    created: str,
    labels: list[str] | None = None,
) -> dict:
    """Goals: Build one Jira issue in the sample seed shape.

    Args:
        issue_id: Numeric id string.
        key: Issue key such as VEND-1.
        summary: Issue summary.
        description: Plain-text description, stored as ADF.
        project: Project dict from the seed.
        status: Status dict from jira_status.
        reporter: User dict used as reporter, creator, and assignee.
        created: ISO timestamp.
        labels: Optional label list.

    Returns:
        Issue dict keyed later by `key`.
    """
    return {
        "id": issue_id,
        "key": key,
        "fields": {
            "summary": summary,
            "description": adf(description),
            "issuetype": {
                "id": "10001",
                "name": "Task",
                "subtask": False,
                "hierarchyLevel": 0,
            },
            "project": {
                "id": project["id"],
                "key": project["key"],
                "name": project["name"],
            },
            "status": status,
            "priority": {"id": "3", "name": "Medium"},
            "assignee": reporter,
            "reporter": reporter,
            "creator": reporter,
            "created": created,
            "updated": created,
            "labels": list(labels or []),
        },
    }


def empty_slack() -> dict:
    """Goals: Return a minimal valid Slack seed.

    Returns:
        Slack state with empty users, channels, and messages.
    """
    return {"users": {}, "channels": {}, "messages": {}}


def empty_calendar() -> dict:
    """Goals: Return a minimal valid calendar seed.

    Returns:
        Calendar state with no events.
    """
    return {"events": {}}


def mailbox_seed(
    owner: str,
    owner_name: str,
    contacts: list[dict],
    emails: list[dict],
) -> dict:
    """Goals: Build a google_mail inbox.json payload.

    Args:
        owner: Mailbox address.
        owner_name: Display name.
        contacts: Contact dicts with email and name.
        emails: Email dicts in the sample schema.

    Returns:
        Mailbox seed with next_email_id set past the last numeric id.
    """
    numeric_ids = [int(item["email_id"]) for item in emails if str(item["email_id"]).isdigit()]
    next_id = (max(numeric_ids) + 1) if numeric_ids else 1
    return {
        "mailbox": {"email": owner, "name": owner_name},
        "contacts": contacts,
        "folders": [],
        "emails": emails,
        "next_email_id": next_id,
    }


def copy_runtime(task_dir: Path) -> None:
    """Goals: Copy the sample Dockerfile, base runtime, and judge runner files.

    Args:
        task_dir: Destination task directory.
    """
    env = task_dir / "environment"
    tests = task_dir / "tests"
    env.mkdir(parents=True, exist_ok=True)
    tests.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SAMPLE / "environment/Dockerfile", env / "Dockerfile")
    dest_base = env / "base"
    if dest_base.exists():
        shutil.rmtree(dest_base)
    shutil.copytree(SAMPLE / "environment/base", dest_base, ignore=IGNORE_RUNTIME)
    write_judge_runner(task_dir)


def write_judge_runner(task_dir: Path) -> None:
    """Install RewardKit and the package QC runner in the private tests directory."""
    tests = task_dir / "tests"
    shutil.copy2(SAMPLE / "tests/test.sh", tests / "test.sh")
    shutil.copy2(SAMPLE / "tests/rewardkit_opencode_agent.py", tests / "rewardkit_opencode_agent.py")
    # RewardKit treats any tests subdirectory as a nested layout and then skips
    # the root judge.toml. Point discovery at a judge-only directory so qc/
    # helpers cannot hide the rubric.
    runner = (tests / "test.sh").read_text()
    invoke = '" "$WORK_DIR" "$EVIDENCE"\n'
    setup = (
        "# RewardKit treats any tests subdirectory as a nested layout and then skips\n"
        "# the root judge.toml. Keep QC helpers out of the discovery directory.\n"
        "JUDGE_DIR=$(mktemp -d)\n"
        'cp -a "$WORK_DIR"/judge.toml "$WORK_DIR"/prompt_template.md \\\n'
        '  "$WORK_DIR"/task_prompt.txt "$WORK_DIR"/rewardkit_opencode_agent.py "$JUDGE_DIR/"\n'
        "\n"
        "python3 -P -c "
    )
    if invoke not in runner or "python3 -P -c " not in runner:
        raise RuntimeError(f"{tests / 'test.sh'} is missing the RewardKit discovery path")
    runner = runner.replace("python3 -P -c ", setup, 1)
    runner = runner.replace(invoke, '" "$JUDGE_DIR" "$EVIDENCE"\n', 1)
    (tests / "test.sh").write_text(runner)
    if task_dir.name == "01-vendors":
        shutil.copy2(ROOT / "vendor_qc.py", tests / "vendor_qc.py")
        with (tests / "test.sh").open("a") as runner:
            runner.write('\n# Retain RewardKit diagnostics and publish only the checked reward.\n'
                         'python3 -I "$WORK_DIR/vendor_qc.py" "$EVIDENCE" /logs/verifier\n')
    elif task_dir.name in {
        "02-purchasing",
        "02-purchasing-expired",
        "04-access",
        "14-conference",
        "14-conference-confirm",
        "15-repairs",
        "17-grants",
        "17-grants-window",
        "18-deposits",
        "20-meeting",
    }:
        shutil.copy2(ROOT / "handbook_qc.py", tests / "handbook_qc.py")
        dest_qc = tests / "qc"
        if dest_qc.exists():
            shutil.rmtree(dest_qc)
        shutil.copytree(ROOT / "qc", dest_qc)
        with (tests / "test.sh").open("a") as runner:
            runner.write(
                "\n# Shadow QC: write handbook-qc.json and leave the raw reward unchanged.\n"
                f'python3 -I "$WORK_DIR/handbook_qc.py" {task_dir.name} "$EVIDENCE" /logs/verifier\n'
            )
    (tests / "test.sh").chmod(0o755)


def write_xlsx(path: Path, sheets: list[dict]) -> None:
    """Goals: Write a workbook from a spec sheets list.

    Args:
        path: Destination .xlsx path.
        sheets: Sheet specs with name, columns, and rows.
    """
    workbook = Workbook()
    first = True
    for sheet in sheets:
        worksheet = workbook.active if first else workbook.create_sheet()
        first = False
        worksheet.title = sheet["name"]
        columns = sheet["columns"]
        worksheet.append(columns)
        for row in sheet["rows"]:
            values = []
            for value in row:
                values.append("" if value is None else str(value))
            worksheet.append(values)
        for column in worksheet.columns:
            for cell in column:
                cell.number_format = "@"
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)


def write_pdf(path: Path, title: str, lines: list[str]) -> None:
    """Goals: Write a simple text PDF with fpdf2.

    Args:
        path: Destination .pdf path.
        title: Document title.
        lines: Body lines.
    """
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.multi_cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", size=11)
    for line in lines:
        pdf.multi_cell(0, 6, line or " ", new_x="LMARGIN", new_y="NEXT")
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(path)


def write_workspace(task_dir: Path, source_dir: Path, spec: dict) -> None:
    """Goals: Emit initial_workspace files listed in the spec.

    Args:
        task_dir: Destination task directory.
        source_dir: _source/NN-name directory.
        spec: Loaded spec.json.
    """
    workspace = task_dir / "environment/initial_workspace"
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True)
    items = list(spec.get("workspace") or [])
    policy = spec.get("policy_html")
    if policy and not any(item.get("filename") == policy for item in items):
        items.insert(0, {"kind": "html", "filename": policy})
    for item in items:
        kind = item["kind"]
        filename = item["filename"]
        dest = workspace / filename
        if kind in {"html", "static"}:
            shutil.copy2(source_dir / filename, dest)
        elif kind == "xlsx":
            write_xlsx(dest, item["sheets"])
        elif kind == "pdf":
            write_pdf(dest, item.get("title") or filename, item.get("lines") or [])
        else:
            raise ValueError(f"Unknown workspace kind {kind!r} in {source_dir}")


def write_services(task_dir: Path, spec: dict) -> None:
    """Goals: Write initial_external_services seeds from the spec.

    Args:
        task_dir: Destination task directory.
        spec: Loaded spec.json.
    """
    services = dict(spec.get("services") or {})
    services.setdefault("slack", empty_slack())
    services.setdefault("google_calendar", empty_calendar())
    filenames = {
        "google_mail": "inbox.json",
        "jira": "jira_state.json",
        "slack": "slack.json",
        "google_calendar": "calendar_data.json",
        "shopify": "shopify_data.json",
    }
    root = task_dir / "environment/initial_external_services"
    if root.exists():
        shutil.rmtree(root)
    for name, payload in services.items():
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / filenames[name]).write_text(json.dumps(payload, indent=2) + "\n")


def write_task_toml(task_dir: Path, spec: dict) -> None:
    """Goals: Write the handbook-style task.toml for one train task.

    Args:
        task_dir: Destination task directory.
        spec: Loaded spec.json.
    """
    task = spec["task"]
    current_time = spec.get("current_time") or CURRENT_TIME
    text = f"""schema_version = "1.1"

# Retain the final state and original baselines for shared-verifier regrading.
artifacts = ["/workdir", "/data", "/initial_workspace", "/initial_data"]

[task]
name = "handbook-train/{task}"

[agent]
network_mode = "allowlist"
allowed_hosts = []
timeout_sec = 3600.0

[verifier]
timeout_sec = 6600.0

[environment]
os = "linux"
cpus = 2
memory_mb = 4096
env = {{ INPUTDIR = "/data", OUTPUTDIR = "/data", HANDBOOK_CURRENT_TIME = "{current_time}", HANDBOOK_TOOL_SETS = "{TOOL_SETS}" }}

[[environment.mcp_servers]]
name = "mcp-proxy"
transport = "streamable-http"
url = "http://localhost:8000/mcp"
"""
    (task_dir / "task.toml").write_text(text)


def write_prompts(task_dir: Path, spec: dict) -> None:
    """Goals: Write instruction, system prompt, and judge prompt files.

    Args:
        task_dir: Destination task directory.
        spec: Loaded spec.json.
    """
    instruction = spec["instruction"].rstrip() + "\n"
    system_prompt = (spec.get("system_prompt") or SYSTEM_PROMPT).rstrip() + "\n"
    (task_dir / "instruction.md").write_text(instruction)
    (task_dir / "system_prompt.md").write_text(system_prompt)
    (task_dir / "tests/task_prompt.txt").write_text(instruction)
    template = (SAMPLE / "tests/prompt_template.md").read_text()
    start = template.index("<system_context>")
    end = template.index("</original_prompt>") + len("</original_prompt>")
    guidance = SOURCE / spec.get("task", task_dir.name) / "judge_guidance.md"
    private_notes = ""
    if guidance.is_file():
        private_notes = (
            guidance.read_text().strip()
            + "\n\n## Binary response format\n\n"
            'Use the schema strings "yes" for a pass and "no" for a failure, even if '
            "a generated example shows a numeric score. Return one entry per criterion ID. "
            "In each reasoning field, cite the saved record or the scope of the search "
            "that established its absence.\n\n"
        )
        if "{criteria}" in private_notes:
            raise ValueError(f"{guidance} must not repeat the RewardKit criteria placeholder")
    replacement = (
        "<system_context>\n"
        + system_prompt.rstrip()
        + "\n</system_context>\n\n<original_prompt>\n"
        + instruction.rstrip()
        + "\n</original_prompt>"
    )
    (task_dir / "tests/prompt_template.md").write_text(
        template[:start] + private_notes + replacement + template[end:]
    )


def write_judge(task_dir: Path, spec: dict) -> list[dict]:
    """Goals: Write judge.toml and return regression check rows.

    Args:
        task_dir: Destination task directory.
        spec: Loaded spec.json.

    Returns:
        Check rows keyed by uuid for _regression/NN-name/checks.json.
    """
    task = spec["task"]
    lines = [
        "[judge]",
        'judge = "opencode"',
        'model = "openai/gpt-5.6-sol"',
        'prompt_template = "prompt_template.md"',
        "timeout = 5400",
        "",
    ]
    checks = []
    for index, criterion in enumerate(spec["criteria"]):
        name = criterion_name(task, criterion["legacy_id"])
        lines.extend(
            [
                "[[criterion]]",
                f'# sort_order = {index}; criterion_type = "{criterion["criterion_type"]}"; legacy_id = "{criterion["legacy_id"]}"',
                f'name = "{name}"',
                f'description = {json.dumps(criterion["description"])}',
                'type = "binary"',
                "",
            ]
        )
        checks.append(
            {
                "name": name,
                "legacy_id": criterion["legacy_id"],
                "check": criterion["check"],
            }
        )
    (task_dir / "tests/judge.toml").write_text("\n".join(lines))
    return checks


def copy_solution(task_dir: Path, source_dir: Path, spec: dict) -> None:
    """Goals: Copy the oracle solution into the task package.

    Args:
        task_dir: Destination task directory.
        source_dir: _source/NN-name directory.
        spec: Loaded spec.json.
    """
    if spec.get("copy_solution", True) is False:
        return
    source = source_dir / "solution"
    if not source.is_dir():
        return
    dest = task_dir / "solution"
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)
    solve = dest / "solve.sh"
    if solve.exists():
        solve.chmod(0o755)


def remove_legacy(task_dir: Path) -> None:
    """Goals: Delete office-CLI leftovers from a converted task.

    Args:
        task_dir: Task directory being converted.
    """
    for relative in OLD_FILES:
        path = task_dir / relative
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def build_task(task: str) -> None:
    """Goals: Convert one handbook-train task from its source spec.

    Args:
        task: Task directory name such as 01-vendors.
    """
    source_dir = SOURCE / task
    spec_path = source_dir / "spec.json"
    if not spec_path.is_file():
        print(f"skip {task}: missing {spec_path.relative_to(ROOT)}")
        return
    spec = json.loads(spec_path.read_text())
    spec.setdefault("task", task)
    task_dir = ROOT / task
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "tests").mkdir(exist_ok=True)
    copy_runtime(task_dir)
    write_workspace(task_dir, source_dir, spec)
    write_services(task_dir, spec)
    write_task_toml(task_dir, spec)
    write_prompts(task_dir, spec)
    checks = write_judge(task_dir, spec)
    copy_solution(task_dir, source_dir, spec)
    remove_legacy(task_dir)
    regression = REGRESSION / task
    regression.mkdir(parents=True, exist_ok=True)
    (regression / "checks.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(f"built {task}: {len(checks)} criteria")


def main(argv: list[str]) -> None:
    """Goals: Build the requested tasks, or every default NN-* directory.

    Args:
        argv: Task names. Empty means DEFAULT_TASKS.
    """
    tasks = argv or list(DEFAULT_TASKS)
    for task in tasks:
        build_task(task)


if __name__ == "__main__":
    main(sys.argv[1:])
