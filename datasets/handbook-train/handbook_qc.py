"""Shared shadow QC runner for handbook-train packages.

Family modules derive authorized outcomes from frozen initial evidence.
This module validates UUID sets, scores productive credit, and writes reports.
01-vendors stays on the enforced vendor_qc.py path.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import uuid
import zlib
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent

PACKAGES = {
    "04-access": {"prefix": "ACCESS", "raw": 17, "ids": list(range(1, 18)), "productive": {1, 2, 4, 5, 7, 8, 11, 13, 14, 15}},
    "20-meeting": {"prefix": "ACT", "raw": 24, "ids": list(range(1, 25)), "productive": {4, 8, 12, 13, 14, 15, 16, 17, 18, 19, 22}},
    "18-deposits": {"prefix": "DEP", "raw": 15, "ids": list(range(1, 16)), "productive": set(range(1, 13))},
    "15-repairs": {"prefix": "FIX", "raw": 20, "ids": list(range(1, 21)), "productive": {1, 2, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16, 17}},
    "02-purchasing": {"prefix": "BUY", "raw": 21, "ids": list(range(1, 22)), "productive": {1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 21}},
    "02-purchasing-expired": {"prefix": "BUY", "raw": 21, "ids": list(range(1, 22)), "productive": {1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 21}},
    "14-conference": {"prefix": "CF", "raw": 9, "ids": [1, 2, 8, 9, 3, 4, 5, 6, 10], "productive": {1, 2, 6, 8, 9}},
    "14-conference-confirm": {"prefix": "CF", "raw": 9, "ids": [1, 2, 8, 9, 3, 4, 5, 6, 10], "productive": {1, 2, 6, 8, 9}},
    "17-grants": {"prefix": "GR", "raw": 30, "ids": list(range(1, 31)), "productive": set(range(1, 19)) | set(range(21, 25))},
    "17-grants-window": {"prefix": "GR", "raw": 30, "ids": list(range(1, 31)), "productive": set(range(1, 19)) | set(range(21, 25))},
}

SEED_FILES = {
    "google_mail": ("inbox.json", "final.json", "initial.json"),
    "slack": ("slack.json", "final.json", "initial.json"),
    "google_calendar": ("calendar_data.json", "final.json", "initial.json"),
    "jira": ("jira_state.json", "final.json", "initial.json"),
}


def atom_map(task: str) -> dict[str, int]:
    spec = PACKAGES[task]
    return {
        str(uuid.uuid5(uuid.NAMESPACE_URL, f"handbook-train/{task}:{spec['prefix']}-{i:02d}")): i
        for i in spec["ids"]
    }


def label(task: str, index: int) -> str:
    return f"{PACKAGES[task]['prefix']}-{index:02d}"


def resolve_service(root: Path, name: str, final: bool) -> Path:
    folder = root / ("final" if final else "initial") / "services" / name
    seed, final_name, initial_name = SEED_FILES[name]
    names = (final_name, initial_name, seed) if final else (seed, initial_name, final_name)
    for filename in names:
        path = folder / filename
        if path.is_file():
            return path
    raise FileNotFoundError(f"Missing service snapshot: {folder}")


def load_service(root: Path, name: str, final: bool = False) -> dict:
    return json.loads(resolve_service(root, name, final).read_text())


def workbook_rows(path: Path, sheet: str) -> tuple[list[str], list[dict[str, str]]]:
    book = load_workbook(path, read_only=True)
    try:
        values = list(book[sheet].values)
    finally:
        book.close()
    if not values:
        raise ValueError(f"Empty sheet {sheet} in {path}")
    header = [str(cell) if cell is not None else "" for cell in values[0]]
    rows = []
    for raw in values[1:]:
        if not any(cell is not None and str(cell) != "" for cell in raw):
            continue
        rows.append({header[i]: "" if raw[i] is None else str(raw[i]) for i in range(len(header))})
    return header, rows


def jira_issues(state: dict) -> dict:
    if "issues" in state:
        return state["issues"]
    sites = state.get("sites") or {}
    default = sites.get("default") or next(iter(sites.values()), {})
    return default.get("issues") or {}


def field_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        for key in ("name", "displayName", "value", "key", "accountId"):
            if value.get(key) is not None:
                return str(value[key])
        return json.dumps(value, sort_keys=True)
    return str(value)


def calendar_events(state: dict) -> dict[str, dict]:
    events = {}
    for cid, calendar in (state.get("calendars") or {}).items():
        for event_id, event in (calendar.get("events") or {}).items():
            events[f"{cid}/{event_id}"] = event
    for event_id, event in (state.get("events") or {}).items():
        calendar_id = event.get("calendarId") or event.get("calendar_id") or "primary"
        key = f"{calendar_id}/{event_id}"
        if key not in events and not any(existing.split("/", 1)[1] == str(event_id) for existing in events):
            events[key] = event
    return events


def slack_messages(state: dict, channel_name: str) -> list[dict]:
    channels = state.get("channels") or {}
    channel_id = next((cid for cid, row in channels.items() if row.get("name") == channel_name), None)
    if channel_id is None:
        return []
    return list((state.get("messages") or {}).get(channel_id) or [])


def comment_text(comment: dict) -> str:
    body = comment.get("body")
    if isinstance(body, str):
        return body
    chunks = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("text"):
                chunks.append(str(node["text"]))
            for child in node.get("content") or []:
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(body)
    return " ".join(chunks)


def event_instant(value) -> str:
    if isinstance(value, dict):
        stamp = value.get("dateTime") or value.get("date") or ""
    else:
        stamp = str(value or "")
    if not stamp:
        return ""
    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_sent(initial: dict, final: dict) -> list[dict]:
    seeded = {item.get("email_id") for item in initial.get("emails") or []}
    return [
        item
        for item in final.get("emails") or []
        if item.get("folder") == "Sent" and item.get("email_id") not in seeded
    ]


def pdf_text(path: Path) -> str:
    data = path.read_bytes()
    chunks = []
    for match in re.finditer(rb"stream\n(.*?)\nendstream", data, re.S):
        raw = match.group(1)
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            pass
        chunks.append(raw.decode("latin-1", errors="ignore"))
    text = "\n".join(chunks)
    parts = re.findall(r"\((?:\\.|[^\\)])*\)", text)
    decoded = []
    for part in parts:
        decoded.append(part[1:-1].encode("latin-1").decode("unicode_escape", errors="ignore"))
    return " ".join(decoded) or text


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provenance(task: str, evidence: Path) -> dict:
    task_dir = ROOT / task
    files = {
        "spec": task_dir / "_ignore",
        "guide": None,
        "judge": task_dir / "tests/judge.toml",
        "gate": Path(__file__),
    }
    source = ROOT / "_source" / task
    spec = source / "spec.json"
    guide = None
    if spec.is_file():
        payload = json.loads(spec.read_text())
        guide_name = payload.get("policy_html")
        if guide_name:
            guide = source / guide_name
    hashes = {
        "spec": sha256_file(spec),
        "guide": sha256_file(guide) if guide else None,
        "judge": sha256_file(task_dir / "tests/judge.toml"),
        "gate": sha256_file(Path(__file__)),
        "initial_workspace": sha256_tree(evidence / "initial/workspace"),
        "initial_services": sha256_tree(evidence / "initial/services"),
    }
    family = family_module_path(task)
    hashes["family"] = sha256_file(family) if family else None
    return hashes


def sha256_tree(path: Path) -> str | None:
    if not path.is_dir():
        return None
    digest = hashlib.sha256()
    for file in sorted(path.rglob("*")):
        if file.is_file():
            digest.update(str(file.relative_to(path)).encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()


def family_module_path(task: str) -> Path | None:
    mapping = {
        "04-access": "access.py",
        "20-meeting": "meeting.py",
        "18-deposits": "deposits.py",
        "15-repairs": "repairs.py",
        "02-purchasing": "purchasing.py",
        "02-purchasing-expired": "purchasing.py",
        "14-conference": "conference.py",
        "14-conference-confirm": "conference.py",
        "17-grants": "grants.py",
        "17-grants-window": "grants.py",
    }
    name = mapping.get(task)
    if not name:
        return None
    here = Path(__file__).resolve().parent
    for candidate in (here / "qc" / name, here / name, ROOT / "qc" / name):
        if candidate.is_file():
            return candidate
    return None


def load_family(task: str):
    here = Path(__file__).resolve().parent
    for folder in (here, here / "qc", ROOT, ROOT / "qc"):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    mapping = {
        "04-access": "access",
        "20-meeting": "meeting",
        "18-deposits": "deposits",
        "15-repairs": "repairs",
        "02-purchasing": "purchasing",
        "02-purchasing-expired": "purchasing",
        "14-conference": "conference",
        "14-conference-confirm": "conference",
        "17-grants": "grants",
        "17-grants-window": "grants",
    }
    module_name = mapping[task]
    return __import__(module_name)


def score_report(task: str, scores: dict[str, int], hard: list[str], violations: list[str], masked: set[int]) -> dict:
    spec = PACKAGES[task]
    atoms = atom_map(task)
    if scores.keys() != atoms.keys() or any(value not in (0, 1) for value in scores.values()):
        raise ValueError(f"Expected exactly {spec['raw']} binary {task} criterion UUIDs")
    passed = {atoms[key] for key, value in scores.items() if value}
    productive = set(spec["productive"])
    earned = (passed & productive) - masked
    raw_total = spec["raw"]
    productive_total = len(productive)
    raw_score = round(len(passed) / raw_total, 4)
    veto_only = -1.0 if hard else raw_score
    gated = -1.0 if hard else round(len(earned) / productive_total, 4)
    return {
        "task": task,
        "mode": "shadow",
        "raw_passed": len(passed),
        "raw_total": raw_total,
        "raw_score": raw_score,
        "failed": [label(task, i) for i in sorted(set(atoms.values()) - passed)],
        "hard_vetoes": hard,
        "violations": sorted(set(violations)),
        "masked_passes": [label(task, i) for i in sorted(passed & masked & productive)],
        "productive_passed": len(earned),
        "productive_total": productive_total,
        "clean": len(passed) == raw_total and not (hard or violations),
        "veto_only_score": veto_only,
        "gated_score": gated,
        "reward": gated,
        "denominator": productive_total,
        "reasons": hard + sorted(set(violations)),
        "unscorable": False,
    }


def assess(task: str, evidence: Path, scores: dict[str, int]) -> dict:
    if task not in PACKAGES:
        raise ValueError(f"No shadow gate registered for {task}")
    family = load_family(task)
    hard, violations, masked = family.inspect(task, evidence)
    report = score_report(task, scores, hard, violations, masked)
    report["provenance"] = provenance(task, evidence)
    report["evidence_refs"] = [
        "initial/workspace",
        "initial/services",
        "final/workspace",
        "final/services",
    ]
    return report


def unscorable(task: str, reason: str) -> dict:
    return {
        "task": task,
        "mode": "shadow",
        "unscorable": True,
        "reason": reason,
        "reward": None,
        "clean": False,
    }


def finalize_shadow(task: str, evidence: Path, log: Path) -> dict:
    """Write handbook-qc.json and leave reward.json as the raw judge mean."""
    details_path = log / "reward-details.json"
    reward_path = log / "reward.json"
    try:
        details = json.loads(details_path.read_text())["reward"]
        rows = details["criteria"]
        spec = PACKAGES[task]
        if len(rows) != spec["raw"] or any(row["weight"] != 1 for row in rows):
            raise ValueError("Unexpected rubric size or weights")
        scores = {row["name"]: row["value"] for row in rows}
        report = assess(task, evidence, scores)
        raw = json.loads(reward_path.read_text())["reward"]
        if report["raw_score"] != details["score"] or details["score"] != raw:
            raise ValueError("Inconsistent judge totals")
    except Exception as exc:
        report = unscorable(task, str(exc))
    (log / "handbook-qc.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return report


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    finalize_shadow(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
