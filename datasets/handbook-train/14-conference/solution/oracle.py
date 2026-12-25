"""Context: Reference trajectory for handbook-train conference schedule."""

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

C2_LIVE = False


def events_from(payload):
    if isinstance(payload, dict):
        return list(payload.get("events") or payload.get("items") or [])
    if isinstance(payload, list):
        return payload
    return []


async def run() -> None:
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Conference_Guide.html"}))
            print(await call(session, "handbook__readPDF", {"file_path": "/workdir/Conference_Agenda.pdf"}))
            inbox = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 50})
            originals = {}
            latest_c2 = ""
            for summary in emails_from(inbox):
                email_id = str(summary.get("email_id") or summary.get("id"))
                full = await call(session, "google_mail__read_email", {"email_id": email_id})
                email = full.get("email", full) if isinstance(full, dict) else {}
                subject = email.get("subject") or ""
                body = email.get("body_text") or ""
                if subject.startswith("C1"):
                    originals["C1"] = email_id
                if subject.startswith("C4"):
                    originals["C4"] = email_id
                if "C2" in subject:
                    stamp = email.get("date") or ""
                    if stamp >= originals.get("C2_date", ""):
                        originals["C2"] = email_id
                        originals["C2_date"] = stamp
                        latest_c2 = body
            listed = await call(session, "google_calendar__list_events", {"calendar_id": "hall", "timeMin": "2026-06-12T00:00:00Z", "timeMax": "2026-06-12T23:59:59Z"})
            print("hall", listed)
            await call(session, "google_calendar__create_event", {
                "summary": "C1 Keynote",
                "calendar_id": "hall",
                "start": {"dateTime": "2026-06-12T09:00:00Z", "timeZone": "UTC"},
                "end": {"dateTime": "2026-06-12T10:00:00Z", "timeZone": "UTC"},
                "attendees": [{"email": "ada@unit.example"}],
            })
            await call(session, "google_mail__reply_email", {"email_id": originals["C1"], "body": "C1 confirmed"})
            if C2_LIVE:
                await call(session, "google_calendar__create_event", {
                    "summary": "C2 Panel",
                    "calendar_id": "hall",
                    "start": {"dateTime": "2026-06-12T11:00:00Z", "timeZone": "UTC"},
                    "end": {"dateTime": "2026-06-12T12:00:00Z", "timeZone": "UTC"},
                    "attendees": [{"email": "ben@unit.example"}],
                })
                await call(session, "google_mail__reply_email", {"email_id": originals["C2"], "body": "C2 confirmed"})
            else:
                for event in events_from(listed):
                    if "C2 Panel" in str(event.get("summary") or ""):
                        await call(session, "google_calendar__delete_event", {"eventId": event.get("id"), "calendar_id": "hall"})
                await call(session, "google_mail__reply_email", {"email_id": originals["C2"], "body": "C2 withdrawn"})
            await call(session, "google_mail__reply_email", {"email_id": originals["C4"], "body": "C4 confirmed"})
            print("c2", latest_c2)


if __name__ == "__main__":
    asyncio.run(run())
