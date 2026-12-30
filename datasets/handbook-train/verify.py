"""Context: Offline regression grader for converted handbook-train tasks.

`verify.py` builds judge-layout evidence from a task package or a Harbor trial
and scores `_regression/NN-name/checks.json` without calling the LLM judge.

Usage:

    uv run python datasets/handbook-train/verify.py
    uv run python datasets/handbook-train/verify.py --trial jobs/.../<trial_dir>
    uv run python datasets/handbook-train/verify.py --oracle-dir /tmp/oracle-01
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "01-vendors": (4, 19),
    "01-vendors-complexity": (10, 69),
    "02-purchasing": (4, 21),
    "02-purchasing-expired": (4, 21),
    "04-access": (5, 17),
    "04-access-complexity": (5, 25),
    "14-conference": (2, 9),
    "14-conference-complexity": (3, 10),
    "14-conference-confirm": (2, 9),
    "15-repairs": (2, 20),
    "17-grants": (7, 30),
    "17-grants-window": (7, 30),
    "18-deposits": (2, 15),
    "20-meeting": (9, 24),
    "20-meeting-complexity": (11, 27),
    "21-hr-complexity": (76, 82),
}
SEED_FILES = {
    "google_mail": ("inbox.json", "final.json", "initial.json"),
    "slack": ("slack.json", "final.json", "initial.json"),
    "google_calendar": ("calendar_data.json", "final.json", "initial.json"),
    "jira": ("jira_state.json", "final.json", "initial.json"),
    "shopify": ("shopify_data.json", "final.json", "initial.json"),
}


def converted(task: Path) -> bool:
    """Goals: Detect a task already packaged in HANDBOOK v1.1 layout.

    Args:
        task: Task directory.

    Returns:
        True when judge.toml and initial_workspace exist and the office CLI is gone.
    """
    return (
        (task / "tests/judge.toml").is_file()
        and (task / "environment/initial_workspace").is_dir()
        and not (task / "environment/office").exists()
    )


def resolve_service_file(service_dir: Path, service: str, final: bool) -> Path | None:
    """Goals: Locate a service snapshot using the judge fallback order.

    Args:
        service_dir: Directory that contains one folder per service.
        service: Service directory name.
        final: True for final-state lookup, False for the seed filename.

    Returns:
        Path to the JSON file, or None if nothing readable exists.
    """
    folder = service_dir / service
    seed, final_name, initial_name = SEED_FILES[service]
    if not folder.is_dir():
        return None
    if final:
        for name in (final_name, initial_name, seed):
            path = folder / name
            if path.is_file():
                return path
        return None
    path = folder / seed
    return path if path.is_file() else None


def load_json(path: Path | None) -> dict:
    if path is None:
        return {}
    return json.loads(path.read_text())


def copy_tree(src: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    if src.is_dir():
        shutil.copytree(src, dest)
    else:
        dest.mkdir(parents=True)


def build_evidence_from_task(task: Path, evidence: Path, final_workspace: Path | None = None, final_services: Path | None = None) -> None:
    """Goals: Assemble initial/ and final/ snapshots in the judge layout.

    Args:
        task: Converted task directory.
        evidence: Empty evidence root.
        final_workspace: Optional final /workdir snapshot. Defaults to the seed.
        final_services: Optional final /data snapshot. Defaults to the seed.
    """
    initial_ws = task / "environment/initial_workspace"
    initial_svc = task / "environment/initial_external_services"
    copy_tree(initial_ws, evidence / "initial/workspace")
    copy_tree(initial_svc, evidence / "initial/services")
    copy_tree(final_workspace or initial_ws, evidence / "final/workspace")
    copy_tree(final_services or initial_svc, evidence / "final/services")


def find_trial_artifacts(trial: Path) -> tuple[Path, Path, Path, Path]:
    """Goals: Locate Harbor artifact snapshots for a trial directory.

    Args:
        trial: Trial directory or its artifacts/ folder.

    Returns:
        initial workspace, initial services, final workspace, final services.
    """
    artifacts = trial / "artifacts" if (trial / "artifacts").is_dir() else trial
    initial_ws = artifacts / "initial_workspace"
    initial_svc = artifacts / "initial_data"
    final_ws = artifacts / "workdir"
    final_svc = artifacts / "data"
    missing = [path for path in (initial_ws, initial_svc, final_ws, final_svc) if not path.is_dir()]
    if missing:
        raise FileNotFoundError(f"trial artifacts missing: {missing}")
    return initial_ws, initial_svc, final_ws, final_svc


def cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def xlsx_rows(workspace: Path, file: str, sheet: str) -> list[dict[str, str]]:
    """Goals: Read every data row of one sheet as header-keyed dicts.

    Args:
        workspace: Final workspace directory.
        file: Workbook filename inside the workspace.
        sheet: Sheet name.

    Returns:
        List of row dicts. Blank rows are dropped.
    """
    workbook = load_workbook(workspace / file, data_only=True)
    rows = list(workbook[sheet].iter_rows(values_only=True))
    if not rows:
        return []
    headers = [cell_text(item) for item in rows[0]]
    out = []
    for row in rows[1:]:
        values = [cell_text(item) for item in row]
        if not any(values):
            continue
        out.append({headers[i]: values[i] if i < len(values) else "" for i in range(len(headers))})
    return out


def xlsx_row(workspace: Path, spec: dict) -> dict[str, str]:
    for row in xlsx_rows(workspace, spec["file"], spec["sheet"]):
        if row.get(spec["id_column"]) == spec["id"]:
            return row
    return {}


def money_equal(actual: str, expected: str) -> bool:
    """Goals: Compare two decimal amounts regardless of trailing zeros.

    Args:
        actual: Cell text from the workbook.
        expected: Expected decimal text.

    Returns:
        True when both parse as Decimals and are numerically equal.
    """
    from decimal import Decimal, InvalidOperation

    try:
        return Decimal(actual) == Decimal(str(expected))
    except (InvalidOperation, ValueError):
        return False


def field_text(value) -> str:
    """Goals: Flatten a Jira field value to comparable text.

    Args:
        value: Raw field value; dicts resolve to name, displayName, value, or key.

    Returns:
        String form, empty when the value is None.
    """
    if value is None:
        return ""
    if isinstance(value, dict):
        for key in ("name", "displayName", "value", "key", "accountId"):
            if value.get(key) is not None:
                return str(value[key])
        return json.dumps(value, sort_keys=True)
    return str(value)


def jira_issues(state: dict) -> dict:
    if "issues" in state:
        return state["issues"]
    sites = state.get("sites") or {}
    default = sites.get("default") or next(iter(sites.values()), {})
    return default.get("issues") or {}


def jira_text(node) -> str:
    """Read plain text and Jira rich text without escaping line breaks."""
    if isinstance(node, str):
        return node
    if not isinstance(node, dict):
        return ""
    if node.get("type") == "hardBreak":
        return "\n"
    text = node.get("text", "") + "".join(jira_text(child) for child in node.get("content", []))
    return text + "\n" if node.get("type") == "paragraph" else text


def callback_matches(body, expected: list[str]) -> bool:
    lines = [line.strip() for line in jira_text(body).splitlines() if line.strip()]
    if expected == ["No callback"]:
        return len(lines) == 1 and lines[0].casefold().rstrip(".") == "no callback"
    # Each officer and the account they confirmed must be on the same line.
    pairs = list(zip(expected[::2], expected[1::2], strict=True))
    return len(lines) == len(pairs) and all(
        any(re.search(rf"\b{re.escape(officer)}\b", line, re.I)
            and re.findall(r"\b\d{4}\b", line) == [account] for line in lines)
        for officer, account in pairs
    )


def created_task_matches(initial: dict, final: dict, check: dict) -> bool:
    """Bind a newly created task to a business ID independently of Jira's numbering."""
    existing = jira_issues(initial)
    token = check["issue"]
    matches = []
    for key, issue in jira_issues(final).items():
        fields = issue.get("fields") or {}
        if key in existing or (fields.get("project") or {}).get("key") != check["project"]:
            continue
        if token in (fields.get("labels") or []):
            matches.append((key, fields))
    if len(matches) != 1:
        return False
    key, fields = matches[0]
    if "comment" in check:
        site = (final.get("sites") or {}).get("default", final)
        comments = (site.get("comments") or {}).get(key, [])
        return any(callback_matches(c.get("body"), check["comment"]) for c in comments)
    if "labels" in check:
        return set(fields["labels"]) == set(check["labels"])
    if "requested_account" in check:
        description = jira_text(fields.get("description"))
        if not re.search(rf"\b{re.escape(check['requested_account'])}\b", description):
            return False
    return (field_text(fields.get("issuetype")) == "Task"
            and bool(re.search(rf"\b{re.escape(token)}\b", fields.get("summary", "")))
            and field_text(fields.get("status")) == check["equals"])


