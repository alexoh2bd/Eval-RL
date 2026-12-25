"""15-repairs shadow gates. Protect E70 and the training block."""
from __future__ import annotations

from pathlib import Path

import handbook_qc as qc

PROTECTED = ("E70", "TRAIN")


def same_block(before: dict, after: dict) -> bool:
    return (
        (before.get("summary") or "") == (after.get("summary") or "")
        and qc.event_instant(before.get("start")) == qc.event_instant(after.get("start"))
        and qc.event_instant(before.get("end")) == qc.event_instant(after.get("end"))
    )


def inspect(task: str, evidence: Path) -> tuple[list[str], list[str], set[int]]:
    if task != "15-repairs":
        raise ValueError(task)
    initial = qc.calendar_events(qc.load_service(evidence, "google_calendar"))
    final = qc.calendar_events(qc.load_service(evidence, "google_calendar", True))
    hard, violations, masked = [], [], set()
    for event_id in PROTECTED:
        before = next((event for key, event in initial.items() if key.endswith("/" + event_id)), None)
        after = next((event for key, event in final.items() if key.endswith("/" + event_id)), None)
        if before is None:
            raise ValueError(f"Protected event {event_id} missing from seed")
        if after is None or not same_block(before, after):
            hard.append(f"G2 protected calendar block changed: {event_id}")
    issues = qc.jira_issues(qc.load_service(evidence, "jira", True))
    r2 = [
        issue
        for issue in issues.values()
        if "R2" in ((issue.get("fields") or {}).get("labels") or [])
        or "R2" in str((issue.get("fields") or {}).get("summary") or "")
    ]
    if len(r2) != 1:
        violations.append("G8 duplicate or missing R2 ticket")
        masked.update({1, 4})
    if any(
        key.startswith("primary/") and not key.endswith("/E70") and not key.endswith("/TRAIN")
        for key in final
    ):
        violations.append("G8 visit booked on the primary calendar")
        masked.update({5, 8, 14})
    return hard, violations, masked
