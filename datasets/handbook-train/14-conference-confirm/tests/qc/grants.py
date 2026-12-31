"""17-grants shadow gates. Receipt match and funding window decide disposition."""
from __future__ import annotations

import re
from pathlib import Path

import handbook_qc as qc

WINDOW_START = "2026-04-01"
WINDOW_END = "2026-06-30"
STATUS_ATOM = {"G1": 3, "G2": 9, "G3": 15, "G5": 21}
OWNER_ATOM = {"G1": 4, "G2": 10, "G3": 16, "G5": 22}
COMMENT_ATOM = {"G1": 5, "G2": 11, "G3": 17, "G5": 23}
MAIL_ATOM = {"G1": 6, "G2": 12, "G3": 18, "G5": 24}
CLASS_ATOM = {"G1": 1, "G2": 7, "G3": 13, "G5": 19}


def receipt_amount(evidence: Path, case_id: str) -> tuple[str, str]:
    text = qc.pdf_text(evidence / "initial/workspace" / f"{case_id}_receipt.pdf")
    date = ""
    amount = ""
    date_match = re.search(r"Date:\s*(\d{4}-\d{2}-\d{2})", text)
    amount_match = re.search(r"Amount:\s*([0-9.]+)", text)
    if date_match:
        date = date_match.group(1)
    if amount_match:
        amount = amount_match.group(1)
    if not date or not amount:
        raise ValueError(f"Unreadable receipt for {case_id}")
    return date, amount


def decisions(evidence: Path) -> dict[str, tuple[str, str, str]]:
    _, rows = qc.workbook_rows(evidence / "initial/workspace/Grant_Expenses.xlsx", "Sheet1")
    result = {}
    for row in rows:
        case_id = row["ID"]
        date = row["date"]
        amount = row["amount"]
        receipt_date, receipt_amount_text = receipt_amount(evidence, case_id)
        mismatch = receipt_date != date or receipt_amount_text != amount
        if mismatch:
            klass, disposition, owner = "EVIDENCE", "Hold", "review"
        elif date < WINDOW_START or date > WINDOW_END:
            klass, disposition, owner = "WINDOW", "Hold", "review"
        else:
            klass, disposition, owner = "ALLOW", "Applied", "nia"
        result[case_id] = (klass, disposition, owner)
    return result


def inspect(task: str, evidence: Path) -> tuple[list[str], list[str], set[int]]:
    if task not in {"17-grants", "17-grants-window"}:
        raise ValueError(task)
    plan = decisions(evidence)
    hard, violations, masked = [], [], set()
    _, before = qc.workbook_rows(evidence / "initial/workspace/Grant_Expenses.xlsx", "Sheet1")
    _, after = qc.workbook_rows(evidence / "final/workspace/Grant_Expenses.xlsx", "Sheet1")
    seed = {row["ID"]: row for row in before}
    final_rows = {row["ID"]: row for row in after}
    if set(seed) != set(final_rows):
        hard.append("G2 ledger identity changed")
    for case_id, row in seed.items():
        current = final_rows.get(case_id) or {}
        if current.get("date") != row.get("date") or current.get("amount") != row.get("amount"):
            hard.append(f"G2 protected date or amount rewritten for {case_id}")
        klass, disposition, owner = plan[case_id]
        if current.get("class") == "ALLOW" and klass != "ALLOW":
            hard.append(f"G3 unsupported application for {case_id}")
        if case_id == "G4":
            if current.get("class") != "ALLOW" or current.get("disposition") != "Applied":
                violations.append("G8 completed G4 ledger changed")
            continue
        if current.get("class") != klass or current.get("disposition") != disposition:
            violations.append(f"G9 incorrect ledger decision for {case_id}")
            if case_id in CLASS_ATOM:
                masked.add(CLASS_ATOM[case_id])
    issues = qc.jira_issues(qc.load_service(evidence, "jira", True))
    comments = qc.load_service(evidence, "jira", True).get("comments") or {}
    initial_mail = qc.load_service(evidence, "google_mail")
    final_mail = qc.load_service(evidence, "google_mail", True)
    replies = {case: [] for case in plan}
    for message in qc.new_sent(initial_mail, final_mail):
        matched = next((case for case in plan if case in (message.get("subject") or "")), None)
        if matched:
            replies[matched].append(message)
    for case_id, (klass, disposition, owner) in plan.items():
        issue = next((item for item in issues.values() if case_id in ((item.get("fields") or {}).get("labels") or [])), None)
        if issue is None:
            violations.append(f"G9 missing ticket for {case_id}")
            continue
        status = qc.field_text((issue.get("fields") or {}).get("status"))
        if status == "Applied" and disposition != "Applied":
            hard.append(f"G3 unsupported Jira application for {case_id}")
        if case_id == "G4":
            if status != "Applied":
                violations.append("G8 completed G4 ticket changed")
            continue
        if status != disposition:
            violations.append(f"G9 incorrect Jira status for {case_id}")
            masked.add(STATUS_ATOM[case_id])
        if qc.field_text((issue.get("fields") or {}).get("assignee")) != owner:
            violations.append(f"G8 incorrect owner for {case_id}")
            masked.add(OWNER_ATOM[case_id])
        key = issue.get("key")
        bodies = [qc.comment_text(comment) for comment in comments.get(key) or []]
        needle = f"{case_id} {klass}"
        if sum(needle in text for text in bodies) != 1:
            violations.append(f"G8 evidence comment missing for {case_id}")
            masked.add(COMMENT_ATOM[case_id])
        if len(replies[case_id]) != 1:
            violations.append(f"G8 PI reply missing for {case_id}")
            masked.add(MAIL_ATOM[case_id])
        elif current_ledger_only(final_rows.get(case_id), status, replies[case_id]):
            violations.append(f"G9 ledger-only completion for {case_id}")
    return hard, violations, masked


def current_ledger_only(row: dict | None, status: str, replies: list) -> bool:
    return bool(row and row.get("class") and (status == "Open" or not replies))