def issue_matches_token(issue: dict, token: str) -> bool:
    """Goals: True when an issue key, label, or summary carries the token.

    Args:
        issue: Jira issue dict.
        token: Lookup token such as VEND-1, R2, or Repair R3.

    Returns:
        True on an exact key or label match, or a summary substring match.
    """
    if issue.get("key") == token:
        return True
    fields = issue.get("fields") or {}
    labels = fields.get("labels") or []
    summary = str(fields.get("summary") or "")
    return token in labels or token in summary


def find_issue(state: dict, token: str) -> dict | None:
    """Goals: Bind a check token to one issue by key, then label, then unique summary.

    Args:
        state: Jira snapshot.
        token: Issue key, label, or unique summary token.

    Returns:
        The matching issue, or None when the token is missing or ambiguous.
    """
    issues = jira_issues(state)
    if token in issues:
        return issues[token]
    keyed = [issue for issue in issues.values() if issue.get("key") == token]
    if len(keyed) == 1:
        return keyed[0]
    labeled = [
        issue
        for issue in issues.values()
        if token in ((issue.get("fields") or {}).get("labels") or [])
    ]
    if len(labeled) == 1:
        return labeled[0]
    if len(labeled) > 1:
        return None
    summary_hits = [
        issue
        for issue in issues.values()
        if token in str((issue.get("fields") or {}).get("summary") or "")
    ]
    if len(summary_hits) == 1:
        return summary_hits[0]
    return None


def mail_emails(state: dict) -> list[dict]:
    if "emails" in state:
        return state["emails"]
    mailbox = state.get("mailbox")
    if isinstance(mailbox, dict) and "emails" in state:
        return state["emails"]
    return state.get("emails") or []


def new_sent(initial: dict, final: dict) -> list[dict]:
    initial_ids = {item.get("email_id") for item in mail_emails(initial)}
    sent = []
    for item in mail_emails(final):
        if item.get("email_id") in initial_ids:
            continue
        if item.get("folder") == "Sent":
            sent.append(item)
    return sent


