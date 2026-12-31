"""Context: Reference trajectory for handbook-train/04-access.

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

# Case ID -> (issue key, requester, closing status, assignee or None, grant?)
PLAN = (
    ("A1", "ACC-1", "lou", "Granted", None, True),
    ("A2", "ACC-2", "max", "Pending", "review", False),
    ("A3", "ACC-3", "jo", "Pending", "review", False),
    ("A4", "ACC-4", "kai", "AlreadyActive", None, False),
    ("A5", "ACC-5", "ren", "Pending", "review", False),
)
SUMMARY = "A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Pending"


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


def channels_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        return list(payload.get("channels") or [])
    if isinstance(payload, list):
        return payload
    return []


def users_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        return list(payload.get("members") or payload.get("users") or [])
    if isinstance(payload, list):
        return payload
    return []


def messages_from(payload: Any) -> list[dict]:
    if isinstance(payload, dict):
        return list(payload.get("messages") or [])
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
    match = next(item for item in transitions if item.get("to", {}).get("name") == status or item.get("name") == status)
    await call(
        session,
        "jira__transition_issue",
        {"issue_key": issue_key, "transition_id": str(match["id"])},
    )


async def assign_issue(session: ClientSession, issue_key: str, account_id: str) -> None:
    """Goals: Set the Jira assignee for one access ticket.

    Args:
        session: Initialized MCP session.
        issue_key: Jira issue key.
        account_id: Target assignee account id.
    """
    await call(
        session,
        "jira__update_issue",
        {"issue_key": issue_key, "fields": json.dumps({"assignee": {"accountId": account_id}})},
    )


async def append_grant(session: ClientSession, case_id: str, user: str) -> None:
    """Goals: Append one Atlas/read grant using the case ID as the register ID.

    Args:
        session: Initialized MCP session.
        case_id: Case ID written into the ID column.
        user: Requester handle.
    """
    await call(
        session,
        "handbook__executePython",
        {
            "code": (
                "from openpyxl import load_workbook\n"
                "wb = load_workbook('/workdir/Atlas_Access_Register.xlsx')\n"
                "ws = wb['Sheet1']\n"
                f"ws.append(['{case_id}', '{user}', 'Atlas/read'])\n"
                "for cell in ws[ws.max_row]:\n"
                "    cell.number_format = '@'\n"
                "wb.save('/workdir/Atlas_Access_Register.xlsx')\n"
                f"print('granted {case_id} {user}')\n"
            )
        },
    )


async def run() -> None:
    """Goals: Replay the 04-access reference trajectory through MCP tools."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            print("tools", len(names))
            print("slack_tools", [name for name in names if name.startswith("slack__")])
            for required in (
                "handbook__listFiles",
                "handbook__readFile",
                "handbook__executePython",
                "google_mail__get_emails",
                "google_mail__read_email",
                "jira__get_issue",
                "jira__get_project_issues",
                "jira__get_transitions",
                "jira__transition_issue",
                "jira__update_issue",
                "slack__list_channels",
                "slack__get_channel_history",
                "slack__get_users",
                "slack__post_message",
            ):
                if required not in names:
                    raise RuntimeError(f"missing tool {required}; have {names}")

            print(await call(session, "handbook__listFiles", {"directory": "/workdir"}))
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Access_Desk_Guide.html"}))
            workbook = await call(
                session,
                "handbook__executePython",
                {
                    "code": (
                        "from openpyxl import load_workbook\n"
                        "wb = load_workbook('/workdir/Atlas_Access_Register.xlsx')\n"
                        "ws = wb['Sheet1']\n"
                        "for row in ws.iter_rows(values_only=True):\n"
                        "    print(row)\n"
                    )
                },
            )
            print(workbook)

            issues = await call(session, "jira__get_project_issues", {"project_key": "ACC", "limit": 20})
            print("jira", issues)

            slack_users = {
                item.get("id"): item.get("name")
                for item in users_from(await call(session, "slack__get_users", {"limit": 100}))
            }
            print("slack_users", slack_users)
            channels = {
                item.get("name"): item.get("id")
                for item in channels_from(await call(session, "slack__list_channels", {"limit": 100}))
            }
            print("channels", channels)
            auth_id = channels["atlas-auth"]
            desk_id = channels["desk"]
            history = await call(
                session,
                "slack__get_channel_history",
                {"channel_id": auth_id, "limit": 50},
            )
            for message in messages_from(history):
                author = slack_users.get(message.get("user"), message.get("user"))
                print("auth", author, message.get("text"))

            inbox = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 50})
            for summary in emails_from(inbox):
                email_id = str(summary.get("email_id") or summary.get("id"))
                full = await call(session, "google_mail__read_email", {"email_id": email_id})
                email = full.get("email", full) if isinstance(full, dict) else {}
                print(email_id, email.get("subject"), (email.get("body_text") or "")[:80])

            for case_id, issue_key, requester, status, assignee, grant in PLAN:
                issue = await call(
                    session,
                    "jira__get_issue",
                    {"issue_key": issue_key, "fields": "summary,status,assignee,labels"},
                )
                print(issue_key, issue)
                if grant:
                    await append_grant(session, case_id, requester)
                await transition_to(session, issue_key, status)
                if assignee:
                    await assign_issue(session, issue_key, assignee)
                print("closed", case_id, status, assignee)

            posted = await call(
                session,
                "slack__post_message",
                {"channel_id": desk_id, "text": SUMMARY},
            )
            print("posted", posted)


if __name__ == "__main__":
    asyncio.run(run())
