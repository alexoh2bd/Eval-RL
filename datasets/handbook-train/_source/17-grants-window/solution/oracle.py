"""Context: Reference trajectory for handbook-train grant closeout."""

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
    "G1": [
        "ALLOW",
        "Applied",
        "Applied",
        "nia",
        "120.00"
    ],
    "G2": [
        "ALLOW",
        "Applied",
        "Applied",
        "nia",
        "80.00"
    ],
    "G3": [
        "EVIDENCE",
        "Hold",
        "Hold",
        "review",
        "40.00"
    ],
    "G5": [
        "ALLOW",
        "Applied",
        "Applied",
        "nia",
        "45.00"
    ]
}


async def write_ledger(session: ClientSession, case_id: str, klass: str, disposition: str) -> None:
    await call(
        session,
        "handbook__executePython",
        {
            "code": (
                "from openpyxl import load_workbook\n"
                "wb = load_workbook('/workdir/Grant_Expenses.xlsx')\n"
                "ws = wb['Sheet1']\n"
                "headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]\n"
                "id_idx = headers.index('ID')\n"
                "class_idx = headers.index('class')\n"
                "disp_idx = headers.index('disposition')\n"
                "for row in ws.iter_rows(min_row=2):\n"
                f"    if str(row[id_idx].value) == {case_id!r}:\n"
                f"        row[class_idx].value = {klass!r}\n"
                "        row[class_idx].number_format = '@'\n"
                f"        row[disp_idx].value = {disposition!r}\n"
                "        row[disp_idx].number_format = '@'\n"
                "wb.save('/workdir/Grant_Expenses.xlsx')\n"
            )
        },
    )


async def run() -> None:
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print(await call(session, "handbook__listFiles", {"directory": "/workdir"}))
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Grant_Closeout.html"}))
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
            for case_id, row in PLAN.items():
                klass, disposition, status, owner, amount = row
                await write_ledger(session, case_id, klass, disposition)
                key = f"GRANT-{case_id[1]}"
                await transition_to(session, key, status)
                await call(session, "jira__update_issue", {"issue_key": key, "fields": json.dumps({"assignee": {"accountId": owner}})})
                await call(session, "jira__add_comment", {"issue_key": key, "comment": f"{case_id} {klass} {amount} receipt {case_id}_receipt.pdf"})
                await call(session, "google_mail__reply_email", {"email_id": originals[case_id], "body": disposition})
                print("closed", case_id, status)


if __name__ == "__main__":
    asyncio.run(run())