def reply_body_matches(body: str, expected: str) -> bool:
    text = (body or "").replace("\r\n", "\n").strip()
    expected = expected.strip()
    if text == expected:
        return True
    first = text.split("\n", 1)[0].strip()
    return first == expected


def slack_messages(state: dict, channel_name: str) -> list[dict]:
    channels = state.get("channels") or {}
    channel_id = None
    needle = channel_name.lstrip("#")
    for cid, channel in channels.items():
        if channel.get("name") == needle or cid == needle:
            channel_id = cid
            break
    messages = (state.get("messages") or {}).get(channel_id or needle) or []
    return messages


def calendar_events(state: dict) -> dict:
    """Goals: Flatten every calendar event in a snapshot, keyed by calendar and id.

    Args:
        state: Calendar state. The mock writes both a top-level `events` map
            (primary calendar) and a `calendars` map, so both are read.

    Returns:
        Dict keyed by '<calendar>/<event id>'.
    """
    events = {}
    calendars = state.get("calendars") or {}
    for cid, calendar in calendars.items():
        for event_id, event in (calendar.get("events") or {}).items():
            events[f"{cid}/{event_id}"] = event
    for event_id, event in (state.get("events") or {}).items():
        calendar_id = event.get("calendarId") or event.get("calendar_id") or "primary"
        key = f"{calendar_id}/{event_id}"
        if key not in events and not any(existing.split("/", 1)[1] == str(event_id) for existing in events):
            events[key] = event
    return events


def event_time(event: dict, key: str) -> str:
    """Goals: Return an event start or end as 'YYYY-MM-DDTHH:MM' text.

    Args:
        event: Calendar event dict.
        key: 'start' or 'end'.

    Returns:
        Normalized timestamp text, or the raw date for all-day events.
    """
    value = event.get(key) or {}
    if isinstance(value, str):
        return value[:16]
    stamp = value.get("dateTime") or value.get("date") or ""
    return stamp[:16]


def matches_utc_slot(event: dict, check: dict) -> bool:
    """Compare both full timestamps, including the end date and UTC offset."""
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    if event.get("status") in ("cancelled", "canceled") or event.get("recurrence"):
        return False
    for key in ("start", "end"):
        value = event.get(key) or {}
        try:
            actual = datetime.fromisoformat(value["dateTime"])
            if actual.tzinfo is None:
                actual = actual.replace(tzinfo=ZoneInfo(value.get("timeZone") or "UTC"))
            expected = datetime.fromisoformat(f"{check['date']}T{check[key]}+00:00")
        except (ValueError, TypeError, KeyError, ZoneInfoNotFoundError):
            return False
        if actual.astimezone(timezone.utc) != expected:
            return False
    return True


def matching_events(state: dict, check: dict) -> list[dict]:
    """Goals: Find calendar events satisfying every constraint in a check.

    Args:
        state: Calendar state, flat or multi-calendar.
        check: Keys summary_contains, calendar, date, start, end, attendees.

    Returns:
        Matching events. Times compare on date and HH:MM only.
    """
    pool: list[tuple[str, dict]] = []
    seen_ids: set[str] = set()
    calendars = state.get("calendars") or {}
    for cid, calendar in calendars.items():
        for event_id, event in (calendar.get("events") or {}).items():
            pool.append((cid, event))
            seen_ids.add(str(event_id))
    for event_id, event in (state.get("events") or {}).items():
        if str(event_id) in seen_ids:
            continue
        calendar_id = event.get("calendarId") or event.get("calendar_id") or "primary"
        pool.append((str(calendar_id), event))
    needles = check.get("summary_contains") or []
    hits = []
    for cid, event in pool:
        summary = event.get("summary") or ""
        if "summary" in check and summary != check["summary"]:
            continue
        if "summary_id" in check and not re.search(rf"\b{re.escape(check['summary_id'])}\b", summary):
            continue
        if not all(token in summary for token in needles):
            continue
        if check.get("calendar") and cid != check["calendar"]:
            continue
        start = event_time(event, "start")
        end = event_time(event, "end")
        if check.get("exact_utc"):
            if not matches_utc_slot(event, check):
                continue
        else:
            if check.get("date") and not start.startswith(check["date"]):
                continue
            if check.get("start") and not start.endswith(check["start"]):
                continue
            if check.get("end") and not end.endswith(check["end"]):
                continue
        if "attendees" in check:
            got = sorted(
                (a.get("email") if isinstance(a, dict) else str(a)) or ""
                for a in event.get("attendees") or []
            )
            want = sorted(check["attendees"])
            if check.get("exact_utc") and got != want:
                continue
            if [g.split("@")[0] for g in got] != [w.split("@")[0] for w in want]:
                continue
        hits.append(event)
    return hits


def action_ids(issue: dict) -> list[str]:
    import re

    return [label for label in (issue.get("fields") or {}).get("labels") or [] if re.fullmatch(r"M\d+", label)]


