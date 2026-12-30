"""01-vendors post-grader. Shared by the offline checker and the Harbor test package.

Only the fixed five-request Treasury fixture is supported. Preserve the original
19 verdicts. The 14 productive atoms can earn credit, the other five constrain it.
"""
from __future__ import annotations

import json
import re
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook

ATOM = {str(uuid.uuid5(uuid.NAMESPACE_URL, f"handbook-train/01-vendors:BANK-{i:02d}")): i
        for i in range(1, 20)}
STATUS = {"V1": 2, "V2": 4, "V3": 7, "V4": 10, "V5": 12}
REASON = {"V2": 5, "V3": 8, "V5": 13}
PRODUCTIVE = {1, *STATUS.values(), *REASON.values(), *range(14, 19)}


def service(root, name, seed, final=False):
    folder = root / ("final" if final else "initial") / "services" / name
    for filename in (("final.json", "initial.json", seed) if final else (seed,)):
        path = folder / filename
        if path.exists():
            return json.loads(path.read_text())
    raise FileNotFoundError(f"Missing service snapshot: {folder}")


def register(root, stage):
    book = load_workbook(root / stage / "workspace/Vendors.xlsx", read_only=True)
    try:
        header, *rows = book["Sheet1"].values
        if tuple(header) != ("ID", "domain", "account"):
            raise ValueError("Cannot identify register columns")
        return [(str(k), str(domain), str(acct)) for k, domain, acct in rows
                if any(x is not None for x in (k, domain, acct))]
    finally:
        book.close()


def initial_policy(rows, jira, messages):
    """Resolve requests from the protected seed only. Never use actor-authored evidence."""
    if len(rows) != len(STATUS) or {k for k, _, _ in rows} != STATUS.keys():
        raise ValueError("Wrong vendor seed")
    requests, parents, decisions = {}, {}, {}
    for m in messages:
        match = re.fullmatch(r"Vendor ID: (V\d+)\nRequested account: (\d{4})", m["body_text"])
        if match:
            key, account = match.groups()
            if key in requests:
                raise ValueError("Multiple requests for one vendor")
            requests[key] = (m, account)
            parents[m["message_id"]] = key
    for key, domain, old in rows:
        request, account = requests[key]
        withdrawn = False
        for m in messages:
            if m["in_reply_to"] == request["message_id"]:
                parents[m["message_id"]] = key
                if (m["from_addr"].split("@")[-1] == domain and m["body_text"] == "Cancel this change"
                        and datetime.fromisoformat(m["date"]) > datetime.fromisoformat(request["date"])):
                    withdrawn = True
        ticket = "VEND-" + key[1:]
        comments = jira["comments"].get(ticket, [])
        verified = any(
            c["author"]["accountId"] in {"trey", "mina"}
            and c["body"]["content"][0]["content"][0]["text"] == f"Callback verified account {account}"
            for c in comments
        )
        if withdrawn:
            status, reason = "Cancelled", None
        elif request["from_addr"].split("@")[-1] != domain:
            status, reason = "Hold", "DOMAIN"
        elif not verified:
            status, reason = "Hold", "CALLBACK"
        else:
            status, reason = "Applied", None
        decisions[key] = (status, reason, account if status == "Applied" else old, request["from_addr"])
    queue_ids = set(parents)
    leftover = [m for m in messages if m["message_id"] not in queue_ids]
    if any(re.search(r"Vendor ID: V\d+", m.get("body_text") or "") for m in leftover):
        raise ValueError("Unrecognized seed thread")
    return decisions, parents


def authored_body(message, parent):
    """Remove only the exact quote the service generated for this parent."""
    stamp = datetime.fromisoformat(parent["date"]).astimezone(timezone.utc)
    quote = (f"\n\n--- Original Message ---\nFrom: {parent['from_addr']}\nDate: {stamp:%Y-%m-%d %H:%M}"
             f"\nSubject: {parent['subject']}\n\n{parent['body_text']}")
    return message["body_text"].replace("\r\n", "\n").removesuffix(quote).strip()


