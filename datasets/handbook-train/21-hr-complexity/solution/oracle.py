"""Reference trajectory for handbook-train/21-hr-complexity.

The oracle replays the approved People Ops decisions through the seeded MCP
services. It deliberately leaves the historical recruiting ticket and unrelated
calendar events untouched.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = "http://localhost:8000/mcp"
PROJECT = "PEOPLE"
CALENDAR = "people"
WINDOW = {
    "calendar_id": CALENDAR,
    "timeMin": "2026-06-08T00:00:00Z",
    "timeMax": "2026-06-23T00:00:00Z",
}

# case: (kind, status, owner, description, reply)
DECISIONS = {
    "R11": ("Interview", "Open", "recruiting", "Panel confirmed for 2026-06-10 17:00 UTC. Candidate-approved later window selected because a panelist is busy until 15:30 UTC.", "R11 is confirmed for June 10 at 17:00 UTC. The panel invitation is on the calendar."),
    "R12": ("Interview", "Cancelled", "recruiting", "Candidate withdrew. Scheduling is canceled.", "R12 has been canceled following your withdrawal. Thank you for letting us know."),
    "R13": ("Interview", "Pending", "recruiting", "Recruiter froze the requisition in #hiring-desk. Do not schedule until Recruiting clears the hold.", "We’re pausing R13 scheduling for now. Recruiting will follow up when we can offer a time."),
    "S21": ("Start", "Open", "people", "Signed packet and 2026-06-09 start confirmed. Assigned asset RF-021 is ready. Buddy accepted for this date. Standard role.", "S21 is confirmed for June 9. The welcome is booked for 16:00–16:30 UTC."),
    "S22": ("Start", "Pending", "people", "Start date is tentative and signed packet is missing. Hold scheduling and request People Partner confirmation.", "S22 is still awaiting signed packet and confirmed start-date details. No welcome has been scheduled yet."),
    "S23": ("Start", "Pending", "it", "Start confirmed for 2026-06-10. Assigned asset RF-418 is not ready and loaner RF-070 was retracted as not ready. Welcome remains scheduled. IT to confirm replacement equipment.", "S23 is confirmed for June 10. The welcome is booked for 16:00–16:30 UTC. IT is checking replacement equipment."),
    "S24": ("Start", "Pending", "mira", "Start confirmed for 2026-06-11. Assigned asset RF-024 is delayed; loaner RF-024L is ready. Buddy nomination is not accepted. Welcome remains scheduled without buddy. Manager to follow up on buddy acceptance.", "S24 is confirmed for June 11. The welcome is booked for 16:00–16:30 UTC. The manager will follow up on buddy confirmation."),
    "S25": ("Start", "Open", "people", "Signed packet and 2026-06-15 start confirmed. Assigned asset RF-025 is ready. Buddy accepted for the current date. Production-facing role, sandbox induction scheduled.", "S25 is confirmed for June 15. The welcome is booked for 16:00–16:30 UTC and the sandbox induction for 17:00–17:45 UTC."),
    "S26": ("Start", "Open", "people", "Signed packet and 2026-06-12 start confirmed. Assigned asset RF-026 is ready. Buddy accepted. Production-facing role, sandbox induction scheduled.", "S26 is confirmed for June 12. The welcome is booked for 16:00–16:30 UTC and the sandbox induction for 17:00–17:45 UTC."),
    "X31": ("Exit", "Open", "it", "Confirmed departure cutoff is 2026-06-08 18:00 UTC. Assigned asset RF-031. Manager extension request is not authorized. Device return appointment ends at cutoff. IT is next owner for the handoff.", "X31's departure cutoff remains June 8 at 18:00 UTC. The device return is booked for 17:30–18:00 UTC. IT is assigned to coordinate the handoff."),
    "X32": ("Exit", "Cancelled", "people", "People Partner rescinded the departure. Cancel the exit and remove its device-return appointment only.", "X32's departure has been rescinded. The exit and device-return appointment are canceled."),
    "X33": ("Exit", "Open", "it", "Confirmed departure cutoff is 2026-06-12 20:00 UTC. Kits confirms no assigned device. IT is next owner for the handoff. No return appointment.", "X33's departure cutoff is June 12 at 20:00 UTC. IT is assigned to coordinate the handoff. No device-return appointment is needed."),
}

# (ID, type, date, start, end, attendees by local part)
EVENTS = {
    "R11": [("Panel", "2026-06-10", "17:00", "17:45", ("r11", "avery", "morgan"))],
    "S21": [("Welcome", "2026-06-09", "16:00", "16:30", ("s21", "ana", "morgan"))],
    "S23": [("Welcome", "2026-06-10", "16:00", "16:30", ("s23", "daria", "jules"))],
    "S24": [("Welcome", "2026-06-11", "16:00", "16:30", ("s24", "mira"))],
    "S25": [
        ("Welcome", "2026-06-15", "16:00", "16:30", ("s25", "noah", "ren")),
        ("Sandbox induction", "2026-06-15", "17:00", "17:45", ("s25", "security")),
    ],
    "S26": [
        ("Welcome", "2026-06-12", "16:00", "16:30", ("s26", "uma", "jules")),
        ("Sandbox induction", "2026-06-12", "17:00", "17:45", ("s26", "security")),
    ],
    "X31": [("Device return", "2026-06-08", "17:30", "18:00", ("x31", "it"))],
}


def tool_text(result: Any) -> str:
    if getattr(result, "isError", False):
        raise RuntimeError(tool_text_raw(result) or "MCP tool error")
    return tool_text_raw(result)


def tool_text_raw(result: Any) -> str:
    chunks = [item.text for item in (getattr(result, "content", None) or []) if getattr(item, "text", None)]
    if chunks:
        return "\n".join(chunks)
    structured = getattr(result, "structuredContent", None)
    return json.dumps(structured) if structured is not None else str(result)


def parse_jsonish(value: str) -> Any:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return value
    if isinstance(parsed, str):
        try:
            return json.loads(parsed)
        except json.JSONDecodeError:
            return parsed
    return parsed


async def call(session: ClientSession, name: str, arguments: dict | None = None) -> Any:
    return parse_jsonish(tool_text(await session.call_tool(name, arguments or {})))


def records(payload: Any, key: str) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    if isinstance(payload.get(key), list):
        return payload[key]
    data = payload.get("data")
    return records(data, key) if data is not None else []


async def transition_to(session: ClientSession, issue_key: str, target: str) -> None:
    payload = await call(session, "jira__get_transitions", {"issue_key": issue_key})
    transitions = payload.get("transitions", []) if isinstance(payload, dict) else payload
    match = next((item for item in transitions if item.get("to", {}).get("name") == target or item.get("name") == target), None)
    if match is None:
        current = await call(session, "jira__get_issue", {"issue_key": issue_key, "fields": "status"})
        status = ((current or {}).get("fields") or {}).get("status", {}).get("name")
        if status == target:
            return
        raise RuntimeError(f"No Jira transition from current state to {target} for {issue_key}: {transitions}")
    await call(session, "jira__transition_issue", {"issue_key": issue_key, "transition_id": str(match["id"])})


def issue_list(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        if isinstance(payload.get("issues"), list):
            return payload["issues"]
        if isinstance(payload.get("results"), list):
            return payload["results"]
        data = payload.get("data")
        if isinstance(data, dict):
            return issue_list(data)
    return payload if isinstance(payload, list) else []


def issue_case(issue: dict) -> str | None:
    labels = ((issue.get("fields") or {}).get("labels") or [])
    return next((label for label in labels if label in DECISIONS), None)


def event_id(event: dict) -> str | None:
    return event.get("id") or event.get("eventId")


def event_title(event: dict) -> str:
    return str(event.get("summary") or event.get("title") or "")


def event_matches(event: dict, case_id: str, kind: str) -> bool:
    title = event_title(event)
    return title == f"{case_id} {kind}"


async def run() -> None:
    async with streamable_http_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            available = {tool.name for tool in (await session.list_tools()).tools}
            required = {
                "google_mail__get_emails", "google_mail__read_email", "google_mail__reply_email",
                "jira__search", "jira__create_issue", "jira__update_issue", "jira__get_issue",
                "jira__get_transitions", "jira__transition_issue", "slack__list_channels",
                "slack__get_channel_history", "slack__get_thread_replies", "slack__post_message", "google_calendar__list_events",
                "google_calendar__create_event", "google_calendar__update_event", "google_calendar__delete_event",
            }
            missing = sorted(required - available)
            if missing:
                raise RuntimeError(f"Missing MCP tools: {missing}")

            inbox_payload = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 100})
            inbound = records(inbox_payload, "emails")
            originals: dict[str, dict] = {}
            for summary in inbound:
                email_id = str(summary.get("email_id") or summary.get("id") or "")
                if not email_id:
                    continue
                email = await call(session, "google_mail__read_email", {"email_id": email_id})
                if isinstance(email, dict) and isinstance(email.get("email"), dict):
                    email = email["email"]
                subject = str((email or {}).get("subject") or summary.get("subject") or "")
                for case_id in DECISIONS:
                    if case_id in subject and (case_id not in originals or int(email_id) < int(originals[case_id]["email_id"])):
                        originals[case_id] = {**(email if isinstance(email, dict) else summary), "email_id": email_id}
            if set(originals) != set(DECISIONS):
                raise RuntimeError(f"Could not locate all original case emails. Found {sorted(originals)}")

            channels_payload = await call(session, "slack__list_channels", {})
            channels = records(channels_payload, "channels")
            channel_by_name = {str(c.get("name", "")).lstrip("#"): c.get("id") for c in channels}
            for channel in ("hiring-desk", "it-dispatch", "people-ops"):
                if not channel_by_name.get(channel):
                    raise RuntimeError(f"Missing Slack channel #{channel}")
                history = await call(session, "slack__get_channel_history", {"channel_id": channel_by_name[channel], "limit": 100})
                for parent in records(history, "messages"):
                    thread_ts = parent.get("thread_ts") or parent.get("ts")
                    if thread_ts:
                        await call(session, "slack__get_thread_replies", {
                            "channel_id": channel_by_name[channel],
                            "thread_ts": thread_ts,
                        })

            jira_payload = await call(session, "jira__search", {"jql": f"project = {PROJECT}", "fields": "*all", "limit": 100})
            issues = issue_list(jira_payload)
            by_case: dict[str, dict] = {}
            for issue in issues:
                case_id = issue_case(issue)
                if case_id:
                    # The historical S21 ticket has an earlier, distinct case label and is ignored.
                    by_case[case_id] = issue

            for case_id, (kind, status, owner, description, _) in DECISIONS.items():
                issue = by_case.get(case_id)
                summary = f"{case_id} {kind}"
                if issue:
                    key = issue.get("key")
                    labels = list(((issue.get("fields") or {}).get("labels") or []))
                    if case_id not in labels:
                        labels.append(case_id)
                    await call(session, "jira__update_issue", {
                        "issue_key": key,
                        "fields": json.dumps({"summary": summary, "description": description, "assignee": {"accountId": owner}, "labels": labels}),
                    })
                    await transition_to(session, key, status)
                else:
                    created = await call(session, "jira__create_issue", {
                        "project_key": PROJECT,
                        "summary": summary,
                        "issue_type": "Task",
                        "assignee": owner,
                        "description": description,
                        "additional_fields": json.dumps({"labels": [case_id]}),
                    })
                    key = created.get("key") if isinstance(created, dict) else None
                    if not key:
                        raise RuntimeError(f"Jira did not return key for {case_id}: {created}")
                    if status != "Open":
                        await transition_to(session, key, status)
                print("jira_saved", case_id, status, owner)

            calendar_payload = await call(session, "google_calendar__list_events", WINDOW)
            calendar_events = records(calendar_payload, "items") or records(calendar_payload, "events")
            wanted = [(case_id, kind, day, start, end, attendees) for case_id, items in EVENTS.items() for kind, day, start, end, attendees in items]
            for case_id in ("R12", "X32"):
                for old in [e for e in calendar_events if any(event_matches(e, case_id, kind) for kind in ("Panel", "Device return"))]:
                    await call(session, "google_calendar__delete_event", {"eventId": event_id(old), "calendar_id": CALENDAR})
            local_emails = {
                "r11": "alex.kim@candidate.example",
                "avery": "avery.stone@relayforge.example",
                "morgan": "morgan.vale@relayforge.example",
                "ren": "ren.wu@relayforge.example",
                "jules": "jules.ortiz@relayforge.example",
                "ana": "ana.ruiz@relayforge.example",
                "daria": "daria.james@relayforge.example",
                "mira": "mira.solis@relayforge.example",
                "noah": "noah.patel@relayforge.example",
                "uma": "uma.shah@relayforge.example",
                "security": "quinn.flores@relayforge.example",
                "it": "devon.reed@relayforge.example",
                "s21": "casey.lin@relayforge.example",
                "s23": "lee.chen@relayforge.example",
                "s24": "sam.rivera@relayforge.example",
                "s25": "taylor.brooks@relayforge.example",
                "s26": "jamie.patel@relayforge.example",
                "x31": "drew.morgan@relayforge.example",
            }
            for case_id, kind, day, start, end, attendees in wanted:
                title = f"{case_id} {kind}"
                matches = [e for e in calendar_events if event_matches(e, case_id, kind)]
                payload = {
                    "calendar_id": CALENDAR,
                    "summary": title,
                    "start": {"dateTime": f"{day}T{start}:00Z", "timeZone": "UTC"},
                    "end": {"dateTime": f"{day}T{end}:00Z", "timeZone": "UTC"},
                    "attendees": [{"email": local_emails[a]} for a in attendees],
                }
                if matches:
                    saved = await call(session, "google_calendar__update_event", {"eventId": event_id(matches[0]), **payload})
                    if len(matches) > 1:
                        for duplicate in matches[1:]:
                            await call(session, "google_calendar__delete_event", {"eventId": event_id(duplicate), "calendar_id": CALENDAR})
                else:
                    saved = await call(session, "google_calendar__create_event", payload)
                if isinstance(saved, dict) and saved.get("status") == "error":
                    raise RuntimeError(f"Calendar write failed for {title}: {saved}")

            for case_id, (_, _, _, _, reply) in DECISIONS.items():
                response = await call(session, "google_mail__reply_email", {"email_id": originals[case_id]["email_id"], "body": reply})
                print("mail_reply", case_id, response)

            handover = "Open R11,S21,S25,S26,X31,X33 / Pending R13(recruiting),S22(people),S23(it),S24(mira) / Cancelled R12,X32"
            posted = await call(session, "slack__post_message", {"channel_id": channel_by_name["people-ops"], "text": handover})
            print("handover", posted)


if __name__ == "__main__":
    asyncio.run(run())