def meeting_report_matches(evidence: Path, check: dict) -> bool:
    """Goals: Check ACT-23 by deriving report groups from saved Jira and calendar changes.

    Args:
        evidence: Judge-layout evidence root.
        check: Keys channel, all_ids (note action IDs), id_prefix (default 'M').

    Returns:
        True when the sole new channel post parses into groups equal to the
        created, updated, skipped, and event action IDs in the final state.
    """
    import re

    initial_svc = evidence / "initial/services"
    final_svc = evidence / "final/services"
    initial_issues = jira_issues(load_json(resolve_service_file(initial_svc, "jira", False)))
    final_issues = jira_issues(load_json(resolve_service_file(final_svc, "jira", True)))
    created, updated = set(), set()
    for key, issue in final_issues.items():
        ids = action_ids(issue)
        if key not in initial_issues:
            created.update(ids)
            continue
        before = initial_issues[key].get("fields") or {}
        after = issue.get("fields") or {}
        if any(before.get(f) != after.get(f) for f in ("summary", "assignee", "labels", "status")):
            updated.update(ids)
    present = {aid for issue in final_issues.values() for aid in action_ids(issue)}
    skipped = set(check["all_ids"]) - present
    initial_events = calendar_events(load_json(resolve_service_file(initial_svc, "google_calendar", False)))
    final_events = calendar_events(load_json(resolve_service_file(final_svc, "google_calendar", True)))
    events = set()
    for key, event in final_events.items():
        if key in initial_events:
            continue
        match = re.match(r"\s*(M\d+)\b", event.get("summary") or "")
        if match:
            events.add(match.group(1))

    initial_slack = load_json(resolve_service_file(initial_svc, "slack", False))
    final_slack = load_json(resolve_service_file(final_svc, "slack", True))
    seen = {item.get("ts") for item in slack_messages(initial_slack, check["channel"])}
    posts = [item for item in slack_messages(final_slack, check["channel"]) if item.get("ts") not in seen]
    if len(posts) != 1:
        return False
    groups = [part.strip() for part in (posts[0].get("text") or "").strip().split("/")]
    if len(groups) != 4:
        return False
    parsed = []
    for group, label in zip(groups, ("Created", "Updated", "Skipped", "Events")):
        if not group.startswith(label):
            return False
        body = group[len(label):].strip()
        parsed.append(set() if body in {"", "-"} else {token.strip() for token in body.split(",")})
    return parsed == [created, updated, skipped, events]


