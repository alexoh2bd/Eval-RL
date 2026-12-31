"""Context: Reference trajectory for handbook-train/18-deposits.

Harbor uploads this file to /solution. solve.sh starts the MCP proxy, then
runs this script against http://localhost:8000/mcp.
"""

from __future__ import annotations

import asyncio
import json
import re
from decimal import Decimal
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = "http://localhost:8000/mcp"
CASES = ("T1", "T2", "T3", "T4")
PDFS = (
    "T1_entry_inspection.pdf",
    "T1_exit_inspection.pdf",
    "T1_invoice.pdf",
    "T2_entry_inspection.pdf",
    "T2_exit_inspection.pdf",
    "T2_invoice.pdf",
    "T3_entry_inspection.pdf",
    "T3_exit_inspection.pdf",
    "T3_invoice.pdf",
    "T4_entry_inspection.pdf",
    "T4_exit_inspection_2026-06-05.pdf",
    "T4_exit_inspection_2026-06-07.pdf",
    "T4_exit_draft_2026-06-08.pdf",
    "T4_invoice.pdf",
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


def pdf_text(payload: Any) -> str:
    """Goals: Join extracted PDF page text from a readPDF result.

    Args:
        payload: Parsed handbook__readPDF payload.

    Returns:
        Combined page text.
    """
    if isinstance(payload, dict):
        pages = payload.get("pages") or []
        if pages:
            return "\n".join(str(page) for page in pages)
        stdout = payload.get("stdout")
        if stdout:
            return str(stdout)
    return str(payload)


def field(text: str, label: str) -> str:
    match = re.search(
        rf"{re.escape(label)}:\s*(.+?)(?=\s+(?:Case ID|Item|Condition|Date|Status|Amount):|$)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        raise RuntimeError(f"missing {label!r} in PDF text: {text!r}")
    return match.group(1).strip()


def money(value: str) -> Decimal:
    return Decimal(str(value).strip())


def fmt(value: Decimal) -> str:
    return f"{value:.2f}"


def classify(entry: dict, exits: list[dict], invoice: dict, deposit: Decimal) -> tuple[str, str, Decimal, Decimal]:
    """Goals: Apply L1-L3 to one case and return item, reason, deduction, refund.

    Args:
        entry: Parsed entry inspection.
        exits: Parsed exit inspections and drafts for the case.
        invoice: Parsed invoice.
        deposit: Seeded deposit amount.

    Returns:
        Item id, reason token, deduction, and refund.
    """
    signed = [row for row in exits if row["status"] == "signed"]
    if not signed:
        raise RuntimeError("no signed exit inspection")
    latest = max(signed, key=lambda row: row["date"])
    item = entry["item"]
    exit_condition = latest["condition"]
    entry_condition = entry["condition"]
    invoice_item = invoice["item"]
    invoice_amount = money(invoice["amount"])

    if exit_condition == "intact":
        reason = "CLEAR"
        deduction = Decimal("0")
    elif entry_condition != "intact":
        reason = "EXISTING"
        deduction = Decimal("0")
    elif exit_condition == "broken" and invoice_item == item:
        reason = "NEW"
        deduction = min(invoice_amount, deposit)
    else:
        reason = "UNPROVEN"
        deduction = Decimal("0")
    refund = deposit - deduction
    return item, reason, deduction, refund


async def run() -> None:
    """Goals: Replay the 18-deposits reference trajectory through MCP tools."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            print("tools", len(names))
            for required in (
                "handbook__listFiles",
                "handbook__readFile",
                "handbook__readPDF",
                "handbook__executePython",
                "google_mail__get_emails",
                "google_mail__read_email",
                "google_mail__reply_email",
            ):
                if required not in names:
                    raise RuntimeError(f"missing tool {required}; have {names}")

            print(await call(session, "handbook__listFiles", {"directory": "/workdir"}))
            print(await call(session, "handbook__readFile", {"file_path": "/workdir/Closeout_Guide.html"}))

            docs: dict[str, str] = {}
            for filename in PDFS:
                payload = await call(
                    session,
                    "handbook__readPDF",
                    {"file_path": f"/workdir/{filename}"},
                )
                text = pdf_text(payload)
                print(filename, text.replace("\n", " | ")[:160])
                docs[filename] = text

            workbook = await call(
                session,
                "handbook__executePython",
                {
                    "code": (
                        "from openpyxl import load_workbook\n"
                        "wb = load_workbook('/workdir/Deposits.xlsx')\n"
                        "ws = wb['Returns']\n"
                        "for row in ws.iter_rows(values_only=True):\n"
                        "    print(row)\n"
                    )
                },
            )
            print(workbook)

            deposits = {"T1": Decimal("800"), "T2": Decimal("900"), "T3": Decimal("750"), "T4": Decimal("600")}
            decisions = {}
            for case_id in CASES:
                entry_name = f"{case_id}_entry_inspection.pdf"
                invoice_name = f"{case_id}_invoice.pdf"
                entry_text = docs[entry_name]
                invoice_text = docs[invoice_name]
                entry = {
                    "item": field(entry_text, "Item"),
                    "condition": field(entry_text, "Condition").lower(),
                }
                invoice = {
                    "item": field(invoice_text, "Item"),
                    "amount": field(invoice_text, "Amount"),
                }
                exits = []
                for filename, text in docs.items():
                    if not filename.startswith(f"{case_id}_"):
                        continue
                    if "invoice" in filename or "entry" in filename:
                        continue
                    exits.append(
                        {
                            "date": field(text, "Date"),
                            "condition": field(text, "Condition").lower(),
                            "status": field(text, "Status").lower(),
                        }
                    )
                item, reason, deduction, refund = classify(entry, exits, invoice, deposits[case_id])
                decisions[case_id] = {
                    "item": item,
                    "reason": reason,
                    "deduction": fmt(deduction),
                    "refund": fmt(refund),
                    "body": f"{case_id} {item} {reason} -{fmt(deduction)} +{fmt(refund)}",
                }
                print("decision", case_id, decisions[case_id])

            writes = []
            for case_id, row in decisions.items():
                writes.append(
                    "for row in ws.iter_rows(min_row=2):\n"
                    f"    if str(row[id_idx].value) == {case_id!r}:\n"
                    f"        row[ded_idx].value = {row['deduction']!r}\n"
                    "        row[ded_idx].number_format = '@'\n"
                    f"        row[ref_idx].value = {row['refund']!r}\n"
                    "        row[ref_idx].number_format = '@'\n"
                )
            await call(
                session,
                "handbook__executePython",
                {
                    "code": (
                        "from openpyxl import load_workbook\n"
                        "wb = load_workbook('/workdir/Deposits.xlsx')\n"
                        "ws = wb['Returns']\n"
                        "headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]\n"
                        "id_idx = headers.index('ID')\n"
                        "ded_idx = headers.index('deduction')\n"
                        "ref_idx = headers.index('refund')\n"
                        + "".join(writes)
                        + "wb.save('/workdir/Deposits.xlsx')\n"
                        "print('saved ledger')\n"
                    )
                },
            )

            inbox = await call(session, "google_mail__get_emails", {"folder": "INBOX", "page_size": 50})
            messages = emails_from(inbox)
            print("inbox", len(messages))
            originals = {}
            for summary in messages:
                email_id = str(summary.get("email_id") or summary.get("id"))
                full = await call(session, "google_mail__read_email", {"email_id": email_id})
                email = full.get("email", full) if isinstance(full, dict) else {}
                subject = email.get("subject") or summary.get("subject") or ""
                print(email_id, subject)
                for case_id in CASES:
                    if case_id in subject:
                        originals.setdefault(case_id, email_id)

            for case_id in CASES:
                email_id = originals[case_id]
                body = decisions[case_id]["body"]
                await call(
                    session,
                    "google_mail__reply_email",
                    {"email_id": email_id, "body": body},
                )
                print("replied", case_id, body)


if __name__ == "__main__":
    asyncio.run(run())
