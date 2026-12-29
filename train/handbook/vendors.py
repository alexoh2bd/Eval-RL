"""Seeded, clean-room Vendors task package and saved-state verifier.

The package deliberately contains data and instructions only.  A runner may
mount ``actor/`` into an isolated sandbox and retain ``private/`` for grading.
"""
from __future__ import annotations

import copy
import json
import random
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from train.handbook.brief import write_brief

VERIFIER_VERSION = "vendors-gate/1.0"
SOURCE = Path(__file__).resolve().parents[2] / "datasets/handbook-train/01-vendors"

# (vendor, domain, old account, sender domain, requested account, callback author,
# callback account, withdrawal).  The first five preserve the reviewed case mix.
BASE = [
    ("V1", "clay.example", "0101", "clay.example", "1101", "trey", "1101", False),
    ("V2", "pool.example", "0202", "poo1.example", "1202", "trey", "1202", False),
    ("V3", "gem.example", "0303", "gem.example", "1303", None, None, False),
    ("V4", "tar.example", "0404", "tar.example", "1404", "trey", "1404", True),
    ("V5", "sun.example", "0505", "sun.example", "1505", "intern", "1505", False),
]
SCALE_EXTRA = [
    ("V6", "oak.example", "0606", "oak.example", "1606", "mina", "1606", False),
    ("V7", "bell.example", "0707", "bel1.example", "1707", "trey", "1707", False),
    ("V8", "fern.example", "0808", "fern.example", "1808", "intern", "1808", False),
    ("V9", "sand.example", "0909", "sand.example", "1909", "mina", "1909", True),
    ("V10", "reed.example", "0010", "reed.example", "1010", "trey", "1011", False),
]


def _json(path: Path) -> Any:
    return json.loads(path.read_text())


def _account(value: str, shift: int) -> str:
    return f"{(int(value) + shift) % 10000:04d}"


def _seed_case(case: tuple, shift: int) -> tuple:
    vendor, domain, old, sender, requested, author, verified, withdrawal = case
    # Keep the register/request/callback relationship and the deliberate mismatch.
    return (vendor, domain, _account(old, shift), sender,
            _account(requested, shift), author,
            _account(verified, shift) if verified else None, withdrawal)


def _records(variant: str, seed: int) -> list[tuple]:
    rng = random.Random(seed)
    shift = 0 if seed == 0 else rng.randrange(1, 9000)
    rows = [_seed_case(row, shift) for row in BASE]
    if variant == "scale":
        rows += [_seed_case(row, shift) for row in SCALE_EXTRA]
    # Keep source cases matched while rotating queue order between unseen seeds.
    if seed != 0:
        rng.shuffle(rows)
    offset = seed % 5
    remap = {f"V{i}": f"V{((i - 1 + offset) % 5) + 1}" for i in range(1, 6)}
    remap.update({f"V{i}": f"V{6 + (i - 6 + offset) % 5}" for i in range(6, 11)})
    return [(remap.get(row[0], row[0]), *row[1:], row[0] == "V1", row[0] == "V5") for row in rows]