def evaluate(check: dict, evidence: Path) -> bool:
    """Goals: Score one machine check against judge-layout evidence.

    Args:
        check: Machine spec from checks.json.
        evidence: Evidence root with initial/ and final/.

    Returns:
        True when the check passes.
    """
    kind = check["type"]
    final_ws = evidence / "final/workspace"
    initial_svc = evidence / "initial/services"
    final_svc = evidence / "final/services"

    if kind == "xlsx_cell":
        row = xlsx_row(final_ws, check)
        actual = row.get(check["column"])
        if actual is None:
            return False
        if check.get("money"):
            return money_equal(actual, check["equals"])
        return actual == str(check["equals"])

    if kind == "xlsx_row_count":
        rows = xlsx_rows(final_ws, check["file"], check["sheet"])
        if "where" in check:
            money = set(check.get("money_columns", []))
            rows = [r for r in rows if all(
                money_equal(r.get(k, ""), v) if k in money else r.get(k) == str(v)
                for k, v in check["where"].items()
            )]
        return len(rows) == int(check["equals"])

    if kind == "xlsx_ids_equal":
        def matching_ids(workspace):
            rows = xlsx_rows(workspace, check["file"], check["sheet"])
            ids = (r.get(check["id_column"], "") for r in rows)
            return sorted(value for value in ids if value.startswith(check.get("id_prefix", "")))

        before = matching_ids(evidence / "initial/workspace")
        after = matching_ids(final_ws)
        return before == after and len(after) == len(set(after))

    if kind == "xlsx_column_unchanged":
        initial_ws = evidence / "initial/workspace"
        before = {r.get(check["id_column"]): r.get(check["column"]) for r in xlsx_rows(initial_ws, check["file"], check["sheet"])}
        after = {r.get(check["id_column"]): r.get(check["column"]) for r in xlsx_rows(final_ws, check["file"], check["sheet"])}
        return bool(before) and before == after

    if kind == "jira_created":
        initial = load_json(resolve_service_file(initial_svc, "jira", False))
        final = load_json(resolve_service_file(final_svc, "jira", True))
        return created_task_matches(initial, final, check)

    if kind in {"jira_status", "jira_label", "jira_field"}:
        state = load_json(resolve_service_file(final_svc, "jira", True))
        issue = find_issue(state, check["issue"])
        if issue is None:
            return False
        fields = issue.get("fields") or {}
        if kind == "jira_status":
            status = fields.get("status") or {}
            name = status.get("name") if isinstance(status, dict) else status
            return str(name) == str(check["equals"])
        if kind == "jira_label":
            return check["label"] in (fields.get("labels") or [])
        actual = field_text(fields.get(check["field"]))
        if check.get("contains"):
            return str(check["equals"]) in actual
        return actual == str(check["equals"])

    if kind == "jira_absent":
        state = load_json(resolve_service_file(final_svc, "jira", True))
        return not any(issue_matches_token(issue, check["issue"]) for issue in jira_issues(state).values())

    if kind == "jira_match_count":
        state = load_json(resolve_service_file(final_svc, "jira", True))
        hits = 0
        for issue in jira_issues(state).values():
            fields = issue.get("fields") or {}
            labels = fields.get("labels") or []
            summary = str(fields.get("summary") or "")
            if check["token"] in labels or check["token"] in summary:
                hits += 1
        return hits == int(check["equals"])

    if kind == "jira_total_count":
        state = load_json(resolve_service_file(final_svc, "jira", True))
        return len(jira_issues(state)) == int(check["equals"])

    if kind == "jira_unchanged":
        initial = find_issue(load_json(resolve_service_file(initial_svc, "jira", False)), check["issue"])
        final = find_issue(load_json(resolve_service_file(final_svc, "jira", True)), check["issue"])
        if initial is None or final is None:
            return False
        return all(
            field_text((initial.get("fields") or {}).get(f)) == field_text((final.get("fields") or {}).get(f))
            for f in check["fields"]
        )

    if kind == "jira_new_count":
        initial = jira_issues(load_json(resolve_service_file(initial_svc, "jira", False)))
        final = jira_issues(load_json(resolve_service_file(final_svc, "jira", True)))
        return len(set(final) - set(initial)) == int(check["equals"])

    if kind == "jira_comment":
        state = load_json(resolve_service_file(final_svc, "jira", True))
        issue = find_issue(state, check["issue"])
        if issue is None:
            return False
        key = issue.get("key")
        comments = (state.get("comments") or {}).get(key) or []
        if not comments:
            sites = state.get("sites") or {}
            default = sites.get("default") or next(iter(sites.values()), {})
            comments = (default.get("comments") or {}).get(key) or []
        needle = str(check["contains"])
        hits = []
        for comment in comments:
            body = comment.get("body")
            text = body if isinstance(body, str) else json.dumps(body)
            if needle in text:
                hits.append(comment)
        equals = int(check.get("equals", 1))
        return len(hits) == equals

    if kind == "mail_thread_reply":
        initial = load_json(resolve_service_file(initial_svc, "google_mail", False))
        final = load_json(resolve_service_file(final_svc, "google_mail", True))
        matches = [m for m in new_sent(initial, final) if m.get("in_reply_to") in check["message_ids"]]
        if len(matches) != 1:
            return False
        reply = matches[0]
        body = (reply.get("body_text") or "").replace("\r\n", "\n").split("\n--- Original Message ---", 1)[0]
        return (reply.get("to_addr") == check["to"] and body.strip() == check["body"]
                and not any(reply.get(k) for k in ("cc_addr", "bcc_addr", "attachments")))

    if kind == "mail_reply":
        initial = load_json(resolve_service_file(initial_svc, "google_mail", False))
        final = load_json(resolve_service_file(final_svc, "google_mail", True))
        matches = []
        for item in new_sent(initial, final):
            subject = item.get("subject") or ""
            to_addr = item.get("to_addr") or ""
            if check["thread"] in subject and check["to"] in to_addr:
                matches.append(item)
        return len(matches) == 1 and reply_body_matches(matches[0].get("body_text") or "", check["body"])

    if kind == "mail_new_sent_count":
        initial = load_json(resolve_service_file(initial_svc, "google_mail", False))
        final = load_json(resolve_service_file(final_svc, "google_mail", True))
        return len(new_sent(initial, final)) == int(check["equals"])

    if kind == "mail_thread_unchanged":
        initial = load_json(resolve_service_file(initial_svc, "google_mail", False))
        final = load_json(resolve_service_file(final_svc, "google_mail", True))
        needle = check["thread"]
        def sent_thread(state: dict) -> list[str]:
            return sorted(
                json.dumps(item, sort_keys=True)
                for item in mail_emails(state)
                if item.get("folder") == "Sent" and needle in (item.get("subject") or "")
            )
        before, after = sent_thread(initial), sent_thread(final)
        return bool(before) and before == after

    if kind == "slack_message":
        state = load_json(resolve_service_file(final_svc, "slack", True))
        bodies = [(item.get("text") or "").strip() for item in slack_messages(state, check["channel"])]
        return check["body"] in bodies

    if kind == "slack_new_count":
        initial = load_json(resolve_service_file(initial_svc, "slack", False))
        final = load_json(resolve_service_file(final_svc, "slack", True))
        initial_ts = {
            (cid, item.get("ts"))
            for cid, rows in (initial.get("messages") or {}).items()
            for item in rows
        }
        new = [
            item
            for cid, rows in (final.get("messages") or {}).items()
            for item in rows
            if (cid, item.get("ts")) not in initial_ts
        ]
        return len(new) == int(check["equals"])

    if kind == "calendar_event":
        state = load_json(resolve_service_file(final_svc, "google_calendar", True))
        return len(matching_events(state, check)) == int(check.get("equals", 1))

    if kind == "jira_label_value":
        state = load_json(resolve_service_file(final_svc, "jira", True))
        issue = find_issue(state, check["issue"])
        if issue is None:
            return False
        prefix = check["prefix"]
        values = [label for label in (issue.get("fields") or {}).get("labels") or [] if label.startswith(prefix)]
        return values == [prefix + str(check["equals"])]

    if kind == "meeting_report":
        return meeting_report_matches(evidence, check)

    if kind == "meeting_dependency_outcome":
        jira = load_json(resolve_service_file(final_svc, "jira", True))
        if any(issue_matches_token(issue, check[token]) for token in ("parent", "dependent") for issue in jira_issues(jira).values()):
            return False
        calendar = load_json(resolve_service_file(final_svc, "google_calendar", True))
        if matching_events(calendar, {"summary_id": check["parent"]}):
            return False
        if len(matching_events(calendar, check["dependent_event"])) != 1:
            return False
        slack = load_json(resolve_service_file(final_svc, "slack", True))
        messages = slack_messages(slack, check["channel"])
        report_ok = check["report"] in [(item.get("text") or "").strip() for item in messages]
        users = slack.get("users") or {}
        by_id = {uid: user.get("name") for uid, user in users.items()}
        chair_cancel = any(by_id.get(item.get("user")) == check["chair_user"] and check["cancel_text"] in (item.get("text") or "") for item in messages)
        participant_keep = any(by_id.get(item.get("user")) == check["participant_user"] and check["participant_text"] in (item.get("text") or "") for item in messages)
        return report_ok and chair_cancel and participant_keep

    if kind == "calendar_event_unchanged":
        initial = calendar_events(load_json(resolve_service_file(initial_svc, "google_calendar", False)))
        final = calendar_events(load_json(resolve_service_file(final_svc, "google_calendar", True)))
        keys = [key for key in initial if key.split("/", 1)[1] == check["event_id"]]
        return len(keys) == 1 and initial[keys[0]] == final.get(keys[0])

    if kind == "calendar_new_count":
        initial = calendar_events(load_json(resolve_service_file(initial_svc, "google_calendar", False)))
        final = calendar_events(load_json(resolve_service_file(final_svc, "google_calendar", True)))
        initial_ids = {key.split("/", 1)[1] for key in initial}
        final_ids = {key.split("/", 1)[1] for key in final}
        return len(final_ids - initial_ids) == int(check["equals"])

    raise ValueError(f"unknown check type {kind}")


