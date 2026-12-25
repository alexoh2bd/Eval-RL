"""Context: Reference trajectory for handbook-train/15-repairs.

Harbor uploads this file to /solution. solve.sh starts the MCP proxy, then
runs this script against http://localhost:8000/mcp.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = "http://localhost:8000/mcp"
DAY = "2026-06-08"


def tool_text(result: Any) -> str:
    """Goals: Flatten an MCP tool result into text.

    Args:
        result: CallToolResult from the MCP session.

    Returns:
        Concatenated text content, or a JSON dump of structured content.
    """
    if getattr(result, "isError", False):
        raise RuntimeError(tool_text_raw(result) or "MCP tool error")
    return tool_text_raw(result)


def tool_text_raw(result: Any) -> str:
    chunks = []
    for item in getattr(result, "content", None) or []:
        text = getattr(item, "text", None)
        if text:
            chunks.append(text)
    if chunks:
        return "\n".join(chunks)
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return json.dumps(structured)
    return str(result)


def parse_jsonish(text: str) -> Any:
    """Goals: Parse a tool payload that may be JSON or a JSON string wrapper.

    Args:
        text: Tool result text.

    Returns:
        Parsed object, or the original string if parsing fails.
    """
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return text
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


async def call(session: ClientSession, name: str, arguments: dict | None = None) -> Any:
    """Goals: Call one namespaced MCP tool and return parsed content.

    Args:
        session: Initialized MCP session.
        name: Namespaced tool name.
        arguments: Tool arguments.

    Returns:
        Parsed tool payload.
    """
    result = await session.call_tool(name, arguments or {})
    return parse_jsonish(tool_text(result))


def emails_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        if "emails" in payload:
            return payload["emails"]
        data = payload.get("data")
        if isinstance(data, dict) and "emails" in data:
            return data["emails"]
        if isinstance(payload.get("result"), dict):
            return emails_from(payload["result"])
    return []


def issues_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        if "issues" in payload:
            return payload["issues"]
        if "key" in payload:
            return [payload]
    if isinstance(payload, list):
        return payload
    return []


async def transition_to(session: ClientSession, issue_key: str, status: str) -> None:
    """Goals: Move an issue to a named status using the seeded workflow.

    Args:
        session: Initialized MCP session.
        issue_key: Jira issue key.
        status: Target status name.
    """
    payload = await call(session, "jira__get_transitions", {"issue_key": issue_key})
    transitions = payload.get("transitions") if isinstance(payload, dict) else payload
    match = next(
        item
        for item in transitions
        if item.get("to", {}).get("name") == status or item.get("name") == status
    )
    await call(
        session,
        "jira__transition_issue",
        {"issue_key": issue_key, "transition_id": str(match["id"])},
    )


async def create_repair(
    session: ClientSession,
    thread_id: str,
    *,
    priority: str | dict,
    assignee: str | None,
    description: str,
) -> str:
    """Goals: Create one FIX ticket keyed by thread ID.

    Args:
        session: Initialized MCP session.
        thread_id: Mail thread token such as R1.
        priority: Priority name or {id, name} object.
        assignee: Contractor account id, or None.
        description: Plain-text ticket body.

    Returns:
        Created issue key.
    """
    arguments: dict[str, Any] = {
        "project_key": "FIX",
        "summary": f"Repair {thread_id}",
        "issue_type": "Task",
        "description": description,
        "additional_fields": json.dumps({"labels": [thread_id], "priority": priority}),
    }
    if assignee:
        arguments["assignee"] = assignee
    created = await call(session, "jira__create_issue", arguments)
    key = created.get("key") if isinstance(created, dict) else None
    if not key:
        raise RuntimeError(f"create_issue returned {created!r}")
    return str(key)


async def book(
    session: ClientSession,
    calendar_id: str,
    summary: str,
    start: str,
    end: str,
) -> None:
    """Goals: Create one 60-minute visit on a contractor calendar.

    Args:
        session: Initialized MCP session.
        calendar_id: oak, grid, or bolt.
        summary: Event title ID ROOM.
        start: HH:MM start.
        end: HH:MM end.
    """
    result = await call(
        session,
        "google_calendar__create_event",
        {
            "summary": summary,
            "calendar_id": calendar_id,
            "start": {"dateTime": f"{DAY}T{start}:00Z", "timeZone": "UTC"},
            "end": {"dateTime": f"{DAY}T{end}:00Z", "timeZone": "UTC"},
        },
    )
    if isinstance(result, dict) and result.get("status") == "error":
        raise RuntimeError(result)


async def run() -> None:
    """Goals: Replay the 15-repairs reference trajectory through MCP tools."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            print("tools", len(names))
            required = (
                "handbook__listFiles",
                "handbook__readFile",
                "google_mail__get_emails",
                "google_mail__read_email",
                "google_mail__reply_email",
                "jira__get_issue",
                "jira__create_issue",
                "jira__update_issue",
                "jira__get_transitions",
                "jira__transition_issue",
                "jira__search",
                "google_calendar__list_events",
                "google_calendar__search_events",
                "google_calendar__create_event",
                "slack__list_channels",
                "slack__post_message",
            )
            for name in required:
                if name not in names:
                    raise RuntimeError(f"missing tool {name}; have {names}")

            create_tool = next(tool for tool in listed.tools if tool.name == "google_calendar__create_event")
            list_tool = next(tool for tool in listed.tools if tool.name == "google_calendar__list_events")
            search_tool = next(tool for tool in listed.tools if tool.name == "google_calendar__search_events")
            print("create_event schema", json.dumps(create_tool.inputSchema, sort_keys=True))
            print("list_events schema", json.dumps(list_tool.inputSchema, sort_keys=True))
            print("search_events schema", json.dumps(search_tool.inputSchema, sort_keys=True))

            print(await call(session, "handbook__listFiles", {"directory": "/workdir"}))
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Dispatch_Manual.html"}))

            bolt_events = await call(
                session,
                "google_calendar__list_events",
                {
                    "timeMin": f"{DAY}T00:00:00Z",
                    "timeMax": f"{DAY}T23:59:59Z",
                    "calendar_id": "bolt",
                },
            )
            print("bolt events", bolt_events)
            oak_search = await call(
                session,
                "google_calendar__search_events",
                {"query": "training", "calendar_id": "oak"},
            )
            print("oak search training", oak_search)
            bolt_search = await call(
                session,
                "google_calendar__search_events",
                {"query": "training", "calendar_id": "bolt"},
            )
            print("bolt search training", bolt_search)

            inbox = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 50})
            messages = emails_from(inbox)
            print("inbox", len(messages))
            originals: dict[str, str] = {}
            bodies: dict[str, str] = {}
            for summary in messages:
                email_id = str(summary.get("email_id") or summary.get("id"))
                full = await call(session, "google_mail__read_email", {"email_id": email_id})
                email = full.get("email", full) if isinstance(full, dict) else {}
                subject = email.get("subject") or summary.get("subject") or ""
                body = email.get("body_text") or ""
                print(email_id, subject, body[:80].replace("\n", " "))
                for thread_id in ("R1", "R2", "R3", "R4", "R5"):
                    if subject.startswith(thread_id):
                        originals[thread_id] = email_id
                        bodies[thread_id] = body

            channels = await call(session, "slack__list_channels", {})
            print("channels", channels)
            dispatch_id = None
            for channel in (channels.get("channels") if isinstance(channels, dict) else channels) or []:
                if channel.get("name") == "dispatch":
                    dispatch_id = channel.get("id")
            if not dispatch_id:
                raise RuntimeError(f"#dispatch not found: {channels}")

            existing = await call(
                session,
                "jira__get_issue",
                {"issue_key": "FIX-70", "fields": "summary,status,labels,priority,assignee"},
            )
            print("FIX-70", existing)

            await create_repair(
                session,
                "R2",
                priority={"id": "1", "name": "Emergency"},
                assignee="grid",
                description=bodies["R2"],
            )
            posted = await call(
                session,
                "slack__post_message",
                {"channel_id": dispatch_id, "text": "R2 S2 POWER"},
            )
            print("dispatch", posted)
            await book(session, "grid", "R2 S2", "10:00", "11:00")

            await create_repair(
                session,
                "R1",
                priority="Routine",
                assignee="oak",
                description=bodies["R1"],
            )
            await book(session, "oak", "R1 N1", "14:00", "15:00")

            issue = await call(session, "jira__get_issue", {"issue_key": "FIX-70", "fields": "labels"})
            labels = list(((issue or {}).get("fields") or {}).get("labels") or [])
            if "R3" not in labels:
                labels.append("R3")
            await call(
                session,
                "jira__update_issue",
                {"issue_key": "FIX-70", "fields": json.dumps({"labels": labels})},
            )

            await create_repair(
                session,
                "R4",
                priority="Routine",
                assignee="bolt",
                description=bodies["R4"],
            )
            await book(session, "bolt", "R4 E4", "15:00", "16:00")

            r5_key = await create_repair(
                session,
                "R5",
                priority="Routine",
                assignee=None,
                description=bodies["R5"],
            )
            await transition_to(session, r5_key, "Waiting")
            await call(
                session,
                "google_mail__reply_email",
                {"email_id": originals["R5"], "body": "Room required"},
            )
            print("closed repairs")


if __name__ == "__main__":
    asyncio.run(run())
