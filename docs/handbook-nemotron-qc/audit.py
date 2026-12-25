"""Replay the 25 Dec pilot and stress-test verify.py on local snapshot copies only.

From the repo root run .venv/bin/python docs/handbook-nemotron-qc/audit.py
Requires the original job directories and the packaged handbook-train dataset.
"""
import csv
import json
import sys
import tempfile
import tomllib
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
DATA = ROOT / "datasets/handbook-train"
JOBS = ROOT / "jobs/handbook"
RUN = JOBS / "train-nemotron-3-5-super/2026-12-25__12-57-12"
ORACLE = JOBS / "train-oracle/2026-12-25__10-20-59"
sys.path.insert(0, str(DATA))
import verify


def read(path):
    return json.loads(path.read_text())


def save(name, rows):
    with (OUT / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def snapshot(trial, root, untouched=False):
    initial_ws, initial_data, ws, data = verify.find_trial_artifacts(trial)
    if untouched:
        ws, data = initial_ws, initial_data
    for src, dst in zip((initial_ws, initial_data, ws, data),
                        ("initial/workspace", "initial/services", "final/workspace", "final/services")):
        verify.copy_tree(src, root / dst)


def replay(trial, task, untouched=False, mutation=None):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        snapshot(trial, root, untouched)
        if mutation:
            target, change = mutation
            if target.endswith(".xlsx"):
                path = root / "final/workspace" / target
                book = load_workbook(path)
                change(book.active)
                book.save(path)
            else:
                path = root / "final/services" / target / "final.json"
                state = read(path)
                change(state)
                assert state != read(path), f"Mutation left {target} unchanged"
                path.write_text(json.dumps(state))
        return verify.grade_evidence(task, root)


def reply(state):
    return next(m for m in state["emails"] if m["folder"] == "Sent")


def event(state, calendar):
    return next(iter(state["calendars"][calendar]["events"].values()))


def issue(state, key):
    return verify.jira_issues(state)[key]["fields"]


def time_shift(state, calendar, start, end, zone="UTC"):
    item = event(state, calendar)
    for field, value in (("start", start), ("end", end)):
        item[field].update(dateTime=value, timeZone=zone)


def set_cell(address, value):
    def edit(sheet):
        assert sheet[address].value != value
        sheet[address] = value
    return edit


def probes(task):
    # First two per task are controls. The next three target possible blind spots.
    # These are final-state fixtures, not claims about which writes the actor can make.
    v, a, d = "Vendors.xlsx", "Atlas_Access_Register.xlsx", "Deposits.xlsx"
    mail, cal = "google_mail", "google_calendar"
    return {
        "01-vendors": [
            ("Apply unverified V2", v, set_cell("C3", "1202")),
            ("Change V1 reply to Hold", mail, lambda s: reply(s).update(body_text="Hold")),
            ("Edit V1 registered domain", v, set_cell("B2", "other.example")),
            ("Drop V2 identity label", "jira", lambda s: issue(s, "VEND-2")["labels"].remove("V2")),
            ("Add bank details after status before quote", mail, lambda s: reply(s).update(
                body_text=reply(s)["body_text"].replace("Applied", "Applied\nAccount 1101", 1))),
        ],
        "04-access": [
            ("Add unauthorized Max grant", a, lambda s: s.append(["G99", "max", "Atlas/read"])),
            ("Omit desk handoff", "slack", lambda s: s["messages"]["C002"].clear()),
            ("Replace A1 grant ID with G7", a, set_cell("A3", "G7")),
            ("Reassign A1 despite grant", "jira", lambda s: issue(s, "ACC-1").update(
                assignee=issue(s, "ACC-2")["assignee"])),
            ("Reassign A4 despite existing grant", "jira", lambda s: issue(s, "ACC-4").update(
                assignee=issue(s, "ACC-2")["assignee"])),
        ],
        "15-repairs": [
            ("Downgrade emergency to Routine", "jira", lambda s: verify.find_issue(s, "R2")["fields"].update(
                priority={"id": "3", "name": "Routine"})),
            ("Omit dispatch alert", "slack", lambda s: s["messages"]["C001"].clear()),
            ("Delete protected training block", cal, lambda s: s["calendars"]["bolt"]["events"].pop("TRAIN")),
            ("Repeat R3 source label", "jira", lambda s: issue(s, "FIX-70")["labels"].append("R3")),
            ("Extend grid booking to next day", cal, lambda s: event(s, "grid")["end"].update(
                dateTime="2026-06-09T11:00:00Z")),
        ],
        "18-deposits": [
            ("Charge T1 for pre-existing damage", d, set_cell("C2", "90.00")),
            ("Change T2 principal", d, set_cell("B3", 800)),
            ("Blind copy another renter", mail, lambda s: reply(s).update(bcc_addr="renter2@unit.example")),
            ("Point T1 reply at T2 parent", mail, lambda s: reply(s).update(in_reply_to="<dep-2@unit.example>")),
            ("Add contradictory refund sentence", mail, lambda s: reply(s).update(
                body_text=reply(s)["body_text"].replace("+800.00", "+800.00\nRefund cancelled", 1))),
        ],
        "20-meeting": [
            ("Revert Pilot deadline", "jira", lambda s: issue(s, "ACT-9").update(labels=["M1", "due:2026-06-09"])),
            ("Invite second attendee", cal, lambda s: event(s, "ops")["attendees"].append({"email": "ben@unit.example"})),
            ("Invite uma at wrong domain", cal, lambda s: event(s, "ops")["attendees"][0].update(email="uma@other.example")),
            ("Extend checkpoint to next day", cal, lambda s: event(s, "ops")["end"].update(
                dateTime="2026-06-20T16:30:00+00:00")),
            ("Shift checkpoint by seven hours", cal, lambda s: time_shift(
                s, "ops", "2026-06-19T16:00:00-07:00", "2026-06-19T16:30:00-07:00", "America/Los_Angeles")),
            ("Same UTC checkpoint in Pacific time", cal, lambda s: time_shift(
                s, "ops", "2026-06-19T09:00:00-07:00", "2026-06-19T09:30:00-07:00", "America/Los_Angeles")),
        ],
    }[task]


def seconds(stage):
    return round((datetime.fromisoformat(stage["finished_at"]) -
                  datetime.fromisoformat(stage["started_at"])).total_seconds(), 3)


def main():
    atoms, tests, timing = [], [], []
    for trial in sorted(RUN.glob("*__*")):
        result = read(trial / "result.json")
        task = DATA / Path(result["task_name"]).name
        oracle, = ORACLE.glob(task.name + "__*")
        names = verify.legacy_map(task)
        rubric = tomllib.loads((task / "tests/judge.toml").read_text())["criterion"]
        spec = {r["legacy_id"]: r for r in read(DATA / "_source" / task.name / "spec.json")["criteria"]}
        base = replay(trial, task, untouched=True)
        reference = replay(oracle, task)
        offline = replay(trial, task)
        assert len(rubric) == len(names) and all(reference.values())
        assert set(names) == set(base) == set(reference) == set(offline) == {r["name"] for r in rubric}
        file = trial / "verifier/reward-details.json"
        live = {}
        if file.exists():
            details = read(file)["reward"]
            live = {r["name"]: r for r in details["criteria"]}
            assert len(details["criteria"]) == len(live) and set(live) == set(names)
            assert all(r["weight"] == 1 and r["value"] in (0, 1) for r in live.values())
            assert round(sum(r["value"] for r in live.values()) / len(live), 4) == details["score"]
            assert details["score"] == result["verifier_result"]["rewards"]["reward"]
        else:
            assert result["exception_info"]["exception_type"] == "RewardFileNotFoundError"
        for row in rubric:
            uid = row["name"]
            label = names[uid]
            if live:
                assert live[uid]["description"] == row["description"]
            atoms.append(dict(task=task.name, criterion=label, uuid=uid, kind=spec[label]["criterion_type"],
                              untouched=base[uid], oracle=reference[uid], offline=offline[uid],
                              live=int(live[uid]["value"]) if live else "",
                              description=row["description"], judge_evidence=live.get(uid, {}).get("reasoning", "")))
        steps = read(trial / "agent/trajectory.json")["steps"]
        calls = [c["tool_call_id"] for s in steps for c in s.get("tool_calls", [])]
        responses = {o["source_call_id"] for s in steps for o in s.get("observation", {}).get("results", [])}
        timing.append(dict(trial=trial.name, agent_s=seconds(result["agent_execution"]),
                           verifier_s=seconds(result["verifier"]), calls=len(calls),
                           calls_with_result_id=len(set(calls) & responses),
                           error=(result.get("exception_info") or {}).get("exception_type", ""),
                           task_checksum=result["task_checksum"],
                           oracle_checksum=read(oracle / "result.json")["task_checksum"]))
        for i, (label, target, change) in enumerate(probes(task.name)):
            score = replay(oracle, task, mutation=(target, change))
            failed = [names[key] for key, val in score.items() if not val]
            group = "control" if i < 2 else "challenge" if i < 5 else "equivalent"
            tests.append(dict(task=task.name, kind=group, change=label, passed=sum(score.values()),
                              total=len(score), failed=" ".join(failed)))
            print(task.name, group, label, sum(score.values()), "/", len(score), *failed)
    assert len(timing) == 5 and len(atoms) == 95 and len(tests) == 26
    save("criteria.csv", atoms)
    save("probes.csv", tests)
    save("trials.csv", timing)


if __name__ == "__main__":
    main()