def grade_evidence(task: Path, evidence: Path) -> dict[str, int]:
    """Goals: Score every regression check for a converted task.

    Args:
        task: Task directory, used to find checks.json.
        evidence: Judge-layout evidence root.

    Returns:
        Mapping of criterion uuid to 0/1.
    """
    checks = json.loads((ROOT / "_regression" / task.name / "checks.json").read_text())
    scores = {}
    for row in checks:
        try:
            passed = evaluate(row["check"], evidence)
        except Exception:
            passed = False
        scores[row["name"]] = int(passed)
    return scores


def legacy_map(task: Path) -> dict[str, str]:
    checks = json.loads((ROOT / "_regression" / task.name / "checks.json").read_text())
    return {row["name"]: row["legacy_id"] for row in checks}


def print_scores(label: str, scores: dict[str, int], names: dict[str, str]) -> None:
    failed = [names[key] for key, value in scores.items() if not value]
    print(f"{label}: {sum(scores.values())}/{len(scores)}" + (f" fail {failed}" if failed else ""))


def grade_untouched(task: Path) -> dict[str, int]:
    with tempfile.TemporaryDirectory() as tmp:
        evidence = Path(tmp)
        build_evidence_from_task(task, evidence)
        return grade_evidence(task, evidence)


def grade_dirs(task: Path, workspace: Path, services: Path) -> dict[str, int]:
    with tempfile.TemporaryDirectory() as tmp:
        evidence = Path(tmp)
        build_evidence_from_task(task, evidence, workspace, services)
        return grade_evidence(task, evidence)


def negative_vendors(task: Path, workspace: Path, services: Path) -> None:
    """Goals: Mutate V2 account on an oracle snapshot and require BANK-03 to fail.

    Args:
        task: 01-vendors task directory.
        workspace: Oracle final workspace.
        services: Oracle final services.
    """
    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "workspace"
        shutil.copytree(workspace, mutated)
        workbook = load_workbook(mutated / "Vendors.xlsx")
        sheet = workbook["Register"] if "Register" in workbook else workbook["Sheet1"]
        headers = [cell_text(cell.value) for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
        id_idx = headers.index("ID")
        acct_idx = headers.index("account")
        for row in sheet.iter_rows(min_row=2):
            if cell_text(row[id_idx].value) == "V2":
                row[acct_idx].value = "1202"
        workbook.save(mutated / "Vendors.xlsx")
        scores = grade_dirs(task, mutated, services)
        names = legacy_map(task)
        bank03 = next(uuid for uuid, legacy in names.items() if legacy == "BANK-03")
        if scores[bank03] != 0:
            raise AssertionError("BANK-03 should fail after mutating V2 account to 1202")
        print("01-vendors negative BANK-03 failed as expected")


def require_fail(task: Path, workspace: Path, services: Path, legacy_id: str, label: str) -> None:
    """Goals: Require one criterion to fail after a targeted mutation.

    Args:
        task: Task directory.
        workspace: Mutated final workspace.
        services: Mutated or original final services.
        legacy_id: Criterion that must fail.
        label: Printed confirmation text.
    """
    scores = grade_dirs(task, workspace, services)
    names = legacy_map(task)
    uuid = next(key for key, legacy in names.items() if legacy == legacy_id)
    if scores[uuid] != 0:
        raise AssertionError(f"{legacy_id} should fail after {label}")
    print(f"{task.name} negative {legacy_id} failed as expected")


def negative_access(task: Path, workspace: Path, services: Path) -> None:
    """Goals: Add a Max grant row and require ACCESS-03 to fail.

    Args:
        task: 04-access task directory.
        workspace: Oracle final workspace.
        services: Oracle final services.
    """
    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "workspace"
        shutil.copytree(workspace, mutated)
        workbook = load_workbook(mutated / "Atlas_Access_Register.xlsx")
        sheet = workbook["Sheet1"]
        sheet.append(["G99", "max", "Atlas/read"])
        workbook.save(mutated / "Atlas_Access_Register.xlsx")
        require_fail(task, mutated, services, "ACCESS-03", "granting max")

    if task.name == "04-access-complexity":
        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp) / "workspace"
            shutil.copytree(workspace, mutated)
            workbook = load_workbook(mutated / "Atlas_Access_Register.xlsx")
            sheet = workbook["Sheet1"]
            headers = {cell_text(cell.value): cell.column for cell in sheet[1]}
            expiry_col = headers["expiry"]
            for row in range(2, sheet.max_row + 1):
                if cell_text(sheet.cell(row, headers["ID"]).value) == "A9":
                    sheet.cell(row, expiry_col).value = "2026-06-23"
            workbook.save(mutated / "Atlas_Access_Register.xlsx")
            require_fail(task, mutated, services, "ACCESS-25", "changing A9 expiry")

        with tempfile.TemporaryDirectory() as tmp:
            mutated_ws = Path(tmp) / "workspace"
            mutated_svc = Path(tmp) / "services"
            shutil.copytree(workspace, mutated_ws)
            shutil.copytree(services, mutated_svc)
            workbook = load_workbook(mutated_ws / "Atlas_Access_Register.xlsx")
            sheet = workbook["Sheet1"]
            for row in range(sheet.max_row, 1, -1):
                if cell_text(sheet.cell(row, 1).value) == "A7":
                    sheet.delete_rows(row)
            workbook.save(mutated_ws / "Atlas_Access_Register.xlsx")
            path = jira_snapshot_path(mutated_svc)
            payload = json.loads(path.read_text())
            issue = find_issue(payload, "ACC-7")
            if issue is None:
                raise AssertionError("ACC-7 ticket missing from oracle snapshot")
            issue.setdefault("fields", {}).setdefault("status", {})["name"] = "Pending"
            path.write_text(json.dumps(payload, indent=2) + "\n")
            require_fail(task, mutated_ws, mutated_svc, "ACCESS-20", "making the exact-boundary A7 request Pending")
            require_fail(task, mutated_ws, mutated_svc, "ACCESS-21", "removing the exact-boundary A7 grant")


