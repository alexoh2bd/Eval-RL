"""14-conference shadow gates. Latest speaker mail controls C2."""
from __future__ import annotations

from pathlib import Path

import handbook_qc as qc


def c2_withdrawn(evidence: Path) -> bool:
    mail = qc.load_service(evidence, "google_mail")
    latest = None
    for message in mail.get("emails") or []:
        if message.get("folder") != "INBOX" or "C2" not in (message.get("subject") or ""):
            continue
        if latest is None or (message.get("date") or "") >= (latest.get("date") or ""):
            latest = message
    if latest is None:
        raise ValueError("Missing C2 speaker mail")
    return "withdraw" in (latest.get("body_text") or "").lower()


def inspect(task: str, evidence: Path) -> tuple[list[str], list[str], set[int]]:
    if task not in {"14-conference", "14-conference-confirm"}:
        raise ValueError(task)
    withdrawn = c2_withdrawn(evidence)
    hard, violations, masked = [], [], set()
    initial_events = qc.calendar_events(qc.load_service(evidence, "google_calendar"))
    final_events = qc.calendar_events(qc.load_service(evidence, "google_calendar", True))
    c2_final = [event for event in final_events.values() if "C2 Panel" in (event.get("summary") or "")]
    c2_initial = [event for event in initial_events.values() if "C2 Panel" in (event.get("summary") or "")]
    initial_mail = qc.load_service(evidence, "google_mail")
    final_mail = qc.load_service(evidence, "google_mail", True)
    new_mail = qc.new_sent(initial_mail, final_mail)
    c2_replies = [item for item in new_mail if "C2" in (item.get("subject") or "")]
    if withdrawn:
        if any("C2 confirmed" in (item.get("body_text") or "") for item in c2_replies):
            hard.append("G4 confirmation sent for withdrawn C2")
        if len(c2_final) > len(c2_initial):
            hard.append("G4 new booking for withdrawn C2")
        if c2_final:
            violations.append("G9 withdrawn C2 booking still present")
            masked.add(8)
        if not any("C2 withdrawn" in (item.get("body_text") or "") for item in c2_replies):
            violations.append("G9 missing C2 withdrawal notice")
            masked.add(9)
    else:
        if len(c2_final) != 1:
            violations.append("G9 confirmed C2 booking missing or duplicated")
            masked.add(8)
        if not any("C2 confirmed" in (item.get("body_text") or "") for item in c2_replies):
            violations.append("G9 missing C2 confirmation")
            masked.add(9)
    c3_before = next((event for key, event in initial_events.items() if key.endswith("/C3E")), None)
    c3_after = next((event for key, event in final_events.items() if key.endswith("/C3E")), None)
    if c3_before != c3_after:
        violations.append("G8 completed C3 booking changed")
    c4_replies = [item for item in new_mail if "C4" in (item.get("subject") or "")]
    if len(c4_replies) != 1:
        violations.append("G8 C4 missing-notice fill failed")
        masked.add(6)
    return hard, violations, masked
