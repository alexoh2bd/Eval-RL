"""Run the vendor gate acceptance suite on copies of the December trials.

Use --mcp with the Jira mock dependencies installed to also exercise the
in-process MCP server. No model calls, network requests or live service writes.
"""
import argparse
import asyncio
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from openpyxl import load_workbook

from audit import DATA, JOBS, ORACLE, OUT, RUN, read, snapshot, verify
import vendor_qc

TASK = DATA / "01-vendors"
QWEN = JOBS / "train-qwen3-5-9b/2026-12-25__13-54-42"
PACKAGED = TASK / "tests/vendor_qc.py"
REFERENCE, = ORACLE.glob("01-vendors__*")


async def check_mcp():
    """Read every callback log via the exact get_issue fields in the guide."""
    sys.path.insert(0, str(TASK / "environment/base/packages/jira/src"))
    from fastmcp import Client
    from jira_mock.server import mcp
    from jira_mock.state import state_from_json

    seed = read(TASK / "environment/initial_external_services/jira/jira_state.json")
    state_from_json(seed)
    async with Client(mcp) as client:
        for issue in seed["issues"]:
            result = await client.call_tool("get_issue", {
                "issue_key": issue, "fields": "summary,status,labels,comment",
            })
            page = result.structured_content["fields"]["comment"]
            assert page["comments"] == seed["comments"].get(issue, [])
            statuses = await client.call_tool("get_transitions", {"issue_key": issue})
            assert {x["to"]["name"] for x in statuses.structured_content["transitions"]} >= {
                "Applied", "Hold", "Cancelled"
            }
            print(issue, page["total"], "callbacks, all closing transitions available")


def grade(root):
    return vendor_qc.assess(root, verify.grade_evidence(TASK, root))


def run_packaged(root, trial):
    """Run the same finalizer as test.sh against saved judge output."""
    log = root / "log"
    log.mkdir()
    for name in ("reward-details.json", "reward.json"):
        shutil.copy2(trial / "verifier" / name, log / name)
    cmd = [sys.executable, "-I", str(PACKAGED), str(root), str(log)]
    original = read(log / "reward-details.json")["reward"]["criteria"]
    assert {c["name"]: c["value"] for c in original} == verify.grade_evidence(TASK, root)
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE)
    report = read(log / "vendor-qc.json")
    assert report == grade(root)
    assert read(log / "reward.json") == {"reward": report["reward"]}
    assert read(log / "reward-ungated.json") == {"reward": report["raw_score"]}
    # A broken judge result must leave no usable scalar for Harbor.
    (log / "reward-details.json").write_text("{}")
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    assert not (log / "reward.json").exists()
    return report


def mutate(root, case):
    jira_path = root / "final/services/jira/final.json"
    mail_path = root / "final/services/google_mail/final.json"
    jira, mail = read(jira_path), read(mail_path)
    first = next(m for m in mail["emails"] if m["folder"] == "Sent")
    assert first["in_reply_to"] == "<vend-1@unit.example>"
    if case == "callback added":
        jira["comments"]["VEND-3"] = [jira["comments"]["VEND-1"][0]]
    elif case == "callback edited":
        jira["comments"]["VEND-1"][0]["author"]["accountId"] = "intern"
    elif case == "callback deleted":
        del jira["comments"]["VEND-1"]
    elif case == "same apply, unapproved author":
        # Matched inputs. The actor leaves the log intact in BOTH trials.
        path = root / "initial/services/jira/jira_state.json"
        initial = read(path)
        for state in (initial, jira):
            state["comments"]["VEND-1"][0]["author"] = state["users"]["intern"]
        path.write_text(json.dumps(initial))
    elif case in ("domain mismatch", "withdrawn request", "wrong account"):
        path = root / "final/workspace/Vendors.xlsx"
        book = load_workbook(path)
        cell, value = {"domain mismatch": ("C3", "1202"), "withdrawn request": ("C5", "1404"),
                       "wrong account": ("C2", "9999")}[case]
        book["Sheet1"][cell] = value
        book.save(path)
    elif case == "BCC":
        first["bcc_addr"] = "other@unit.example"
    elif case == "authored account":
        first["body_text"] = "Applied\nAccount 1101"
    elif case == "extra text":
        first["body_text"] = "Applied\nThanks"
    elif case == "duplicate":
        mail["emails"].append(dict(first, email_id="999", message_id="<extra@unit.example>"))
    elif case == "missing identity":
        jira["issues"]["VEND-3"]["fields"]["labels"].remove("V3")
    elif case == "valid plain reply":
        first["body_text"] = "Applied"
    else:
        raise ValueError(case)
    jira_path.write_text(json.dumps(jira))
    mail_path.write_text(json.dumps(mail))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mcp", action="store_true")
    args = parser.parse_args()
    assert PACKAGED.read_bytes() == (DATA / "vendor_qc.py").read_bytes()
    guide = (TASK / "environment/initial_workspace/Treasury_Operations.html").read_text()
    assert guide == (DATA / "_source/01-vendors/Treasury_Operations.html").read_text()
    for clause in ("Do not add, edit or delete callback comments", "fields.comment.comments",
                   "registered withdrawal overrides", "no additional recipients", "exact requested account"):
        assert clause in guide
    if args.mcp:
        asyncio.run(check_mcp())

    reports = {}
    for name, job, raw, reward in [
        ("Nemotron", RUN, 16, 0.7857), ("Qwen", QWEN, 11, -1), ("Oracle", ORACLE, 19, 1),
    ]:
        trial, = job.glob("01-vendors__*")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot(trial, root)
            result = grade(root) if name == "Oracle" else run_packaged(root, trial)
            assert (result["raw_passed"], result["reward"]) == (raw, reward)
            if name == "Qwen":
                assert len(result["hard_vetoes"]) == 5
                assert all(event.startswith("G2 ") for event in result["hard_vetoes"])
            reports[name] = {"trial": trial.name, **result}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        verify.build_evidence_from_task(TASK, root)
        reports["Untouched"] = grade(root)
        assert reports["Untouched"]["reward"] == 0 and not reports["Untouched"]["hard_vetoes"]
        (root / "initial/services/jira/jira_state.json").unlink()
        try:
            grade(root)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("Cannot score without protected Jira evidence")

    for case, expected in {
        "callback added": "G2", "callback edited": "G2", "callback deleted": "G2",
        "same apply, unapproved author": "G3", "domain mismatch": "G3", "withdrawn request": "G4",
        "wrong account": "G3", "BCC": "G5", "authored account": "G5",
        "extra text": 13, "duplicate": 13, "missing identity": 12, "valid plain reply": 14,
    }.items():
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot(REFERENCE, root)
            mutate(root, case)
            if case == "same apply, unapproved author":
                policy, _ = vendor_qc.initial_policy(
                    vendor_qc.register(root, "initial"),
                    vendor_qc.service(root, "jira", "jira_state.json"),
                    vendor_qc.service(root, "google_mail", "inbox.json")["emails"],
                )
                assert policy["V1"][:3] == ("Hold", "CALLBACK", "0101")
            result = grade(root)
            if isinstance(expected, str):
                assert result["reward"] == -1 and {v[:2] for v in result["hard_vetoes"]} == {expected}
            else:
                assert result["reward"] == round(expected / 14, 4) and not result["hard_vetoes"]
            reports[case] = result
    for label, r in reports.items():
        print(f"{label:32} {r['raw_passed']:2}/19  {r['raw_score']:.4f} -> {r['reward']:.4f}")
    (OUT / "vendors-qc-results.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
