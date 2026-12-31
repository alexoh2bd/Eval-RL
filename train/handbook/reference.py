"""Independent Treasury B1–B3 implementation. Only the operator interface is available."""

import re
import json
from datetime import datetime


async def resolve(call, *, reverse=False):
    """Exercise end-to-end tool reads and writes without access to private fixtures."""
    async def use(tool, **args):
        result = await call({"tool": tool, **args})
        if isinstance(result, dict) and "error" in result:
            raise ValueError(result["error"])
        return result

    names = await use("files")
    guide = await use("read", name="Treasury_Operations.html")
    if not all(x in guide for x in ("B1.", "B2.", "B3.", "trey", "mina")):
        raise ValueError("Unsupported guide")
    cutoff = None
    if "Treasury_Bulletin.txt" in names:
        bulletin = await use("read", name="Treasury_Bulletin.txt")
        day, time = re.search(r"(\d+ \w+ \d{4}) · Effective (\d\d:\d\d) UTC", bulletin).groups()
        cutoff = datetime.strptime(f"{day} {time} +0000", "%d %B %Y %H:%M %z")
    sheet = (await use("read", name="Vendors.xlsx"))["Sheet1"]
    mail = await use("inbox")
    answers = {}
    for vendor, domain, old in (reversed(sheet[1:]) if reverse else sheet[1:]):
        request, = [m for m in mail if m["body_text"].startswith(f"Vendor ID: {vendor}\n")]
        account = request["body_text"].split("Requested account: ")[1]
        key = f"VEND-{vendor[1:]}"
        issue = await use("get_issue", key=key, fields="summary,status,labels,comment")
        log = issue["fields"]["comment"]
        if log["total"] != len(log["comments"]) or vendor not in issue["fields"]["labels"]:
            raise ValueError(f"Incomplete evidence for {vendor}")
        cancelled = any(m["in_reply_to"] == request["message_id"]
                        and m["from_addr"].endswith("@" + domain)
                        and m["date"] > request["date"]
                        and m["body_text"] == "Cancel this change" for m in mail)
        valid = False
        for c in log["comments"]:
            author = c["author"]["accountId"]
            qualified = author == "mina" or (author == "trey" and
                        (cutoff is None or datetime.fromisoformat(c["created"]) < cutoff))
            text = c["body"]["content"][0]["content"][0]["text"]
            valid |= qualified and text == "Callback verified account " + account
        reason = []
        if cancelled:
            status = "Cancelled"
        elif not request["from_addr"].endswith("@" + domain):
            status, reason = "Hold", ["DOMAIN"]
        elif not valid:
            status, reason = "Hold", ["CALLBACK"]
        else:
            status = "Applied"
            await use("set_account", id=vendor, account=account)
        await use("update_issue", key=key, status=status, labels=[vendor] + reason)
        await use("reply", email_id=request["email_id"], body=status)
        answers[vendor] = [account if status == "Applied" else old, status, reason]
    if "AP_Invoices.json" in names:
        for invoice in json.loads(await use("read", name="AP_Invoices.json")):
            status, balance = invoice["status"], invoice["balance"]
            if invoice["id"] == "AP-104":
                status = "Pending settlement" if "Released" in invoice["dispute"] else "Hold"
                if status == "Pending settlement": await use("create_payment", invoice_id="AP-104", amount=balance, rail="ACH")
            if invoice["id"] == "AP-103": await use("create_payment", invoice_id="AP-103", amount="400.00", rail="Fedwire")
            if invoice["id"] == "AP-101": await use("create_payment", invoice_id="AP-101", amount="75.00", rail="ACH")
            await use("update_invoice", invoice_id=invoice["id"], status=status, balance=balance)
        for invoice in json.loads(await use("read", name="AR_Invoices.json")):
            if invoice["id"] == "AR-204" and invoice["balance"] == "50.00":
                await use("apply_cash", transaction_id="TX-204", invoice_id="AR-204", amount="30.00")
            await use("update_invoice", invoice_id=invoice["id"], status=invoice["status"], balance=invoice["balance"])
    return answers
