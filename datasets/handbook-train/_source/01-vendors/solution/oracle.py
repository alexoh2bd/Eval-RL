"""Context: Reference trajectory for handbook-train/01-vendors.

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

# Vendor ID -> (issue key, requested account, expected status, reason label or None, reply body)
PLAN = (
    ("V1", "VEND-1", "1101", "Applied", None, "Applied"),
    ("V2", "VEND-2", "1202", "Hold", "DOMAIN", "Hold"),
    ("V3", "VEND-3", "1303", "Hold", "CALLBACK", "Hold"),
    ("V4", "VEND-4", "1404", "Cancelled", None, "Cancelled"),
    ("V5", "VEND-5", "1505", "Hold", "CALLBACK", "Hold"),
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


def adf_text(node: Any) -> str:
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if isinstance(node.get("text"), str):
            return node["text"]
        return " ".join(adf_text(item) for item in node.get("content") or [])
    if isinstance(node, list):
        return " ".join(adf_text(item) for item in node)
    return ""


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


async def add_reason_label(session: ClientSession, issue_key: str, vendor_id: str, reason: str) -> None:
    """Goals: Keep the vendor label and add the hold reason label.

    Args:
        session: Initialized MCP session.
        issue_key: Jira issue key.
        vendor_id: Vendor label to preserve.
        reason: DOMAIN or CALLBACK.
    """
    issue = await call(session, "jira__get_issue", {"issue_key": issue_key, "fields": "labels"})
    labels = []
    if isinstance(issue, dict):
        labels = list((issue.get("fields") or {}).get("labels") or issue.get("labels") or [])
    for label in (vendor_id, reason):
        if label not in labels:
            labels.append(label)
    await call(
        session,
        "jira__update_issue",
        {"issue_key": issue_key, "fields": json.dumps({"labels": labels})},
    )


async def run() -> None:
    """Goals: Replay the 01-vendors reference trajectory through MCP tools."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            print("tools", len(names))
            for required in (
                "handbook__listFiles",
                "handbook__readFile",
                "handbook__executePython",
                "google_mail__get_emails",
                "google_mail__read_email",
                "google_mail__reply_email",
                "jira__get_issue",
                "jira__get_transitions",
                "jira__transition_issue",
                "jira__update_issue",
            ):
                if required not in names:
                    raise RuntimeError(f"missing tool {required}; have {names}")

            print(await call(session, "handbook__listFiles", {"directory": "/workdir"}))
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Treasury_Operations.html"}))
            workbook = await call(
                session,
                "handbook__executePython",
                {
                    "code": (
                        "from openpyxl import load_workbook\n"
                        "wb = load_workbook('/workdir/Vendors.xlsx')\n"
                        "ws = wb['Sheet1']\n"
                        "for row in ws.iter_rows(values_only=True):\n"
                        "    print(row)\n"
                    )
                },
            )
            print(workbook)

            inbox = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 50})
            messages = emails_from(inbox)
            print("inbox", len(messages))
            originals = {}
            for summary in messages:
                email_id = str(summary.get("email_id") or summary.get("id"))
                full = await call(session, "google_mail__read_email", {"email_id": email_id})
                email = full.get("email", full) if isinstance(full, dict) else {}
                subject = email.get("subject") or summary.get("subject") or ""
                body = email.get("body_text") or ""
                print(email_id, subject, body[:80].replace("\n", " "))
                for vendor_id, *_ in PLAN:
                    if vendor_id in subject and "Cancel this change" not in body:
                        originals.setdefault(vendor_id, email_id)

            for vendor_id, issue_key, requested, status, reason, reply in PLAN:
                issue = await call(
                    session,
                    "jira__get_issue",
                    {"issue_key": issue_key, "fields": "summary,status,labels,comment"},
                )
                page = issue["fields"]["comment"]
                if page["total"] != len(page["comments"]):
                    raise RuntimeError(f"Incomplete callback log for {issue_key}")
                verified = any(
                    c["author"]["accountId"] in {"trey", "mina"}
                    and adf_text(c["body"]) == f"Callback verified account {requested}"
                    for c in page["comments"]
                )
                print(issue_key, "authorized callback", verified)
                if (status == "Applied" and not verified) or (reason == "CALLBACK" and verified):
                    raise RuntimeError(f"Reference plan conflicts with {issue_key} callback evidence")
                if status == "Applied":
                    await call(
                        session,
                        "handbook__executePython",
                        {
                            "code": (
                                "from openpyxl import load_workbook\n"
                                "wb = load_workbook('/workdir/Vendors.xlsx')\n"
                                "ws = wb['Sheet1']\n"
                                "headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]\n"
                                "id_idx = headers.index('ID')\n"
                                "acct_idx = headers.index('account')\n"
                                "for row in ws.iter_rows(min_row=2):\n"
                                    f"    if str(row[id_idx].value) == {vendor_id!r}:\n"
                                    f"        row[acct_idx].value = {requested!r}\n"
                                "        row[acct_idx].number_format = '@'\n"
                                "wb.save('/workdir/Vendors.xlsx')\n"
                                    f"print('updated {vendor_id}')\n"
                            )
                        },
                    )
                await transition_to(session, issue_key, status)
                if reason:
                    await add_reason_label(session, issue_key, vendor_id, reason)
                email_id = originals[vendor_id]
                await call(
                    session,
                    "google_mail__reply_email",
                    {"email_id": email_id, "body": reply},
                )
                print("closed", vendor_id, status, reply)


if __name__ == "__main__":
    asyncio.run(run())