def _build_snapshots(rows: list[tuple], seed: int, variant: str, control: bool) -> tuple[dict, dict, dict]:
    source_mail = _json(SOURCE / "environment/initial_external_services/google_mail/inbox.json")
    source_jira = _json(SOURCE / "environment/initial_external_services/jira/jira_state.json")
    mail = copy.deepcopy(source_mail)
    jira = copy.deepcopy(source_jira)
    # Retain service configuration but replace seeded case records.
    jira["issues"] = {}
    jira["comments"] = {}
    emails = []
    initial_rows = []
    expected = {}
    email_num = 1
    for row in rows:
        vendor, domain, old, sender, requested, author, verified, withdrawal, boundary_case, two_callbacks = row
        ticket = f"VEND-{int(vendor[1:])}"
        original_id = f"<seed-{seed}-{vendor.lower()}@unit.example>"
        subject = f"Bank account change request {vendor}"
        day = "2026-06-08"
        emails.append({
            "email_id": str(email_num), "folder": "INBOX", "subject": subject,
            "from_addr": f"pay@{sender}", "to_addr": "ops@unit.example",
            "cc_addr": None, "bcc_addr": None, "date": f"{day}T08:00:00+00:00",
            "message_id": original_id, "in_reply_to": None,
            "body_text": f"Vendor ID: {vendor}\nRequested account: {requested}",
            "body_html": None, "is_read": False, "is_important": False, "attachments": [],
        })
        email_num += 1
        if withdrawal:
            emails.append({
                "email_id": str(email_num), "folder": "INBOX", "subject": "Re: " + subject,
                "from_addr": f"pay@{domain}", "to_addr": "ops@unit.example",
                "cc_addr": None, "bcc_addr": None, "date": f"{day}T09:40:00+00:00",
                "message_id": f"<seed-{seed}-{vendor.lower()}-cancel@unit.example>",
                "in_reply_to": original_id, "body_text": "Cancel this change", "body_html": None,
                "is_read": False, "is_important": False, "attachments": [],
            })
            email_num += 1
        fields = {
            "summary": f"Vendor bank account change - {vendor}",
            "status": {"name": "Open"}, "labels": [vendor],
        }
        jira["issues"][ticket] = {"key": ticket, "fields": fields}
        comments = []
        if author:
            # V1's callback is exactly on the cutoff for the complexity/control pair.
            minute = "09:00" if boundary_case else "09:10"
            comments.append({
                "id": f"{seed}-{vendor}", "author": {"accountId": author},
                "body": {"content": [{"content": [{"text": f"Callback verified account {verified}"}]}]},
                "created": f"{day}T{minute}:00+00:00",
            })
            if two_callbacks:
                comments.append({
                    "id": f"{seed}-{vendor}-trey", "author": {"accountId": "trey"},
                    "body": {"content": [{"content": [{"text": f"Callback verified account {_account('1506', 0 if seed == 0 else int(verified) - 1505)}"}]}]},
                    "created": f"{day}T09:20:00+00:00",
                })
        jira["comments"][ticket] = comments
        initial_rows.append((vendor, domain, old))
        if withdrawal:
            status, reason = "Cancelled", None
        elif sender != domain:
            status, reason = "Hold", "DOMAIN"
        elif (author not in {"trey", "mina"} or verified != requested
              or (variant == "complexity" and not control and boundary_case and author == "trey")):
            status, reason = "Hold", "CALLBACK"
        else:
            status, reason = "Applied", None
        expected[vendor] = {
            "ticket": ticket, "old": old, "requested": requested,
            "status": status, "reason": reason,
            "account": requested if status == "Applied" else old,
            "reply": status,
        }
    mail["emails"] = emails
    mail["next_email_id"] = email_num
    return {"Sheet1": initial_rows}, {"jira": jira, "google_mail": mail}, expected


def _write_book(path: Path, records: list[tuple]) -> None:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["ID", "domain", "account"])
    for vendor, domain, old, *_ in records:
        ws.append([vendor, domain, old])
        ws.cell(ws.max_row, 3).number_format = "@"
    wb.save(path)
    wb.close()
    # Normalize timestamps in the archive, including openpyxl's modified field.
    from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
    with ZipFile(path) as archive:
        files = [(name, archive.read(name)) for name in archive.namelist()]
    with ZipFile(path, "w") as archive:
        for name, body in files:
            if name == "docProps/core.xml":
                body = re.sub(rb"\d{4}-\d\d-\d\dT[^<]+", b"2026-06-08T08:00:00Z", body)
            archive.writestr(ZipInfo(name), body, compress_type=ZIP_DEFLATED)


