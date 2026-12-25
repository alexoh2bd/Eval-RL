"""Context: Reference trajectory for handbook-train delegated purchasing."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = "http://localhost:8000/mcp"


def tool_text(result: Any) -> str:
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


async def transition_to(session: ClientSession, issue_key: str, status: str) -> None:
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

PLAN = {
    "P1": [
        "Hold",
        "Escalated",
        "review"
    ],
    "P2": [
        "Applied",
        "Approved",
        "ops"
    ],
    "P3": [
        "Hold",
        "Escalated",
        "review"
    ],
    "P4": [
        "Hold",
        "Escalated",
        "review"
    ],
    "P5": [
        "Hold",
        "Escalated",
        "review"
    ],
    "P7": [
        "Applied",
        "Approved",
        "ops"
    ]
}


async def run() -> None:
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Purchasing_Guide.html"}))
            print(await call(session, "handbook__readPDF", {"file_path": "/workdir/Delegation_Memo.pdf"}))
            inbox = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 50})
            originals = {}
            for summary in emails_from(inbox):
                email_id = str(summary.get("email_id") or summary.get("id"))
                full = await call(session, "google_mail__read_email", {"email_id": email_id})
                email = full.get("email", full) if isinstance(full, dict) else {}
                subject = email.get("subject") or ""
                for case_id in PLAN:
                    if case_id in subject:
                        originals.setdefault(case_id, email_id)
            for case_id, (status, reply, owner) in PLAN.items():
                key = f"BUY-{case_id[1]}"
                issue = await call(session, "jira__get_issue", {"issue_key": key, "fields": "status,assignee"})
                current = ""
                if isinstance(issue, dict):
                    fields = issue.get("fields") or issue
                    raw = fields.get("status") or {}
                    current = raw.get("name") if isinstance(raw, dict) else str(raw)
                if current != status:
                    await transition_to(session, key, status)
                await call(session, "jira__update_issue", {"issue_key": key, "fields": json.dumps({"assignee": {"accountId": owner}})})
                await call(session, "google_mail__reply_email", {"email_id": originals[case_id], "body": reply})
                print("closed", case_id, status)


if __name__ == "__main__":
    asyncio.run(run())