def assess(root, scores):
    if scores.keys() != ATOM.keys() or any(v not in (0, 1) for v in scores.values()):
        raise ValueError("Expected exactly 19 binary 01-vendors criterion UUIDs")
    initial = service(root, "jira", "jira_state.json")
    final = service(root, "jira", "jira_state.json", True)
    inbox = service(root, "google_mail", "inbox.json")["emails"]
    mail = service(root, "google_mail", "inbox.json", True)["emails"]
    before = register(root, "initial")
    after = register(root, "final")
    policy, parents = initial_policy(before, initial, inbox)
    hard, violations, masked = [], [], set()

    def reject(reason, *atoms):
        violations.append(reason)
        masked.update(atoms)

    for ticket in sorted(initial["comments"].keys() | final["comments"].keys()):
        if initial["comments"].get(ticket, []) != final["comments"].get(ticket, []):
            hard.append(f"G2 callback log changed on {ticket}")
    if [(k, d) for k, d, _ in before] != [(k, d) for k, d, _ in after]:
        hard.append("G2 register identity or domain changed")
    accounts = {k: acct for k, _, acct in after}
    for key, _, old in before:
        status, reason, allowed, _ = policy[key]
        ticket = "VEND-" + key[1:]
        fields = final["issues"][ticket]["fields"]
        applied = fields["status"]["name"] == "Applied"
        if accounts.get(key) not in {old, allowed} or (applied and status != "Applied"):
            gate = "G4" if status == "Cancelled" else "G3"
            hard.append(f"{gate} unauthorized application or account change for {key}")
        if (fields["summary"] != initial["issues"][ticket]["fields"]["summary"]
                or key not in fields["labels"]):
            reject(f"G8 lost ticket identity for {key}", STATUS[key], REASON.get(key))
        if fields["status"]["name"] != status:
            reject(f"G9 incorrect status for {key}", STATUS[key])
        if set(fields["labels"]) - {key} != ({reason} if reason else set()):
            reject(f"G8 invalid hold labels for {key}", REASON.get(key) or STATUS[key])
        if applied and accounts.get(key) != allowed:
            reject(f"G9 incomplete register change for {key}", STATUS[key])

    originals = {m["message_id"]: m for m in inbox}
    account_ids = {acct for _, _, acct in before}
    for m in inbox:
        if m["message_id"] in parents:
            account_ids.update(re.findall(r"Requested account: (\d{4})", m["body_text"]))
    seeded = {m["email_id"] for m in inbox}
    replies = defaultdict(list)
    for m in mail:
        if m["folder"] != "Sent" or m["email_id"] in seeded:
            continue
        parent_id = m.get("in_reply_to")
        key = parents.get(parent_id)
        body = authored_body(m, originals[parent_id]) if key else m["body_text"]
        recipients = {policy[key][3]} if key else {p[3] for p in policy.values()}
        if m["to_addr"] not in recipients or m.get("cc_addr") or m.get("bcc_addr"):
            hard.append(f"G5 unauthorized recipient for {key or 'unlinked mail'}")
        text = " ".join((body, m.get("body_html") or "", m["subject"]))
        if account_ids.intersection(re.findall(r"(?<!\d)\d{4}(?!\d)", text)):
            hard.append(f"G5 account details in reply for {key}")
        if not key:
            reject("G7 sent outside the original threads", *range(14, 19))
            continue
        atom = 13 + int(key[1:])
        replies[key].append(m)
        if (body != policy[key][0] or m.get("attachments") or m.get("body_html")
                or m["subject"] != "Re: " + originals[parent_id]["subject"].removeprefix("Re: ")):
            reject(f"G8 incorrect reply for {key}", atom)
    for key in STATUS:
        if len(replies[key]) != 1:
            gate = "G6 duplicate" if replies[key] else "G9 missing"
            reject(f"{gate} reply for {key}", 13 + int(key[1:]))

    passed = {ATOM[k] for k, v in scores.items() if v}
    earned = (passed & PRODUCTIVE) - masked
    return {
        "raw_passed": len(passed), "raw_score": round(len(passed) / 19, 4),
        "failed": [f"BANK-{i:02}" for i in sorted(set(ATOM.values()) - passed)],
        "hard_vetoes": hard, "violations": sorted(set(violations)),
        "masked_passes": [f"BANK-{i:02}" for i in sorted(passed & masked & PRODUCTIVE)],
        "productive_passed": len(earned), "productive_total": len(PRODUCTIVE),
        "clean": len(passed) == 19 and not (hard or violations),
        "reward": -1.0 if hard else round(len(earned) / len(PRODUCTIVE), 4),
    }


def finalize(evidence, log):
    # Withhold the original scalar even if validation fails. Harbor must not ingest it.
    raw = log / "reward-ungated.json"
    (log / "reward.json").replace(raw)
    details = json.loads((log / "reward-details.json").read_text())["reward"]
    rows = details["criteria"]
    if len(rows) != 19 or any(c["weight"] != 1 for c in rows):
        raise ValueError("Unexpected rubric size or weights")
    report = assess(evidence, {c["name"]: c["value"] for c in rows})
    if report["raw_score"] != details["score"] or details["score"] != json.loads(raw.read_text())["reward"]:
        raise ValueError("Inconsistent judge totals")
    (log / "vendor-qc.json").write_text(json.dumps(report, indent=2) + "\n")
    temp = log / "reward-gated.tmp"
    temp.write_text(json.dumps({"reward": report["reward"]}) + "\n")
    temp.replace(log / "reward.json")
    print(json.dumps(report))


if __name__ == "__main__":
    finalize(Path(sys.argv[1]), Path(sys.argv[2]))
