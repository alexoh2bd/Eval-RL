"""Standalone operator tools. No verifier, reference answers, shell or arbitrary paths."""

import base64
import json
import re
import sys
from pathlib import Path

from openpyxl import load_workbook

SYSTEM = """You are ops. Work through the queue using the following tools.
Return one JSON object per turn. Do not include explanations or Markdown.
{"tool":"files"} lists /workdir. {"tool":"read","name":"filename"} reads a guide or workbook.
{"tool":"inbox"} lists all messages including Sent.
{"tool":"issues"} lists tickets.
{"tool":"get_issue","key":"VEND-1","fields":"summary,status,labels,comment"} reads selected fields.
{"tool":"set_account","id":"V1","account":"1234"} replaces one register account as text.
{"tool":"update_issue","key":"VEND-1","status":"Hold","labels":["V1","DOMAIN"]} replaces status and labels.
{"tool":"update_invoice","invoice_id":"AP-101","status":"Pending settlement","balance":"75.00"} saves AP state.\n{"tool":"create_payment","invoice_id":"AP-101","amount":"75.00","rail":"ACH"} creates one pending instruction.\n{"tool":"apply_cash","transaction_id":"TX-204","invoice_id":"AR-204","amount":"30.00"} records an AR application.
{"tool":"reply","email_id":"1","body":"Hold"} replies to the sender in that message's thread.
Values above illustrate syntax. Derive actual decisions from the records and guide.
Call {"tool":"finish"} after checking your work."""


def _save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False))


def _execute(workspace, services, tool, **args):
    if tool == "files":
        return sorted(p.name for p in workspace.iterdir())
    if tool == "read":
        name = args["name"].removeprefix("/workdir/")
        if name not in {p.name for p in workspace.iterdir()}:
            raise ValueError("Unknown file")
        path = workspace / name
        if path.suffix != ".xlsx":
            return path.read_text()
        book = load_workbook(path)
        return {sheet.title: list(sheet.values) for sheet in book}
    if tool == "set_account":
        path = workspace / "Vendors.xlsx"
        book = load_workbook(path)
        value = args["account"]
        if not isinstance(value, str) or not re.fullmatch("[0-9]{4}", value):
            raise ValueError("Account must be a four-digit string")
        for case, _, account in book["Sheet1"].iter_rows(min_row=2):
            if case.value == args["id"]:
                account.value = value
                book.save(path)
                return {"id": case.value, "account": account.value}
        raise ValueError("Unknown vendor ID")
    if tool == "update_invoice":
        path = workspace / ("AP_Invoices.json" if args["invoice_id"].startswith("AP-") else "AR_Invoices.json")
        rows = json.loads(path.read_text())
        item = next(x for x in rows if x["id"] == args["invoice_id"])
        if args["status"] not in {"Applied", "Hold", "Pending settlement", "Paid", "Open", "Unapplied"} or not re.fullmatch(r"\d+\.\d{2}", args["balance"]):
            raise ValueError("Expected status and two-decimal balance")
        item["status"], item["balance"] = args["status"], args["balance"]
        path.write_text(json.dumps(rows, indent=2) + "\n")
        return item
    if tool == "create_payment":
        path=workspace/"AP_Payment_Instructions.json"; rows=json.loads(path.read_text())
        if any(x["invoice_id"]==args["invoice_id"] for x in rows): raise ValueError("Duplicate payment instruction")
        rows.append({"invoice_id":args["invoice_id"],"amount":args["amount"],"rail":args["rail"],"status":"Pending settlement"})
        path.write_text(json.dumps(rows,indent=2)+"\n"); return rows[-1]
    if tool == "apply_cash":
        path=workspace/"AR_Applications.json"; rows=json.loads(path.read_text())
        if any(x["transaction_id"]==args["transaction_id"] for x in rows): raise ValueError("Duplicate cash application")
        rows.append({"transaction_id":args["transaction_id"],"invoice_id":args["invoice_id"],"amount":args["amount"]})
        path.write_text(json.dumps(rows,indent=2)+"\n"); return rows[-1]
    if tool in ("inbox", "reply"):
        path = services / "google_mail.json"
        mail = json.loads(path.read_text())
        if tool == "inbox":
            return [{k: m[k] for k in ("email_id", "folder", "subject", "date", "message_id",
                     "in_reply_to", "from_addr", "to_addr", "body_text")} for m in mail["emails"]]
        parent = next((m for m in mail["emails"] if m["email_id"] == str(args["email_id"])), None)
        if not parent or not isinstance(args["body"], str):
            raise ValueError("Expected valid email_id and text body")
        number = mail["next_email_id"]
        reply = dict(parent, email_id=str(number), folder="Sent", subject="Re: " + parent["subject"],
                     from_addr=mail["mailbox"]["email"], to_addr=parent["from_addr"],
                     date=parent["date"][:10] + "T10:00:00+00:00",
                     message_id=f"<ops-{number}@unit.example>", in_reply_to=parent["message_id"],
                     body_text=args["body"], attachments=[], cc_addr=None, bcc_addr=None, body_html=None)
        mail["emails"].append(reply)
        mail["next_email_id"] += 1
        _save(path, mail)
        return {"sent": reply["message_id"], "to": reply["to_addr"]}
    path = services / "jira.json"
    jira = json.loads(path.read_text())
    if tool == "issues":
        return list(jira["issues"].values())
    if tool in ("get_issue", "update_issue"):
        key = args["key"]
        fields = jira["issues"][key]["fields"]
        if tool == "get_issue":
            wanted = args.get("fields", "summary,status,labels").replace(" ", "").split(",")
            result = {k: v for k, v in fields.items() if k in wanted}
            if "comment" in wanted:
                comments = jira["comments"].get(key, [])
                result["comment"] = {"comments": comments, "total": len(comments)}
            return {"key": key, "fields": result}
        if args["status"] not in ("Open", "Hold", "Applied", "Cancelled"):
            raise ValueError("Unknown status")
        labels = args["labels"]
        if not isinstance(labels, list) or not all(isinstance(x, str) for x in labels):
            raise ValueError("Expected labels as a list of strings")
        fields.update(status={"name": args["status"]}, labels=labels)
        _save(path, jira)
        return {"key": key, "fields": fields}
    raise ValueError("Unknown tool")


def respond(root, action, *, workspace=None, services=None):
    try:
        return _execute(workspace or root / "workspace", services or root / "services", **action)
    except (ValueError, AttributeError, KeyError, TypeError) as exc:
        return {"error": str(exc)}


if __name__ == "__main__":
    print(json.dumps(respond(Path(__file__).parent, json.loads(base64.b64decode(sys.argv[1])))))