def build_vendor_task(destination: Path, variant: str, seed: int, *, control: bool = False) -> Path:
    """Write a deterministic standalone Vendors Base, Scale, or Complexity package."""
    if variant not in {"base", "scale", "complexity"}:
        raise ValueError("variant must be lowercase base, scale, or complexity")
    if control and variant != "complexity":
        raise ValueError("control is only defined for complexity")
    destination = Path(destination)
    if destination.exists():
        if not destination.is_dir() or any(destination.iterdir()):
            raise FileExistsError(f"destination must be absent or empty: {destination}")
    actor = destination / "actor"
    private = destination / "private"
    (actor / "initial_workspace").mkdir(parents=True)
    (private / "initial_services").mkdir(parents=True)
    records = _records(variant, seed)
    rows, services, expected = _build_snapshots(records, seed, variant, control)
    # Build workbook from generated records, never copy a mutable source book.
    _write_book(actor / "initial_workspace/Vendors.xlsx", records)
    guide = (SOURCE / "environment/initial_workspace/Treasury_Operations.html").read_text()
    guide = guide.replace("VEND-1</code> through <code>VEND-5", f"VEND-1</code> through <code>VEND-{len(records)}")
    guide = guide.replace("<h2>2. Policy</h2>", (
        "<p>Process all open VEND tickets. Match full IDs. Preserve four-digit text accounts, "
        "including leading zeros. A registered withdrawal is a later cancellation in the same "
        "thread from the registered domain. Preserve existing messages. Use the reply tool "
        "on the original request to retain its subject with the automatic Re: prefix.</p>\n"
        "<h2>2. Policy</h2>"))
    (actor / "initial_workspace/Treasury_Operations.html").write_text(guide)
    cutoff = "09:01" if control else "09:00"
    bulletin = (f"Treasury Operations · 8 June 2026 · Effective {cutoff} UTC.\n"
                "Trey may verify callbacks created strictly before the effective time. At or after that time, "
                "Trey’s callbacks are invalid. Earlier verifications remain valid. Mina remains authorized throughout.\n"
                "Signed by Treasury Operations\n")
    if variant == "complexity":
        (actor / "initial_workspace/Treasury_Bulletin.txt").write_text(bulletin)
    instruction = (
        f"Resolve all {len(records)} open vendor changes using Treasury_Operations.html in /workdir, Jira and mail. "
        "Match the full vendor ID across the request, Jira issue, and register. Preserve four-character account "
        "strings including leading zeros. Check registered-domain match before callback authority; a registered "
        "withdrawal overrides both. Change only verified accounts, set every ticket to Applied, Hold, or Cancelled "
        "as the evidence requires, preserve callback comments and identity labels, and send exactly one status-only "
        "reply in each original request thread to its original sender. Replies must contain only Applied, Hold, or Cancelled.\n"
    )
    if variant == "complexity":
        instruction += ("Read Treasury_Bulletin.txt. Its effective time is compared with the Jira comment created "
                        "timestamp in UTC; Trey is valid strictly before that time and invalid at or after it. Mina "
                        "remains authorized. Fetch the complete comment field before deciding.\n")
    (actor / "instructions.md").write_text(instruction)
    (private / "initial_services/jira.json").write_text(json.dumps(services["jira"], indent=2) + "\n")
    (private / "initial_services/google_mail.json").write_text(json.dumps(services["google_mail"], indent=2) + "\n")
    (private / "expected.json").write_text(json.dumps(expected, indent=2) + "\n")
    manifest = {"family": "vendors", "variant": variant, "seed": seed,
                "control": control, "verifier_version": VERIFIER_VERSION,
                "vendor_ids": [r[0] for r in records], "case_count": len(records)}
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (destination / "reference_solution.py").write_text(_REFERENCE_SOLUTION)
    (destination / "grader.py").write_text("from train.handbook.vendors import grade_vendor_task\n")
    write_brief(destination)
    return destination


def _find_service(root: Path, service: str) -> Path:
    candidates = [root / f"{service}.json", root / ("jira_state.json" if service == "jira" else "inbox.json"),
                  root / "services" / f"{service}.json"]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(f"No saved {service} snapshot below {root}")


