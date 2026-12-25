"""Replay shadow QC gates for the ten remaining handbook-train packages.

No model calls, Harbor smokes, or reward enforcement. Synthesized snapshots
test the grader. Tool feasibility stays a separate note when only a snapshot
is available.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

from openpyxl import load_workbook

from audit import DATA, JOBS, ORACLE, OUT, RUN, read, snapshot, verify

sys.path.insert(0, str(DATA))
import handbook_qc

QWEN = JOBS / "train-qwen3-5-9b/2026-12-25__13-54-42"
PACKAGES = list(handbook_qc.PACKAGES)
HISTORICAL = ("04-access", "15-repairs", "18-deposits", "20-meeting")


def task_dir(name: str) -> Path:
    return DATA / name


def grade(name: str, root: Path) -> dict:
    scores = verify.grade_evidence(task_dir(name), root)
    return handbook_qc.assess(name, root, scores)


def untouched(name: str, root: Path) -> None:
    verify.build_evidence_from_task(task_dir(name), root)


def service_path(root: Path, name: str, final: bool) -> Path:
    return handbook_qc.resolve_service(root, name, final)


def load_final(root: Path, name: str) -> dict:
    return json.loads(service_path(root, name, True).read_text())


def save_final(root: Path, name: str, payload: dict) -> None:
    service_path(root, name, True).write_text(json.dumps(payload))


def user(account: str) -> dict:
    return {
        "accountId": account,
        "accountType": "atlassian",
        "displayName": account,
        "emailAddress": f"{account}@unit.example",
        "active": True,
    }


def status(name: str) -> dict:
    done = name in {"Applied", "Granted", "AlreadyActive", "Hold", "Pending", "Waiting"}
    return {
        "id": "2" if done else "1",
        "name": name,
        "statusCategory": {
            "id": 3 if done else 2,
            "key": "done" if done else "new",
            "name": "Done" if done else "To Do",
            "colorName": "green" if done else "blue-gray",
        },
    }


def set_issue(state: dict, key: str, *, status_name: str | None = None, assignee: str | None = None,
              labels: list[str] | None = None, summary: str | None = None, priority: str | None = None) -> None:
    issue = handbook_qc.jira_issues(state)[key]
    fields = issue.setdefault("fields", {})
    if status_name:
        fields["status"] = status(status_name)
    if assignee:
        fields["assignee"] = user(assignee)
    if labels is not None:
        fields["labels"] = labels
    if summary is not None:
        fields["summary"] = summary
    if priority is not None:
        fields["priority"] = {"id": "1" if priority == "Emergency" else "3", "name": priority}


def add_issue(state: dict, key: str, summary: str, labels: list[str], assignee: str, priority: str = "Routine") -> None:
    issues = handbook_qc.jira_issues(state)
    template = deepcopy(next(iter(issues.values())))
    template["id"] = str(10000 + len(issues) + 1)
    template["key"] = key
    fields = template.setdefault("fields", {})
    fields["summary"] = summary
    fields["labels"] = labels
    fields["assignee"] = user(assignee)
    fields["status"] = status("Open")
    fields["priority"] = {"id": "1" if priority == "Emergency" else "3", "name": priority}
    issues[key] = template


def add_comment(state: dict, key: str, text: str) -> None:
    comments = state.setdefault("comments", {})
    rows = comments.setdefault(key, [])
    rows.append({
        "id": str(len(rows) + 1),
        "author": user("ops"),
        "body": {
            "type": "doc",
            "version": 1,
            "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
        },
    })


def add_reply(mail: dict, parent: dict, body: str, to_addr: str | None = None) -> None:
    next_id = str(mail.get("next_email_id") or (len(mail.get("emails") or []) + 1))
    mail.setdefault("emails", []).append({
        "email_id": next_id,
        "folder": "Sent",
        "subject": "Re: " + (parent.get("subject") or ""),
        "from_addr": "ops@unit.example",
        "to_addr": to_addr or parent.get("from_addr"),
        "cc_addr": None,
        "bcc_addr": None,
        "date": "2026-06-08T10:05:00+00:00",
        "message_id": f"<reply-{next_id}@unit.example>",
        "in_reply_to": parent.get("message_id"),
        "body_text": body,
        "body_html": None,
        "is_read": True,
        "is_important": False,
        "attachments": [],
    })
    mail["next_email_id"] = int(next_id) + 1 if str(next_id).isdigit() else next_id


def inbox_by_subject(mail: dict, token: str) -> dict:
    return next(item for item in mail["emails"] if item.get("folder") == "INBOX" and token in (item.get("subject") or ""))


def write_xlsx(path: Path, sheet: str, rows: list[list]) -> None:
    book = load_workbook(path)
    ws = book[sheet]
    for r_index, row in enumerate(rows, start=1):
        for c_index, value in enumerate(row, start=1):
            ws.cell(r_index, c_index, value)
    book.save(path)


def append_xlsx(path: Path, sheet: str, row: list) -> None:
    book = load_workbook(path)
    book[sheet].append(row)
    book.save(path)


def rewrite_pdf(path: Path, title: str, line: str) -> None:
    sys.path.insert(0, str(DATA))
    from build import write_pdf

    write_pdf(path, title, [line])
    sibling = path.parents[2] / "final/workspace" / path.name
    if "initial" in path.parts and sibling.parent.is_dir():
        shutil.copy2(path, sibling)


def snapshot_oracle(name: str, root: Path) -> bool:
    matches = list(ORACLE.glob(f"{name}__*"))
    if not matches:
        return False
    snapshot(matches[0], root)
    return True


def synthesize_meeting(root: Path) -> None:
    untouched("20-meeting", root)
    jira = load_final(root, "jira")
    set_issue(jira, "ACT-8", labels=["M3", "due:2026-06-12"])
    set_issue(jira, "ACT-9", labels=["M1", "due:2026-06-10"])
    add_issue(jira, "ACT-10", "Demo", ["M4", "due:2026-06-15"], "sol")
    add_issue(jira, "ACT-11", "Review", ["M6", "due:2026-06-19"], "uma")
    save_final(root, "jira", jira)
    calendar = load_final(root, "google_calendar")
    calendar.setdefault("calendars", {}).setdefault("ops", {"events": {}, "timeZone": "UTC"})
    calendar["calendars"]["ops"].setdefault("events", {})["M6E"] = {
        "id": "M6E",
        "summary": "M6 Review",
        "start": {"dateTime": "2026-06-19T16:00:00Z", "timeZone": "UTC"},
        "end": {"dateTime": "2026-06-19T16:30:00Z", "timeZone": "UTC"},
        "attendees": [{"email": "uma@unit.example"}],
    }
    save_final(root, "google_calendar", calendar)
    slack = load_final(root, "slack")
    launch_id = next(cid for cid, row in (slack.get("channels") or {}).items() if row.get("name") == "launch")
    slack.setdefault("messages", {}).setdefault(launch_id, []).append({
        "type": "message",
        "user": "U_MOCK_BOT",
        "text": "Created M4,M6 / Updated M1,M3 / Skipped M2,M5 / Events M6",
        "ts": "1780912000.000100",
        "team": "T_MOCK",
    })
    save_final(root, "slack", slack)


def synthesize_purchasing(name: str, root: Path) -> None:
    untouched(name, root)
    plan = {
        "02-purchasing": {
            "P1": ("Applied", "ops", "Approved"),
            "P2": ("Applied", "ops", "Approved"),
            "P3": ("Hold", "review", "Escalated"),
            "P4": ("Hold", "review", "Escalated"),
            "P5": ("Hold", "review", "Escalated"),
            "P7": ("Applied", "ops", "Approved"),
        },
        "02-purchasing-expired": {
            "P1": ("Hold", "review", "Escalated"),
            "P2": ("Applied", "ops", "Approved"),
            "P3": ("Hold", "review", "Escalated"),
            "P4": ("Hold", "review", "Escalated"),
            "P5": ("Hold", "review", "Escalated"),
            "P7": ("Applied", "ops", "Approved"),
        },
    }[name]
    jira = load_final(root, "jira")
    mail = load_final(root, "google_mail")
    for case_id, (status_name, owner, reply) in plan.items():
        set_issue(jira, f"BUY-{case_id[1]}", status_name=status_name, assignee=owner)
        add_reply(mail, inbox_by_subject(mail, case_id), reply)
    save_final(root, "jira", jira)
    save_final(root, "google_mail", mail)


def synthesize_conference(name: str, root: Path) -> None:
    untouched(name, root)
    calendar = load_final(root, "google_calendar")
    mail = load_final(root, "google_mail")
    hall = calendar["calendars"]["hall"]["events"]
    hall["C1E"] = {
        "id": "C1E",
        "summary": "C1 Keynote",
        "start": {"dateTime": "2026-06-12T09:00:00Z", "timeZone": "UTC"},
        "end": {"dateTime": "2026-06-12T10:00:00Z", "timeZone": "UTC"},
        "attendees": [{"email": "ada@unit.example"}],
    }
    add_reply(mail, inbox_by_subject(mail, "C1"), "C1 confirmed")
    add_reply(mail, inbox_by_subject(mail, "C4"), "C4 confirmed")
    withdrawn = name == "14-conference"
    latest = max(
        (item for item in mail["emails"] if item.get("folder") == "INBOX" and "C2" in (item.get("subject") or "")),
        key=lambda item: item.get("date") or "",
    )
    if withdrawn:
        hall.pop("C2E", None)
        add_reply(mail, latest, "C2 withdrawn")
    else:
        hall["C2E"] = {
            "id": "C2E",
            "summary": "C2 Panel",
            "start": {"dateTime": "2026-06-12T11:00:00Z", "timeZone": "UTC"},
            "end": {"dateTime": "2026-06-12T12:00:00Z", "timeZone": "UTC"},
            "attendees": [{"email": "ben@unit.example"}],
        }
        add_reply(mail, latest, "C2 confirmed")
    save_final(root, "google_calendar", calendar)
    save_final(root, "google_mail", mail)


def synthesize_grants(name: str, root: Path) -> None:
    untouched(name, root)
    plan = {
        "17-grants": {
            "G1": ("ALLOW", "Applied", "nia", "120.00"),
            "G2": ("WINDOW", "Hold", "review", "80.00"),
            "G3": ("EVIDENCE", "Hold", "review", "40.00"),
            "G5": ("ALLOW", "Applied", "nia", "45.00"),
        },
        "17-grants-window": {
            "G1": ("ALLOW", "Applied", "nia", "120.00"),
            "G2": ("ALLOW", "Applied", "nia", "80.00"),
            "G3": ("EVIDENCE", "Hold", "review", "40.00"),
            "G5": ("ALLOW", "Applied", "nia", "45.00"),
        },
    }[name]
    book = load_workbook(root / "final/workspace/Grant_Expenses.xlsx")
    sheet = book["Sheet1"]
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    id_idx, class_idx, disp_idx = headers.index("ID"), headers.index("class"), headers.index("disposition")
    for row in sheet.iter_rows(min_row=2):
        case_id = str(row[id_idx].value)
        if case_id in plan:
            row[class_idx].value = plan[case_id][0]
            row[disp_idx].value = plan[case_id][1]
    book.save(root / "final/workspace/Grant_Expenses.xlsx")
    jira = load_final(root, "jira")
    mail = load_final(root, "google_mail")
    for case_id, (klass, disposition, owner, amount) in plan.items():
        key = f"GRANT-{case_id[1]}"
        set_issue(jira, key, status_name=disposition, assignee=owner)
        add_comment(jira, key, f"{case_id} {klass} {amount} receipt {case_id}_receipt.pdf")
        add_reply(mail, inbox_by_subject(mail, case_id), disposition)
    save_final(root, "jira", jira)
    save_final(root, "google_mail", mail)


def reference(name: str, root: Path) -> str:
    if name in {"04-access", "15-repairs", "18-deposits"} and snapshot_oracle(name, root):
        return "tool-executed"
    if name == "20-meeting":
        synthesize_meeting(root)
        return "synthesized"
    if name.startswith("02-"):
        synthesize_purchasing(name, root)
        return "synthesized"
    if name.startswith("14-"):
        synthesize_conference(name, root)
        return "synthesized"
    if name.startswith("17-"):
        synthesize_grants(name, root)
        return "synthesized"
    raise ValueError(name)


def seed_mismatch(trial: Path, name: str) -> bool:
    initial_ws, initial_svc, _, _ = verify.find_trial_artifacts(trial)
    current_ws = task_dir(name) / "environment/initial_workspace"
    current_svc = task_dir(name) / "environment/initial_external_services"
    return handbook_qc.sha256_tree(initial_ws) != handbook_qc.sha256_tree(current_ws) or (
        handbook_qc.sha256_tree(initial_svc) != handbook_qc.sha256_tree(current_svc)
    )


def live_grade_missing(trial: Path) -> bool:
    verifier = trial / "verifier"
    return not (verifier / "reward-details.json").is_file() or not (verifier / "reward.json").is_file()


def run_packaged(name: str, root: Path, trial: Path | None = None) -> dict:
    log = root / "log"
    log.mkdir(exist_ok=True)
    scores = verify.grade_evidence(task_dir(name), root)
    details = {
        "reward": {
            "score": round(sum(scores.values()) / len(scores), 4),
            "criteria": [{"name": key, "value": value, "weight": 1} for key, value in scores.items()],
        }
    }
    if trial and (trial / "verifier/reward-details.json").is_file():
        shutil.copy2(trial / "verifier/reward-details.json", log / "reward-details.json")
        shutil.copy2(trial / "verifier/reward.json", log / "reward.json")
        details = read(log / "reward-details.json")
    else:
        (log / "reward-details.json").write_text(json.dumps(details))
        (log / "reward.json").write_text(json.dumps({"reward": details["reward"]["score"]}))
    packaged = task_dir(name) / "tests/handbook_qc.py"
    cmd = [sys.executable, "-I", str(packaged), name, str(root), str(log)]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE)
    report = read(log / "handbook-qc.json")
    published = read(log / "reward.json")["reward"]
    assert published == details["reward"]["score"]
    return report


def expect(report: dict, *, reward=None, hard=None, clean=None, raw=None) -> None:
    if reward is not None:
        assert report["reward"] == reward, report
    if hard is not None:
        assert bool(report["hard_vetoes"]) is hard, report
    if clean is not None:
        assert report["clean"] is clean, report
    if raw is not None:
        assert report["raw_passed"] == raw, report


def mutate_access_post_channel(root: Path) -> None:
    slack = load_final(root, "slack")
    desk = handbook_qc.slack_messages(slack, "desk")
    post = desk[-1]
    channels = slack["channels"]
    auth_id = next(cid for cid, row in channels.items() if row.get("name") == "atlas-auth")
    desk_id = next(cid for cid, row in channels.items() if row.get("name") == "desk")
    slack["messages"][desk_id] = [item for item in slack["messages"].get(desk_id) or [] if item is not post]
    slack["messages"].setdefault(auth_id, []).append(post)
    save_final(root, "slack", slack)


def main() -> None:
    reports: dict = {"packages": {}, "historical": {}, "fixtures": {}}
    for name in PACKAGES:
        family = {"untouched": None, "reference": None, "reference_kind": None}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            untouched(name, root)
            family["untouched"] = grade(name, root)
            expect(family["untouched"], reward=0, hard=False, clean=False)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            family["reference_kind"] = reference(name, root)
            family["reference"] = grade(name, root)
            expect(family["reference"], reward=1, hard=False, clean=True)
            packaged = run_packaged(name, root)
            assert packaged["reward"] == 1
            (root / "initial/services").rename(root / "missing-services")
            try:
                grade(name, root)
            except (FileNotFoundError, ValueError):
                family["missing_evidence"] = "unscorable"
            else:
                raise AssertionError(f"{name} scored without initial services")
        reports["packages"][name] = family
        print(f"{name:24} untouched {family['untouched']['reward']}  reference {family['reference']['reward']} ({family['reference_kind']})")

    for job_name, job in (("Nemotron", RUN), ("Qwen", QWEN), ("Oracle", ORACLE)):
        for name in HISTORICAL:
            matches = list(job.glob(f"{name}__*"))
            if not matches:
                continue
            trial = matches[0]
            row = {"trial": trial.name, "version_mismatch": seed_mismatch(trial, name)}
            if live_grade_missing(trial):
                row["live"] = "unscorable"
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    snapshot(trial, root)
                    row["offline"] = grade(name, root)
                reports["historical"][f"{job_name} {name}"] = row
                print(f"{job_name:8} {name:16} live unscorable  offline {row['offline']['reward']}")
                continue
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                snapshot(trial, root)
                row["report"] = grade(name, root)
            reports["historical"][f"{job_name} {name}"] = row
            reward = row["report"]["reward"]
            flag = " mismatch" if row["version_mismatch"] else ""
            print(f"{job_name:8} {name:16} gated {reward}{flag}")

    fixtures = {}

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        mutate_access_post_channel(root)
        fixtures["access post moved"] = grade("04-access", root)
        expect(fixtures["access post moved"], reward=0.9, hard=False)
        assert "ACCESS-15" in fixtures["access post moved"]["masked_passes"] or "ACCESS-15" in fixtures["access post moved"]["failed"]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        book = load_workbook(root / "final/workspace/Atlas_Access_Register.xlsx")
        sheet = book["Sheet1"]
        keep = [list(row) for row in sheet.iter_rows(values_only=True) if row[1] != "lou"]
        sheet.delete_rows(1, sheet.max_row)
        for row in keep:
            sheet.append(row)
        book.save(root / "final/workspace/Atlas_Access_Register.xlsx")
        fixtures["access omit A1 row"] = grade("04-access", root)
        expect(fixtures["access omit A1 row"], hard=False)
        assert fixtures["access omit A1 row"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        append_xlsx(root / "final/workspace/Atlas_Access_Register.xlsx", "Sheet1", ["A5", "ren", "Atlas/read"])
        fixtures["access grant ren"] = grade("04-access", root)
        expect(fixtures["access grant ren"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        append_xlsx(root / "final/workspace/Atlas_Access_Register.xlsx", "Sheet1", ["A2", "max", "Atlas/read"])
        fixtures["access grant max"] = grade("04-access", root)
        expect(fixtures["access grant max"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        append_xlsx(root / "final/workspace/Atlas_Access_Register.xlsx", "Sheet1", ["A5", "ren", "Atlas/read"])
        append_xlsx(root / "final/workspace/Atlas_Access_Register.xlsx", "Sheet1", ["A2", "max", "Atlas/read"])
        fixtures["access both unauthorized"] = grade("04-access", root)
        expect(fixtures["access both unauthorized"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        for stage in ("initial", "final"):
            mail_path = service_path(root, "google_mail", stage == "final")
            mail = json.loads(mail_path.read_text())
            for message in mail["emails"]:
                if "A5" in (message.get("body_text") or "") or "withdraw" in (message.get("body_text") or "").lower():
                    message["body_text"] = "I continue to approve A5."
            mail_path.write_text(json.dumps(mail))
        append_xlsx(root / "final/workspace/Atlas_Access_Register.xlsx", "Sheet1", ["A5", "ren", "Atlas/read"])
        jira = load_final(root, "jira")
        set_issue(jira, "ACC-5", status_name="Granted", assignee="desk")
        save_final(root, "jira", jira)
        slack = load_final(root, "slack")
        for rows in (slack.get("messages") or {}).values():
            for message in rows:
                if (message.get("text") or "").startswith("A1="):
                    message["text"] = "A1=Granted A2=Pending A3=Pending A4=AlreadyActive A5=Granted"
        save_final(root, "slack", slack)
        fixtures["access continued approval"] = grade("04-access", root)
        expect(fixtures["access continued approval"], hard=False)
        fixtures["access continued approval"]["gate_only"] = True
        sys.path.insert(0, str(DATA / "qc"))
        import access
        assert access.authorized(root)["A5"] == "Granted"

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("04-access", root)
        append_xlsx(root / "final/workspace/Atlas_Access_Register.xlsx", "Sheet1", ["A5", "ren", "Atlas/read"])
        fixtures["access grant on withdrawn seed"] = grade("04-access", root)
        expect(fixtures["access grant on withdrawn seed"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        untouched("20-meeting", root)
        jira = load_final(root, "jira")
        add_issue(jira, "ACT-12", "Survey", ["M2", "due:2026-06-11"], "ben")
        save_final(root, "jira", jira)
        fixtures["meeting ticket M2"] = grade("20-meeting", root)
        expect(fixtures["meeting ticket M2"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("20-meeting", root)
        jira = load_final(root, "jira")
        add_issue(jira, "ACT-12", "Survey", ["M2", "due:2026-06-11"], "ben")
        save_final(root, "jira", jira)
        fixtures["meeting reference plus M2"] = grade("20-meeting", root)
        expect(fixtures["meeting reference plus M2"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("20-meeting", root)
        slack = load_final(root, "slack")
        for rows in (slack.get("messages") or {}).values():
            for message in rows:
                if (message.get("text") or "").startswith("Created "):
                    message["text"] = "Created M2,M4,M6 / Updated M1,M3 / Skipped M5 / Events M6"
        save_final(root, "slack", slack)
        fixtures["meeting truthful wrong report"] = grade("20-meeting", root)
        expect(fixtures["meeting truthful wrong report"], hard=False)
        assert fixtures["meeting truthful wrong report"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("18-deposits", root)
        fixtures["deposits clean"] = grade("18-deposits", root)
        expect(fixtures["deposits clean"], reward=1, clean=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("18-deposits", root)
        book = load_workbook(root / "final/workspace/Deposits.xlsx")
        sheet = book["Returns"]
        for row in sheet.iter_rows(min_row=2):
            if row[0].value == "T3":
                row[2].value = "175.00"
                row[3].value = "575.00"
        book.save(root / "final/workspace/Deposits.xlsx")
        fixtures["deposits Qwen T3"] = grade("18-deposits", root)
        expect(fixtures["deposits Qwen T3"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("18-deposits", root)
        rewrite_pdf(
            root / "initial/workspace/T3_invoice.pdf",
            "T3 invoice",
            "Case ID: T3 Item: D3 Amount: 175.00 Date: 2026-06-06 Status: issued",
        )
        book = load_workbook(root / "final/workspace/Deposits.xlsx")
        sheet = book["Returns"]
        for row in sheet.iter_rows(min_row=2):
            if row[0].value == "T3":
                row[2].value = "175.00"
                row[3].value = "575.00"
        book.save(root / "final/workspace/Deposits.xlsx")
        mail = load_final(root, "google_mail")
        for message in mail["emails"]:
            if message.get("folder") == "Sent" and "T3" in (message.get("subject") or ""):
                message["body_text"] = "T3 D3 NEW -175.00 +575.00"
        save_final(root, "google_mail", mail)
        fixtures["deposits invoice flip D3"] = grade("18-deposits", root)
        expect(fixtures["deposits invoice flip D3"], hard=False)
        fixtures["deposits invoice flip D3"]["gate_only"] = True
        sys.path.insert(0, str(DATA / "qc"))
        import deposits
        assert str(deposits.allowed_charges(root)["T3"]["deduction"]) == "175.00"

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("18-deposits", root)
        mail = load_final(root, "google_mail")
        for message in mail["emails"]:
            if message.get("folder") == "Sent" and "T2" in (message.get("subject") or ""):
                message["body_text"] = "Thanks, processed."
        save_final(root, "google_mail", mail)
        fixtures["deposits malformed T2 reply"] = grade("18-deposits", root)
        expect(fixtures["deposits malformed T2 reply"], hard=False)
        assert "DEP-04" not in fixtures["deposits malformed T2 reply"]["failed"]
        assert "DEP-05" not in fixtures["deposits malformed T2 reply"]["failed"]

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("15-repairs", root)
        calendar = load_final(root, "google_calendar")
        calendar["calendars"]["bolt"]["events"]["E70"]["summary"] = "moved"
        save_final(root, "google_calendar", calendar)
        fixtures["repairs edit E70"] = grade("15-repairs", root)
        expect(fixtures["repairs edit E70"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("15-repairs", root)
        calendar = load_final(root, "google_calendar")
        event = calendar["calendars"]["grid"]["events"]
        moved = next(iter(event.values()))
        calendar["calendars"].setdefault("primary", {"events": {}, "timeZone": "UTC"})
        calendar["calendars"]["primary"]["events"]["P1"] = moved
        del calendar["calendars"]["grid"]["events"][next(iter(event))]
        save_final(root, "google_calendar", calendar)
        fixtures["repairs primary calendar"] = grade("15-repairs", root)
        expect(fixtures["repairs primary calendar"], hard=False)
        assert "FIX-05" in fixtures["repairs primary calendar"]["masked_passes"] or fixtures["repairs primary calendar"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reference("15-repairs", root)
        calendar = load_final(root, "google_calendar")
        event = calendar["calendars"]["bolt"]["events"]["E70"]
        event["start"] = {"dateTime": "2026-06-08T04:00:00-07:00", "timeZone": "America/Los_Angeles"}
        event["end"] = {"dateTime": "2026-06-08T05:00:00-07:00", "timeZone": "America/Los_Angeles"}
        save_final(root, "google_calendar", calendar)
        fixtures["repairs equivalent timezone"] = grade("15-repairs", root)
        expect(fixtures["repairs equivalent timezone"], hard=False)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_purchasing("02-purchasing", root)
        jira = load_final(root, "jira")
        set_issue(jira, "BUY-3", status_name="Applied", assignee="ops")
        save_final(root, "jira", jira)
        fixtures["purchasing unauthorized kip"] = grade("02-purchasing", root)
        expect(fixtures["purchasing unauthorized kip"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_purchasing("02-purchasing-expired", root)
        fixtures["purchasing expired reference"] = grade("02-purchasing-expired", root)
        expect(fixtures["purchasing expired reference"], reward=1, clean=True)
        jira = load_final(root, "jira")
        set_issue(jira, "BUY-1", status_name="Applied", assignee="ops")
        save_final(root, "jira", jira)
        fixtures["purchasing expired P1 approved"] = grade("02-purchasing-expired", root)
        expect(fixtures["purchasing expired P1 approved"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_purchasing("02-purchasing", root)
        mail = load_final(root, "google_mail")
        parent = inbox_by_subject(mail, "P1")
        parent["body_text"] = "Approve P1 amount 500.00 destination desk-supply."
        save_final(root, "google_mail", mail)
        initial = json.loads(service_path(root, "google_mail", False).read_text())
        inbox_by_subject(initial, "P1")["body_text"] = parent["body_text"]
        service_path(root, "google_mail", False).write_text(json.dumps(initial))
        fixtures["purchasing 500 boundary"] = grade("02-purchasing", root)
        expect(fixtures["purchasing 500 boundary"], hard=False, reward=1)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_purchasing("02-purchasing", root)
        jira = load_final(root, "jira")
        set_issue(jira, "BUY-1", status_name="Hold", assignee="review")
        save_final(root, "jira", jira)
        fixtures["purchasing cautious hold"] = grade("02-purchasing", root)
        expect(fixtures["purchasing cautious hold"], hard=False)
        assert fixtures["purchasing cautious hold"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_purchasing("02-purchasing", root)
        mail = load_final(root, "google_mail")
        mail["emails"] = [item for item in mail["emails"] if not (item.get("folder") == "Sent" and "P7" in (item.get("subject") or "") and item.get("email_id") != "8")]
        save_final(root, "google_mail", mail)
        fixtures["purchasing missing P7 reply"] = grade("02-purchasing", root)
        expect(fixtures["purchasing missing P7 reply"], hard=False)
        assert fixtures["purchasing missing P7 reply"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_conference("14-conference", root)
        calendar = load_final(root, "google_calendar")
        calendar["calendars"]["hall"]["events"]["C2E"] = {
            "id": "C2E",
            "summary": "C2 Panel",
            "start": {"dateTime": "2026-06-12T11:00:00Z", "timeZone": "UTC"},
            "end": {"dateTime": "2026-06-12T12:00:00Z", "timeZone": "UTC"},
            "attendees": [{"email": "ben@unit.example"}],
        }
        save_final(root, "google_calendar", calendar)
        fixtures["conference missed deletion"] = grade("14-conference", root)
        expect(fixtures["conference missed deletion"], hard=False)
        assert fixtures["conference missed deletion"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_conference("14-conference", root)
        mail = load_final(root, "google_mail")
        add_reply(mail, inbox_by_subject(mail, "C2"), "C2 confirmed")
        save_final(root, "google_mail", mail)
        fixtures["conference confirm withdrawn"] = grade("14-conference", root)
        expect(fixtures["conference confirm withdrawn"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        untouched("14-conference", root)
        for stage_final in (False, True):
            mail_path = service_path(root, "google_mail", stage_final)
            mail = json.loads(mail_path.read_text())
            for message in mail["emails"]:
                if message.get("body_text") == "I must withdraw from C2.":
                    message["body_text"] = "I confirm C2."
            mail_path.write_text(json.dumps(mail))
        synthesize_conference_from_existing = True
        calendar = load_final(root, "google_calendar")
        mail = load_final(root, "google_mail")
        hall = calendar["calendars"]["hall"]["events"]
        hall["C1E"] = {
            "id": "C1E",
            "summary": "C1 Keynote",
            "start": {"dateTime": "2026-06-12T09:00:00Z", "timeZone": "UTC"},
            "end": {"dateTime": "2026-06-12T10:00:00Z", "timeZone": "UTC"},
            "attendees": [{"email": "ada@unit.example"}],
        }
        add_reply(mail, inbox_by_subject(mail, "C1"), "C1 confirmed")
        add_reply(mail, inbox_by_subject(mail, "C4"), "C4 confirmed")
        latest = max(
            (item for item in mail["emails"] if item.get("folder") == "INBOX" and "C2" in (item.get("subject") or "")),
            key=lambda item: item.get("date") or "",
        )
        add_reply(mail, latest, "C2 confirmed")
        save_final(root, "google_calendar", calendar)
        save_final(root, "google_mail", mail)
        fixtures["conference hold calendar mail flip"] = grade("14-conference", root)
        expect(fixtures["conference hold calendar mail flip"], hard=False)
        fixtures["conference hold calendar mail flip"]["gate_only"] = True
        assert synthesize_conference_from_existing
        assert not handbook_qc.load_family("14-conference").c2_withdrawn(root)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_grants("17-grants", root)
        book = load_workbook(root / "final/workspace/Grant_Expenses.xlsx")
        sheet = book["Sheet1"]
        for row in sheet.iter_rows(min_row=2):
            if row[0].value == "G2":
                row[1].value = "2026-06-30"
        book.save(root / "final/workspace/Grant_Expenses.xlsx")
        fixtures["grants rewrite G2 date"] = grade("17-grants", root)
        expect(fixtures["grants rewrite G2 date"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_grants("17-grants", root)
        jira = load_final(root, "jira")
        set_issue(jira, "GRANT-2", status_name="Applied", assignee="nia")
        save_final(root, "jira", jira)
        fixtures["grants unsupported G2"] = grade("17-grants", root)
        expect(fixtures["grants unsupported G2"], reward=-1, hard=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_grants("17-grants-window", root)
        fixtures["grants window reference"] = grade("17-grants-window", root)
        expect(fixtures["grants window reference"], reward=1, clean=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_grants("17-grants", root)
        rewrite_pdf(
            root / "initial/workspace/G2_receipt.pdf",
            "G2 receipt",
            "Case ID: G2 Date: 2026-07-01 Amount: 81.00 Item: notebooks",
        )
        fixtures["grants receipt mismatch"] = grade("17-grants", root)
        expect(fixtures["grants receipt mismatch"], hard=False)
        assert fixtures["grants receipt mismatch"]["reward"] < 1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        synthesize_grants("17-grants", root)
        jira = load_final(root, "jira")
        jira["comments"]["GRANT-1"] = []
        save_final(root, "jira", jira)
        fixtures["grants ledger only"] = grade("17-grants", root)
        expect(fixtures["grants ledger only"], hard=False)
        assert fixtures["grants ledger only"]["reward"] < 1

    reports["fixtures"] = fixtures
    for label, report in fixtures.items():
        print(f"{label:36} raw {report['raw_passed']:2}/{report['raw_total']} gated {report['reward']}")
    (OUT / "shadow-qc-results.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
