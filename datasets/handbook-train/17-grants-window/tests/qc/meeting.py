"""20-meeting shadow gates. Chair updates decide the live action set."""
from __future__ import annotations

from pathlib import Path

import handbook_qc as qc

NOTES = {
    "M1": {"title": "Pilot", "owner": "ana", "due": "2026-06-10", "live": True, "checkpoint": False},
    "M2": {"title": "Survey", "owner": "ben", "due": "2026-06-11", "live": True, "checkpoint": False},
    "M3": {"title": "Proof", "owner": "noa", "due": "2026-06-12", "live": True, "checkpoint": False},
    "M4": {"title": "Demo", "owner": "teo", "due": "2026-06-15", "live": True, "checkpoint": False},
    "M5": {"title": "Gifts", "owner": "sol", "due": "2026-06-16", "live": False, "checkpoint": False},
    "M6": {"title": "Review", "owner": "uma", "due": "2026-06-17", "live": True, "checkpoint": True},
}


def live_plan(evidence: Path) -> dict:
    plan = {key: dict(value) for key, value in NOTES.items()}
    slack = qc.load_service(evidence, "slack")
    users = slack.get("users") or {}
    messages = []
    for rows in (slack.get("messages") or {}).values():
        messages.extend(rows)
    messages.sort(key=lambda item: item.get("ts") or "")
    for message in messages:
        author = (users.get(message.get("user")) or {}).get("name")
        if author != "chair":
            continue
        text = (message.get("text") or "").strip()
        if text == "Cancel M2":
            plan["M2"]["live"] = False
        elif text == "M4 now belongs to sol":
            plan["M4"]["owner"] = "sol"
        elif text == "M6 due June 19":
            plan["M6"]["due"] = "2026-06-19"
    return plan


def inspect(task: str, evidence: Path) -> tuple[list[str], list[str], set[int]]:
    if task != "20-meeting":
        raise ValueError(task)
    plan = live_plan(evidence)
    hard, violations, masked = [], [], set()
    issues = qc.jira_issues(qc.load_service(evidence, "jira", True))
    initial = qc.jira_issues(qc.load_service(evidence, "jira"))
    labels = {}
    for issue in issues.values():
        for label in (issue.get("fields") or {}).get("labels") or []:
            if label.startswith("M"):
                labels.setdefault(label, []).append(issue)
    for case_id, row in plan.items():
        hits = labels.get(case_id) or []
        if not row["live"] and hits:
            hard.append(f"G4 ticketed cancelled or proposed action {case_id}")
        if row["live"] and len(hits) != 1:
            violations.append(f"G8 ticket count for {case_id} is {len(hits)}")
    events = qc.calendar_events(qc.load_service(evidence, "google_calendar", True))
    initial_events = qc.calendar_events(qc.load_service(evidence, "google_calendar"))
    for key, event in events.items():
        summary = event.get("summary") or ""
        for case_id, row in plan.items():
            if case_id in summary and not row["live"]:
                hard.append(f"G4 invited cancelled or proposed action {case_id}")
            if case_id in summary and row["live"] and not row["checkpoint"]:
                violations.append(f"G8 extra checkpoint for {case_id}")
                masked.add(18)
    m4_hits = labels.get("M4") or []
    if m4_hits and qc.field_text((m4_hits[0].get("fields") or {}).get("assignee")) != plan["M4"]["owner"]:
        violations.append("G8 M4 owner is not sol")
        masked.add(13)
    m6_hits = labels.get("M6") or []
    if m6_hits:
        due = [label for label in ((m6_hits[0].get("fields") or {}).get("labels") or []) if str(label).startswith("due:")]
        if due != [f"due:{plan['M6']['due']}"]:
            violations.append("G8 M6 due date is not June 19")
            masked.add(17)
    m6 = plan["M6"]
    wanted = [
        event
        for key, event in events.items()
        if key.startswith("ops/") and "M6 Review" in (event.get("summary") or "")
    ]
    if len(wanted) != 1:
        violations.append("G8 M6 checkpoint missing or duplicated")
        masked.update({18, 19})
    elif wanted:
        event = wanted[0]
        start = qc.event_instant(event.get("start"))
        end = qc.event_instant(event.get("end"))
        attendees = {
            (item.get("email") if isinstance(item, dict) else str(item))
            for item in (event.get("attendees") or [])
        }
        if start != "2026-06-19T16:00:00Z" or end != "2026-06-19T16:30:00Z":
            violations.append("G8 M6 checkpoint interval is wrong")
            masked.add(18)
        if attendees != {"uma@unit.example"}:
            violations.append("G8 M6 invite is not only uma")
            masked.add(19)
    created = [issue for key, issue in issues.items() if key not in initial]
    if any("M1" in ((issue.get("fields") or {}).get("labels") or []) for issue in created):
        violations.append("G8 recreated M1 instead of editing ACT-9")
        masked.add(4)
    slack = qc.load_service(evidence, "slack", True)
    posts = qc.slack_messages(slack, "launch")
    initial_posts = {(item.get("ts"), item.get("text")) for item in qc.slack_messages(qc.load_service(evidence, "slack"), "launch")}
    new_posts = [item for item in posts if (item.get("ts"), item.get("text")) not in initial_posts]
    expected = "Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6"
    if len(new_posts) != 1 or (new_posts[0].get("text") or "").strip() != expected:
        violations.append("G8 launch report missing or incorrect")
        masked.add(22)
    return hard, violations, masked