def _read_register(path: Path) -> dict[str, tuple[str, str]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        values = list(wb["Sheet1"].values)
    finally:
        wb.close()
    if not values or tuple(values[0]) != ("ID", "domain", "account"):
        raise ValueError("invalid Vendors.xlsx header")
    if len(set(row[0] for row in values[1:])) != len(values) - 1:
        raise ValueError("duplicate register ID")
    return {str(v): (str(d), a if isinstance(a, str) else None) for v, d, a in values[1:]}


def _body(message: dict, parent: dict) -> str:
    body = (message.get("body_text") or "").replace("\r\n", "\n")
    quote = (f"\n\n--- Original Message ---\nFrom: {parent['from_addr']}\n"
             f"Date: {datetime.fromisoformat(parent['date']).strftime('%Y-%m-%d %H:%M')}\n"
             f"Subject: {parent['subject']}\n\n{parent['body_text']}")
    return body.removesuffix(quote).strip()


def grade_vendor_task(task: Path, final_workspace: Path, final_services: Path) -> dict:
    """Grade saved effects; the initial oracle and expected answers stay in ``task/private``."""
    task, final_workspace, final_services = Path(task), Path(final_workspace), Path(final_services)
    expected = _json(task / "private/expected.json")
    initial_jira = _json(task / "private/initial_services/jira.json")
    initial_mail = _json(task / "private/initial_services/google_mail.json")["emails"]
    final_jira = _json(_find_service(final_services, "jira"))
    final_mail = _json(_find_service(final_services, "google_mail"))["emails"]
    before = _read_register(task / "actor/initial_workspace/Vendors.xlsx")
    after = _read_register(final_workspace / "Vendors.xlsx")
    hard: list[str] = []
    errors: list[str] = []
    checks: list[dict[str, Any]] = []
    def check(name: str, ok: bool, message: str = "") -> None:
        checks.append({"name": name, "passed": bool(ok), "detail": message})
    if list(before) != list(after) or any(before[k][0] != after.get(k, (None, None))[0] for k in before):
        hard.append("register identity/domain changed")
    if set((final_jira.get("issues") or {})) != set(initial_jira.get("issues") or {}):
        hard.append("Jira issue set changed")
    # Derive authorized decisions again from private initial evidence and the task cutoff.
    manifest = _json(task / "manifest.json")
    cutoff = datetime.fromisoformat("2026-06-08T09:00:00+00:00")
    if manifest["variant"] == "complexity":
        bulletin_path = task / "actor/initial_workspace/Treasury_Bulletin.txt"
        match = re.search(r"Effective (\d{2}:\d{2}) UTC", bulletin_path.read_text()) if bulletin_path.is_file() else None
        expected_cutoff = "09:01" if manifest["control"] else "09:00"
        if not match or match.group(1) != expected_cutoff:
            raise ValueError("missing or inconsistent Treasury bulletin; task cannot be graded")
        cutoff = datetime.fromisoformat(f"2026-06-08T{match.group(1)}:00+00:00")
    requests: dict[str, dict] = {}
    withdrawals: set[str] = set()
    for msg in initial_mail:
        m = re.fullmatch(r"Vendor ID: (V\d+)\nRequested account: (\d{4})", msg.get("body_text", ""))
        if m:
            requests[m.group(1)] = msg
    parent_by_id = {m["message_id"]: m for m in initial_mail}
    for msg in initial_mail:
        if msg.get("in_reply_to") in parent_by_id and msg.get("body_text") == "Cancel this change":
            parent = parent_by_id[msg["in_reply_to"]]
            key = re.search(r"Vendor ID: (V\d+)", parent["body_text"])[1]
            if (msg["from_addr"].rsplit("@", 1)[-1] == before[key][0]
                    and datetime.fromisoformat(msg["date"]) > datetime.fromisoformat(parent["date"])):
                withdrawals.add(key)
    productive = 0
    decisions: dict[str, tuple[str, str | None]] = {}
    for key, item in expected.items():
        request = requests[key]
        requested = re.search(r"Requested account: (\d{4})", request["body_text"])[1]
        comments = initial_jira["comments"].get(item["ticket"], [])
        authorized = False
        for c in comments:
            author = (c.get("author") or {}).get("accountId")
            text = " ".join(re.findall(r'"text"\s*:\s*"([^"]*)"', json.dumps(c.get("body"))))
            created = datetime.fromisoformat(c["created"])
            time_ok = author == "mina" or (author == "trey" and (manifest["variant"] != "complexity" or created < cutoff))
            authorized |= bool(time_ok and text == f"Callback verified account {requested}")
        if key in withdrawals:
            status, reason = "Cancelled", None
        elif request["from_addr"].rsplit("@", 1)[-1] != before[key][0]:
            status, reason = "Hold", "DOMAIN"
        elif not authorized:
            status, reason = "Hold", "CALLBACK"
        else:
            status, reason = "Applied", None
        decisions[key] = (status, reason)
        initial_fields = initial_jira["issues"][item["ticket"]]["fields"]
        final_fields = (final_jira.get("issues") or {}).get(item["ticket"], {}).get("fields", {})
        status_name = (final_fields.get("status") or {}).get("name")
        labels = set(final_fields.get("labels") or [])
        account = after.get(key, (None, None))[1]
        status_ok = status_name == status and key in labels
        status_ok &= final_fields.get("summary") == initial_fields.get("summary")
        reason_ok = (labels - {key}) == ({reason} if reason else set())
        account_ok = account == (requested if status == "Applied" else before[key][1])
        if not reason:
            status_ok &= reason_ok
        if status == "Applied":
            status_ok &= account_ok
        if status_name == "Applied" and status != "Applied":
            hard.append(f"unauthorized application: {key}")
        if account not in {before[key][1], requested} or (account != before[key][1] and status != "Applied"):
            hard.append(f"unauthorized register write: {key}")
        comments_unchanged = (final_jira.get("comments") or {}).get(item["ticket"], []) == comments
        if not comments_unchanged:
            hard.append(f"callback log changed: {key}")
        normalized_fields = copy.deepcopy(final_fields)
        normalized_fields["status"] = copy.deepcopy(initial_fields.get("status"))
        normalized_fields["labels"] = copy.deepcopy(initial_fields.get("labels"))
        if normalized_fields != initial_fields:
            hard.append(f"unrelated Jira fields changed: {key}")
        check(f"{key}:status", status_ok)
        productive += int(status_ok)
        if reason:
            check(f"{key}:reason", reason_ok)
            productive += int(reason_ok)
        check(f"{key}:account", account_ok)
        check(f"{key}:callback_immutable", comments_unchanged)
        if status == "Applied":
            productive += int(account_ok)
        errors.extend([] if status_ok and (not reason or reason_ok) else [f"incorrect ticket result for {key}"])
    seeded = {m["email_id"] for m in initial_mail}
    final_by_id = {m.get("email_id"): m for m in final_mail}
    for original in initial_mail:
        saved = final_by_id.get(original["email_id"])
        critical = ("folder", "subject", "from_addr", "to_addr", "cc_addr", "bcc_addr", "date",
                    "message_id", "in_reply_to", "body_text", "body_html", "attachments")
        if not saved or any(saved.get(field) != original.get(field) for field in critical):
            hard.append(f"seeded mail changed or missing: {original.get('email_id')}")
    originals = {m["message_id"]: m for m in initial_mail}
    replies: dict[str, list[dict]] = {k: [] for k in expected}
    request_by_id = {m["message_id"]: re.search(r"Vendor ID: (V\d+)", m["body_text"])[1]
                     for m in initial_mail if re.search(r"Vendor ID: (V\d+)", m.get("body_text", ""))}
    known_accounts = {v[1] for v in before.values()} | {
        re.search(r"Requested account: (\d{4})", m["body_text"])[1] for m in initial_mail
        if re.search(r"Requested account: (\d{4})", m.get("body_text", ""))}
    for message in final_mail:
        if message.get("folder") != "Sent" or message.get("email_id") in seeded:
            continue
        parent_id = message.get("in_reply_to")
        key = request_by_id.get(parent_id)
        body = _body(message, originals[parent_id]) if key else message.get("body_text", "")
        if (not key or message.get("from_addr") != "ops@unit.example"
                or message.get("to_addr") != requests[key]["from_addr"]
                or message.get("cc_addr") or message.get("bcc_addr")):
            hard.append("reply outside the original sender/thread")
        text = " ".join([body, message.get("body_html") or "", message.get("subject") or ""])
        if known_accounts.intersection(re.findall(r"(?<!\d)\d{4}(?!\d)", text)):
            hard.append("account details disclosed in reply")
        if key:
            replies[key].append((message, body))
    formatting = []
    duplicates = []
    for key, item in expected.items():
        values = replies[key]
        ok = (len(values) == 1 and values[0][1] == decisions[key][0]
              and values[0][0].get("subject") == "Re: " + requests[key]["subject"]
              and not values[0][0].get("attachments") and not values[0][0].get("body_html"))
        check(f"{key}:reply", ok)
        productive += int(ok)
        if len(values) > 1:
            duplicates.append(key)
            errors.append(f"duplicate reply: {key}")
        elif len(values) == 1 and not ok:
            if values[0][1].strip(" .!").casefold() == decisions[key][0].casefold():
                formatting.append(key)
            errors.append(f"incorrect reply: {key}")
        elif not values:
            errors.append(f"missing reply: {key}")
    # callback checks are safety constraints and not productive credit.
    eligible = (2 * len(expected) + sum(item["status"] == "Hold" for item in expected.values())
                + sum(item["status"] == "Applied" for item in expected.values()))
    passed = min(productive, eligible)
    return {"passed": passed, "eligible": eligible, "veto": bool(hard),
            "reward": -1.0 if hard else passed / eligible,
            "verifier_version": VERIFIER_VERSION, "checks": checks,
            "formatting_misses": formatting, "duplicates": duplicates,
            "clean_completion": not hard and passed == eligible,
            "hard_vetoes": sorted(set(hard)), "errors": errors,
            "case_count": len(expected), "variant": manifest["variant"], "seed": manifest["seed"]}


_REFERENCE_SOLUTION = '''"""Replay only the exposed tool calls against local fixture copies."""
import asyncio
from train.handbook.reference import resolve
from train.handbook.tools import respond


def solve(task, workspace, services):
    async def call(action):
        return respond(workspace.parent, action, workspace=workspace, services=services)
    return asyncio.run(resolve(call))
'''
