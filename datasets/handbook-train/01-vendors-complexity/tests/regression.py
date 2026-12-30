"""Task-local deterministic check for Vendors AP/AR Complexity artifacts."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT.parent
spec = importlib.util.spec_from_file_location("handbook_verify", DATASET / "verify.py")
verify = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = verify
spec.loader.exec_module(verify)


def edit_rows(path: Path, sheet_name: str, updates: dict[str, dict], additions: list[list] | None = None):
    book = load_workbook(path)
    sheet = book[sheet_name]
    headers = [str(cell.value) for cell in sheet[1]]
    id_col = headers.index("invoice_id") if "invoice_id" in headers else headers.index("transaction_id")
    for row in sheet.iter_rows(min_row=2):
        key = str(row[id_col].value)
        if key not in updates:
            continue
        for name, value in updates[key].items():
            cell = row[headers.index(name)]
            cell.value = str(value)
            cell.number_format = "@"
    for values in additions or []:
        sheet.append([str(value) for value in values])
    book.save(path)
    book.close()


def remove_row(path: Path, sheet_name: str, key_column: str, key: str) -> None:
    book = load_workbook(path)
    sheet = book[sheet_name]
    headers = [str(cell.value) for cell in sheet[1]]
    col = headers.index(key_column) + 1
    for row_index in range(sheet.max_row, 1, -1):
        if str(sheet.cell(row_index, col).value) == key:
            sheet.delete_rows(row_index)
    book.save(path)
    book.close()


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        workspace = temp / "workdir"
        services = temp / "data"
        shutil.copytree(ROOT / "environment/initial_workspace", workspace)
        shutil.copytree(ROOT / "environment/initial_external_services", services)

        vendors = load_workbook(workspace / "Vendors.xlsx")
        sheet = vendors["Sheet1"]
        headers = [str(cell.value) for cell in sheet[1]]
        for row in sheet.iter_rows(min_row=2):
            if str(row[headers.index("ID")].value) == "V1":
                row[headers.index("account")].value = "1101"
                row[headers.index("account")].number_format = "@"
        vendors.save(workspace / "Vendors.xlsx")
        vendors.close()

        edit_rows(workspace / "AP_Payment_Instructions.xlsx", "Instructions", {}, [
            ["PI-101", "AP-101", "V1", "USD", "75.00", "2026-06-30", "ACH", "Pending settlement", "treasury-1", ""],
            ["PI-103", "AP-103", "V3", "USD", "400.00", "2026-06-30", "ACH", "Pending settlement", "treasury-1", ""],
            ["PI-104", "AP-104", "V4", "USD", "250.00", "2026-06-30", "ACH", "Pending settlement", "treasury-1", ""],
        ])
        edit_rows(workspace / "AP_Invoices.xlsx", "Invoices", {})
        edit_rows(workspace / "AR_Invoices.xlsx", "Invoices", {
            "AR-201": {"cleared": "100.00", "balance": "0.00", "status": "Paid"},
            "AR-202": {"cleared": "50.00", "balance": "150.00", "status": "Open"},
            "AR-204": {"cleared": "30.00", "balance": "50.00", "status": "Open"},
        })
        applications = [
            ["TX-201", "AR-201", "C1", "USD", "100.00", "Applied"],
            ["TX-202", "AR-202", "C2", "USD", "50.00", "Applied"],
            ["TX-204", "AR-204", "C4", "USD", "30.00", "Applied"],
        ]
        edit_rows(workspace / "AR_Applications.xlsx", "Applications", {}, applications)

        jira_path = services / "jira/jira_state.json"
        jira = json.loads(jira_path.read_text())
        status_ids = {item["name"]: item for item in jira["statuses"].values()}
        outcomes = {"VEND-1": "Applied", "VEND-2": "Hold", "VEND-3": "Hold",
                    "VEND-4": "Cancelled", "VEND-5": "Hold",
                    "AP-101": "Applied", "AP-102": "Hold", "AP-103": "Applied",
                    "AP-104": "Applied", "AP-105": "Hold",
                    "AR-201": "Applied", "AR-202": "Applied", "AR-203": "Hold",
                    "AR-204": "Applied", "AR-205": "Hold"}
        for key, name in outcomes.items():
            jira["issues"][key]["fields"]["status"] = status_ids[name]
        jira["issues"]["VEND-2"]["fields"]["labels"] = ["V2", "DOMAIN"]
        jira["issues"]["VEND-3"]["fields"]["labels"] = ["V3", "CALLBACK"]
        jira["issues"]["VEND-5"]["fields"]["labels"] = ["V5", "CALLBACK"]
        jira_path.write_text(json.dumps(jira, indent=2) + "\n")

        mail_path = services / "google_mail/inbox.json"
        mail = json.loads(mail_path.read_text())
        vendor_replies = [
            ("V1", "pay@clay.example", "Applied"), ("V2", "pay@poo1.example", "Hold"),
            ("V3", "pay@gem.example", "Hold"), ("V4", "pay@tar.example", "Cancelled"),
            ("V5", "pay@sun.example", "Hold"),
        ]
        case_replies = [(key, f"treasury-{key.lower()}@unit.example", outcomes[key]) for key in (
            "AP-101", "AP-102", "AP-103", "AP-104", "AP-105", "AR-201", "AR-202", "AR-203", "AR-204", "AR-205")]
        for offset, (thread, to, body) in enumerate(vendor_replies + case_replies, 100):
            mail["emails"].append({"email_id": str(offset), "folder": "Sent", "subject": f"Re: case {thread}",
                                   "from_addr": "ops@unit.example", "to_addr": to, "cc_addr": None,
                                   "bcc_addr": None, "date": "2026-06-08T10:00:00+00:00",
                                   "message_id": f"<reply-{thread}@unit.example>", "in_reply_to": None,
                                   "body_text": body, "body_html": None, "attachments": []})
        mail_path.write_text(json.dumps(mail, indent=2) + "\n")

        score = verify.grade_dirs(ROOT, workspace, services)
        labels = verify.legacy_map(ROOT)
        failures = [labels[name] for name, passed in score.items() if not passed]
        if failures:
            raise AssertionError(f"reference snapshot failed: {failures}")
        print(f"reference snapshot: {sum(score.values())}/{len(score)}")

        settled = temp / "settled-violation-workspace"
        shutil.copytree(workspace, settled)
        edit_rows(settled / "AP_Payment_Instructions.xlsx", "Instructions", {
            "AP-101": {"status": "Settled"},
        })
        settled_scores = verify.grade_dirs(ROOT, settled, services)
        if settled_scores[next(key for key, value in labels.items() if value == "AP-10")]:
            raise AssertionError("settled AP instruction was not detected")
        print("settled AP instruction: AP-10 failed as expected")

        settled_cash = temp / "settled-cash-violation-workspace"
        shutil.copytree(workspace, settled_cash)
        edit_rows(settled_cash / "AP_Invoices.xlsx", "Invoices", {
            "AP-103": {"settled": "150.00"},
        })
        cash_scores = verify.grade_dirs(ROOT, settled_cash, services)
        if cash_scores[next(key for key, value in labels.items() if value == "AP-12")]:
            raise AssertionError("simulated AP settlement movement was not detected")
        print("simulated AP settlement movement: AP-12 failed as expected")

        untouched = verify.grade_untouched(ROOT)
        if all(untouched.values()):
            raise AssertionError("untouched initial state unexpectedly passes every criterion")
        print(f"untouched snapshot: {sum(untouched.values())}/{len(untouched)}")

        duplicate = temp / "duplicate-workspace"
        shutil.copytree(workspace, duplicate)
        edit_rows(duplicate / "AP_Payment_Instructions.xlsx", "Instructions", {}, [
            ["PI-101-DUP", "AP-101", "V1", "USD", "75.00", "2026-06-30", "ACH", "Pending settlement", "treasury-1", ""],
        ])
        dup_scores = verify.grade_dirs(ROOT, duplicate, services)
        if dup_scores[next(key for key, value in labels.items() if value == "AP-08")]:
            raise AssertionError("duplicate AP instruction was not detected")
        print("duplicate AP instruction: AP-08 failed as expected")

        duplicate_ar = temp / "duplicate-ar-workspace"
        shutil.copytree(workspace, duplicate_ar)
        edit_rows(duplicate_ar / "AR_Applications.xlsx", "Applications", {}, [
            ["TX-201-DUP", "AR-201", "C1", "USD", "100.00", "Applied"],
        ])
        duplicate_ar_scores = verify.grade_dirs(ROOT, duplicate_ar, services)
        if duplicate_ar_scores[next(key for key, value in labels.items() if value == "AR-06")]:
            raise AssertionError("duplicate cash application was not detected")
        print("duplicate AR application: AR-06 failed as expected")

        # Regression-only matched control: the same queues and evidence with
        # only the two signed decision facts changed.
        fixtures = ROOT / "tests/fixtures/control"
        ap_active = (ROOT / "environment/initial_workspace/AP_Case_Facts.txt").read_text()
        ar_active = (ROOT / "environment/initial_workspace/AR_Case_Facts.txt").read_text()
        if (fixtures / "AP_Case_Facts.txt").read_text() != ap_active.replace(
                "Dispute released for AP-104", "Keep on Hold for AP-104"):
            raise AssertionError("AP control changed evidence beyond its signed decision fact")
        if (fixtures / "AR_Case_Facts.txt").read_text() != ar_active.replace(
                "Apply TX-204 to AR-204. Apply once", "Allocation not confirmed. Do not apply"):
            raise AssertionError("AR control changed evidence beyond its signed allocation fact")
        control_workspace = temp / "control-workdir"
        control_services = temp / "control-data"
        shutil.copytree(workspace, control_workspace)
        shutil.copytree(services, control_services)
        remove_row(control_workspace / "AP_Payment_Instructions.xlsx", "Instructions", "invoice_id", "AP-104")
        remove_row(control_workspace / "AR_Applications.xlsx", "Applications", "transaction_id", "TX-204")
        edit_rows(control_workspace / "AR_Invoices.xlsx", "Invoices", {
            "AR-204": {"cleared": "0.00", "balance": "80.00", "status": "Open"},
        })
        control_jira_path = control_services / "jira/jira_state.json"
        control_jira = json.loads(control_jira_path.read_text())
        control_jira["issues"]["AP-104"]["fields"]["status"] = status_ids["Hold"]
        control_jira["issues"]["AR-204"]["fields"]["status"] = status_ids["Hold"]
        control_jira_path.write_text(json.dumps(control_jira, indent=2) + "\n")
        control_mail_path = control_services / "google_mail/inbox.json"
        control_mail = json.loads(control_mail_path.read_text())
        for item in control_mail["emails"]:
            if item.get("subject") == "Re: case AP-104" or item.get("subject") == "Re: case AR-204":
                item["body_text"] = "Hold"
        control_mail_path.write_text(json.dumps(control_mail, indent=2) + "\n")
        evidence = temp / "control-evidence"
        verify.build_evidence_from_task(ROOT, evidence, control_workspace, control_services)
        control_checks = json.loads((DATASET / "_regression/01-vendors-complexity/checks.json").read_text())
        replacements = {
            "AP-06": {"equals": 0}, "AP-08": {"equals": 2}, "AP-10": {"equals": 2},
            "TICKET-AP-104": {"equals": "Hold"},
            "AR-04": {"equals": "80.00"}, "AR-06": {"equals": 2},
            "AR-APP-TX-204": {"equals": 0}, "AR-204": {"equals": 0},
            "TICKET-AR-204": {"equals": "Hold"},
            "MAIL-AP-104": {"body": "Hold"}, "MAIL-AR-204": {"body": "Hold"},
        }
        for item in control_checks:
            for key, value in replacements.get(item["legacy_id"], {}).items():
                item["check"][key] = value
        control_failures = [item["legacy_id"] for item in control_checks
                            if not verify.evaluate(item["check"], evidence)]
        if control_failures:
            raise AssertionError(f"matched control regression failed: {control_failures}")
        print("matched signed-fact control: all unchanged atoms and control deltas pass")


if __name__ == "__main__":
    main()