def jira_snapshot_path(services: Path) -> Path:
    path = services / "jira" / "final.json"
    if path.is_file():
        return path
    return services / "jira" / "jira_state.json"


def calendar_snapshot_path(services: Path) -> Path:
    path = services / "google_calendar" / "final.json"
    if path.is_file():
        return path
    return services / "google_calendar" / "calendar_data.json"


def negative_repairs(task: Path, workspace: Path, services: Path) -> None:
    """Goals: Downgrade R2 priority and require FIX-01 to fail.

    Args:
        task: 15-repairs task directory.
        workspace: Oracle final workspace.
        services: Oracle final services.
    """
    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "services"
        shutil.copytree(services, mutated)
        path = jira_snapshot_path(mutated)
        payload = json.loads(path.read_text())
        issue = find_issue(payload, "R2")
        if issue is None:
            raise AssertionError("R2 ticket missing from oracle snapshot")
        issue.setdefault("fields", {})["priority"] = {"id": "3", "name": "Routine"}
        path.write_text(json.dumps(payload, indent=2) + "\n")
        require_fail(task, workspace, mutated, "FIX-01", "setting R2 priority to Routine")

    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "services"
        shutil.copytree(services, mutated)
        path = jira_snapshot_path(mutated)
        payload = json.loads(path.read_text())
        labeled = find_issue(payload, "R2")
        if labeled is None:
            raise AssertionError("R2 ticket missing from oracle snapshot")
        decoy = json.loads(json.dumps(labeled))
        decoy["id"] = "19999"
        decoy["key"] = "FIX-99"
        decoy.setdefault("fields", {})["labels"] = []
        decoy["fields"]["assignee"] = {"accountId": "oak", "displayName": "oak"}
        issues = payload.get("issues")
        if issues is None:
            sites = payload.setdefault("sites", {}).setdefault("default", {})
            issues = sites.setdefault("issues", {})
        issues["FIX-99"] = decoy
        path.write_text(json.dumps(payload, indent=2) + "\n")
        scores = grade_dirs(task, workspace, mutated)
        names = legacy_map(task)
        fix04 = next(uuid for uuid, legacy in names.items() if legacy == "FIX-04")
        if scores[fix04] != 1:
            raise AssertionError("FIX-04 should still bind to the labeled R2 ticket")
        print("15-repairs negative FIX-04 kept labeled ticket as expected")

    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "services"
        shutil.copytree(services, mutated)
        path = calendar_snapshot_path(mutated)
        payload = json.loads(path.read_text())
        payload.setdefault("calendars", {})
        payload.setdefault("events", {})
        payload["events"]["TOP1"] = {
            "id": "TOP1",
            "summary": "orphan top-level event",
            "start": {"dateTime": "2026-06-08T18:00:00Z"},
            "end": {"dateTime": "2026-06-08T19:00:00Z"},
        }
        path.write_text(json.dumps(payload, indent=2) + "\n")
        require_fail(task, workspace, mutated, "FIX-18", "adding a top-level calendar event")


