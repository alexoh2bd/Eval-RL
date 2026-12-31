import json

import pytest
from openpyxl import Workbook

from desk.serve import ROOTS, current_services, diff, file_changes, rubric, safe_path

SEED = json.loads((ROOTS["handbook-train"] / "01-vendors/environment/initial_external_services/google_mail/inbox.json").read_text())


def test_sent_email_is_one_added_record():
    after = {**SEED, "emails": SEED["emails"] + [{"email_id": "12", "folder": "Sent", "subject": "Re: V1", "body_text": "done"}],
             "next_email_id": 13}
    changes = diff(SEED, after)
    assert [(c["path"], c["kind"], c["label"]) for c in changes] == [(["emails", "12"], "added", "Re: V1")]


def test_jira_status_change_names_the_issue():
    status = {"id": "1", "name": "Open", "statusCategory": {"id": 2, "key": "new"}}
    before = {"issues": {"VEND-2": {"id": "10002", "key": "VEND-2", "fields": {"summary": "Vendor change V2", "status": status, "labels": []}}}}
    after = json.loads(json.dumps(before))
    hold = {"id": "3", "name": "Hold", "statusCategory": {"id": 4, "key": "indeterminate"}}
    after["issues"]["VEND-2"]["fields"].update(status=hold, labels=["DOMAIN"], updated="now")
    changes = {tuple(c["path"]): c for c in diff(before, after)}
    assert set(changes) == {("issues", "VEND-2", "fields", "status"), ("issues", "VEND-2", "fields", "labels")}
    assert changes[("issues", "VEND-2", "fields", "status")]["label"] == "Vendor change V2"
    assert (changes[("issues", "VEND-2", "fields", "status")]["before"], changes[("issues", "VEND-2", "fields", "status")]["after"]) == ("Open", "Hold")
    assert changes[("issues", "VEND-2", "fields", "labels")]["after"] == ["DOMAIN"]


def test_normalization_defaults_are_not_changes():
    # the services add empty defaults (labels: [], scheduled_time: null) when they load a seed
    assert diff({"emails": [{"email_id": "1"}]}, {"emails": [{"email_id": "1", "labels": [], "scheduled_time": None}]}) == []


def test_xlsx_cell_change_keeps_text_ids(tmp_path):
    for side, value in (("a", "0202"), ("b", "1101")):
        (tmp_path / side).mkdir()
        wb = Workbook()
        wb.active.title = "Sheet1"
        wb.active["C3"] = value
        wb.save(tmp_path / side / "Vendors.xlsx")
    (tmp_path / "b" / "note.txt").write_text("new")
    changes = file_changes(tmp_path / "a", tmp_path / "b")
    assert changes[0]["path"] == ["files", "Vendors.xlsx", "Sheet1!C3"]
    assert (changes[0]["before"], changes[0]["after"]) == ("0202", "1101")
    assert changes[1]["path"] == ["files", "note.txt"] and changes[1]["kind"] == "added"


def test_only_seeded_services_show(tmp_path):
    data, seeded = tmp_path / "data", tmp_path / "seed"
    (data / "jira").mkdir(parents=True)
    (data / "shopify").mkdir()
    (seeded / "jira").mkdir(parents=True)
    (data / "jira" / "initial.json").write_text('{"issues": {}}')
    (data / "jira" / "final.json").write_text('{"issues": {"A-1": {}}}')
    (data / "shopify" / "initial.json").write_text("{}")
    assert current_services(data, seeded) == {"jira": {"issues": {"A-1": {}}}}


def test_rubric_reads_every_family():
    vendors = rubric(ROOTS["handbook-train"] / "01-vendors")
    assert len(vendors) == 19 and vendors[0]["group"] == "BANK-01 · expected_output"
    harvey = rubric(ROOTS["harvey-labs-16"] / "banking-finance-draft-markup-of-term-sheet")
    assert len(harvey) == 58 and harvey[0]["name"] == "C-001"
    assert all(row["description"] for row in vendors + harvey)


def test_safe_path_stays_inside(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    assert safe_path(tmp_path, "a.txt") == (tmp_path / "a.txt").resolve()
    for bad in ("../a.txt", "/etc/passwd", "", "missing.txt"):
        with pytest.raises(ValueError):
            safe_path(tmp_path, bad)
