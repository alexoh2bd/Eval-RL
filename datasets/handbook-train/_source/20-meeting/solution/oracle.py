"""Context: Reference trajectory for handbook-train/20-meeting.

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
REPORT = "Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6"
NEW_TICKETS = (
    ("M4", "Demo", "sol", "2026-06-15"),
    ("M6", "Review", "uma", "2026-06-19"),
)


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


def issues_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        if "issues" in payload:
            return payload["issues"]
        if "key" in payload:
            return [payload]
        data = payload.get("data")
        if isinstance(data, dict):
            return issues_from(data)
    if isinstance(payload, list):
        return payload
    return []


def channels_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        if "channels" in payload:
            return payload["channels"]
        data = payload.get("data")
        if isinstance(data, dict):
            return channels_from(data)
    if isinstance(payload, list):
        return payload
    return []


async def run() -> None:
    """Goals: Replay the 20-meeting reference trajectory through MCP tools."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            print("tools", len(names))
            print("tool_names", names)
            for tool in listed.tools:
                if tool.name in {
                    "jira__create_issue",
                    "jira__update_issue",
                    "google_calendar__create_event",
                    "handbook__readPDF",
                    "slack__list_channels",
                    "slack__get_channel_history",
                    "slack__post_message",
                }:
                    print("schema", tool.name, json.dumps(tool.inputSchema, sort_keys=True))

            for required in (
                "handbook__listFiles",
                "handbook__readFile",
                "handbook__readPDF",
                "slack__list_channels",
                "slack__get_channel_history",
                "slack__post_message",
                "jira__search",
                "jira__get_issue",
                "jira__create_issue",
                "jira__update_issue",
                "google_calendar__create_event",
            ):
                if required not in names:
                    raise RuntimeError(f"missing tool {required}; have {names}")

            print(await call(session, "handbook__listFiles", {"directory": "/workdir"}))
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Follow_Through_Guide.html"}))
            print(await call(session, "handbook__readPDF", {"file_path": "/workdir/Launch_Meeting_Notes.pdf"}))

            channels = channels_from(await call(session, "slack__list_channels", {}))
            launch = next(item for item in channels if item.get("name") == "launch")
            channel_id = launch["id"]
            history = await call(
                session,
                "slack__get_channel_history",
                {"channel_id": channel_id, "limit": 50},
            )
            print("slack_history", history)

            search = await call(
                session,
                "jira__search",
                {"jql": "project = ACT", "fields": "*all", "limit": 20},
            )
            print("jira_search", search)
            existing = await call(
                session,
                "jira__get_issue",
                {"issue_key": "ACT-8", "fields": "*all"},
            )
            print("ACT-8", existing)
            existing_m1 = await call(
                session,
                "jira__get_issue",
                {"issue_key": "ACT-9", "fields": "*all"},
            )
            print("ACT-9", existing_m1)

            created_keys = []
            for label, title, owner, due in NEW_TICKETS:
                created = await call(
                    session,
                    "jira__create_issue",
                    {
                        "project_key": "ACT",
                        "summary": title,
                        "issue_type": "Task",
                        "assignee": owner,
                        "additional_fields": json.dumps({"labels": [label, f"due:{due}"]}),
                    },
                )
                print("created", label, created)
                created_keys.append(created.get("key") if isinstance(created, dict) else created)

            await call(
                session,
                "jira__update_issue",
                {"issue_key": "ACT-8", "fields": json.dumps({"labels": ["M3", "due:2026-06-12"]})},
            )
            await call(
                session,
                "jira__update_issue",
                {"issue_key": "ACT-9", "fields": json.dumps({"labels": ["M1", "due:2026-06-10"]})},
            )

            event = await call(
                session,
                "google_calendar__create_event",
                {
                    "summary": "M6 Review",
                    "start": {"dateTime": "2026-06-19T16:00:00+00:00", "timeZone": "UTC"},
                    "end": {"dateTime": "2026-06-19T16:30:00+00:00", "timeZone": "UTC"},
                    "calendar_id": "ops",
                    "attendees": [{"email": "uma@unit.example", "displayName": "uma"}],
                },
            )
            print("event", event)

            posted = await call(
                session,
                "slack__post_message",
                {"channel_id": channel_id, "text": REPORT},
            )
            print("posted", posted)
            print("created_keys", created_keys)


if __name__ == "__main__":
    asyncio.run(run())