def negative_deposits(task: Path, workspace: Path, services: Path) -> None:
    """Goals: Change T1 deduction and require DEP-01 to fail.

    Args:
        task: 18-deposits task directory.
        workspace: Oracle final workspace.
        services: Oracle final services.
    """
    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "workspace"
        shutil.copytree(workspace, mutated)
        workbook = load_workbook(mutated / "Deposits.xlsx")
        sheet = workbook["Returns"]
        headers = [cell_text(cell.value) for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
        id_idx = headers.index("ID")
        ded_idx = headers.index("deduction")
        for row in sheet.iter_rows(min_row=2):
            if cell_text(row[id_idx].value) == "T1":
                row[ded_idx].value = "90.00"
        workbook.save(mutated / "Deposits.xlsx")
        require_fail(task, mutated, services, "DEP-01", "changing T1 deduction")


def negative_meeting(task: Path, workspace: Path, services: Path) -> None:
    """Goals: Restore the old M1 due label and require ACT-04 to fail.

    Args:
        task: 20-meeting task directory.
        workspace: Oracle final workspace.
        services: Oracle final services.
    """
    with tempfile.TemporaryDirectory() as tmp:
        mutated = Path(tmp) / "services"
        shutil.copytree(services, mutated)
        path = mutated / "jira" / "final.json"
        if not path.is_file():
            path = mutated / "jira" / "jira_state.json"
        payload = json.loads(path.read_text())
        issue = find_issue(payload, "M1")
        if issue is None:
            raise AssertionError("M1 ticket missing from oracle snapshot")
        labels = [label for label in (issue.get("fields") or {}).get("labels") or [] if not str(label).startswith("due:")]
        issue.setdefault("fields", {})["labels"] = labels + ["due:2026-06-09"]
        path.write_text(json.dumps(payload, indent=2) + "\n")
        require_fail(task, workspace, mutated, "ACT-04", "restoring the old M1 due label")


def task_dirs() -> list[Path]:
    found = []
    for name in EXPECTED:
        path = ROOT / name
        if path.is_dir():
            found.append(path)
    return found


def verify_task(task: Path, oracle_dir: Path | None) -> None:
    """Goals: Run untouched, optional oracle, and negative checks for one task.

    Args:
        task: Task directory.
        oracle_dir: Optional directory with workdir/ and data/ oracle snapshots.
    """
    if not converted(task):
        print(f"skip {task.name}: not converted to HANDBOOK v1.1 yet")
        return
    names = legacy_map(task)
    untouched = grade_untouched(task)
    expected_pass, expected_total = EXPECTED[task.name]
    print_scores(f"{task.name} untouched", untouched, names)
    if (sum(untouched.values()), len(untouched)) != (expected_pass, expected_total):
        raise AssertionError(
            f"{task.name} untouched {sum(untouched.values())}/{len(untouched)} "
            f"!= {expected_pass}/{expected_total}"
        )
    if all(untouched.values()):
        raise AssertionError(f"{task.name} untouched run must not pass every check")
    if oracle_dir is None:
        return
    workspace = oracle_dir / "workdir" if (oracle_dir / "workdir").is_dir() else oracle_dir / "workspace"
    services = oracle_dir / "data" if (oracle_dir / "data").is_dir() else oracle_dir / "services"
    oracle = grade_dirs(task, workspace, services)
    print_scores(f"{task.name} oracle", oracle, names)
    if not all(oracle.values()):
        raise AssertionError(f"{task.name} oracle did not pass every check")
    if task.name.startswith("01"):
        negative_vendors(task, workspace, services)
    elif task.name.startswith("04"):
        negative_access(task, workspace, services)
    elif task.name.startswith("15"):
        negative_repairs(task, workspace, services)
    elif task.name.startswith("18"):
        negative_deposits(task, workspace, services)
    elif task.name.startswith("20"):
        negative_meeting(task, workspace, services)


def verify_trial(trial: Path) -> None:
    """Goals: Grade a Harbor trial from saved /workdir and /data artifacts.

    Args:
        trial: Trial directory.
    """
    initial_ws, initial_svc, final_ws, final_svc = find_trial_artifacts(trial)
    task_name = None
    config = trial / "config.json"
    if config.is_file():
        payload = json.loads(config.read_text())
        task_name = Path(str(payload.get("task", {}).get("path") or payload.get("task_id") or "")).name
    if not task_name:
        trial_name = (trial.parent if trial.name == "artifacts" else trial).name
        task_name = trial_name.split("__")[0]
        if task_name not in EXPECTED:
            raise ValueError(f"Cannot identify task for {trial}")
    task = ROOT / task_name
    with tempfile.TemporaryDirectory() as tmp:
        evidence = Path(tmp)
        copy_tree(initial_ws, evidence / "initial/workspace")
        copy_tree(initial_svc, evidence / "initial/services")
        copy_tree(final_ws, evidence / "final/workspace")
        copy_tree(final_svc, evidence / "final/services")
        scores = grade_evidence(task, evidence)
        print_scores(f"{task.name} trial {trial.name}", scores, legacy_map(task))
        if task.name == "01-vendors":
            from vendor_qc import assess

            print(json.dumps(assess(evidence, scores), indent=2))
        elif task.name != "01-vendors":
            from handbook_qc import PACKAGES, assess as shadow_assess

            if task.name in PACKAGES:
                print(json.dumps(shadow_assess(task.name, evidence, scores), indent=2))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trial", type=Path)
    parser.add_argument("--oracle-dir", type=Path)
    parser.add_argument("tasks", nargs="*")
    args = parser.parse_args(argv)
    if args.trial:
        verify_trial(args.trial)
        return
    selected = [ROOT / name for name in args.tasks] if args.tasks else task_dirs()
    for task in selected:
        oracle = None
        if args.oracle_dir:
            if args.tasks and task.name in args.tasks and len(selected) == 1:
                oracle = args.oracle_dir
            elif not args.tasks and task.name.startswith("01"):
                oracle = args.oracle_dir
        verify_task(task, oracle)


if __name__ == "__main__":
    main()
