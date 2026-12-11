import json
import zipfile

import pytest

from procmem import matter_cli as mc


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("MATTER_DIR", str(tmp_path / ".matter"))
    return tmp_path


def run(*argv, capsys):
    code = mc.main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def entries(tmp):
    return mc.load(tmp / ".matter" / "ledger.jsonl")


def test_add_assigns_ids_and_dedupes(ledger, capsys):
    code, out, _ = run("add", "--kind", "figure", "--claim", "FEIS estimates 60 tortoises taken",
                       "--value", "60", "--src", "feis.docx:4.3", "--salience", "3", capsys=capsys)
    assert code == 0 and out.strip() == "L-001"
    code, out, _ = run("add", "--kind", "figure", "--claim", "FEIS estimates 60 tortoises TAKEN",
                       "--value", "60", "--src", "feis.docx:4.3", capsys=capsys)
    assert "duplicate" in out
    code, out, _ = run("add", "--kind", "figure", "--claim", "FEIS assumes 60 acres of habitat",
                       "--value", "60", "--src", "feis.docx:4.3", capsys=capsys)
    assert out.strip() == "L-002"  # same value and source, different fact: kept
    code, out, _ = run("add", "--kind", "figure", "--claim", "BiOp ITS authorizes 50", "--value", "50",
                       "--src", "biop.docx:ITS", "--vs", "L-001", capsys=capsys)
    assert out.strip() == "L-003"
    e = entries(ledger)
    assert [x["id"] for x in e] == ["L-001", "L-002", "L-003"]
    assert e[0]["src"] == {"doc": "feis.docx", "loc": "4.3"} and e[2]["vs"] == ["L-001"]


def test_auto_values_and_validation(ledger, capsys):
    run("add", "--claim", "DTPA asks for a 5:1 ratio over 4,200 acres", capsys=capsys)
    assert entries(ledger)[0]["values"] == ["5:1", "4,200"]
    code, _, err = run("add", "--claim", "x", "--vs", "L-999", capsys=capsys)
    assert code == 2 and "unknown ids" in err


def test_batch_show_filters_and_link(ledger, capsys, tmp_path):
    batch = tmp_path / "b.jsonl"
    batch.write_text("\n".join(json.dumps(x) for x in [
        {"kind": "party_position", "claim": "DTPA proposes 5:1 compensation", "values": ["5:1", "DTPA"],
         "src": "dtpa.docx:p2", "topics": ["tortoise"], "salience": 3},
        {"kind": "rule", "claim": "Playbook: reject equity sweeps above 0%", "src": "playbook.docx:5.1", "salience": 3},
        {"kind": "fact", "claim": "Letter dated 2024", "salience": 1},
    ]))
    code, out, _ = run("add-batch", str(batch), capsys=capsys)
    assert code == 0 and out.startswith("added 3")
    _, out, _ = run("show", "--topic", "tortoise", capsys=capsys)
    assert "L-001" in out and "L-002" not in out
    _, out, _ = run("show", "--min-salience", "3", "--kind", "rule", capsys=capsys)
    assert out.strip().startswith("L-002")
    run("link", "L-001", "L-003", capsys=capsys)
    e = {x["id"]: x for x in entries(ledger)}
    assert e["L-001"]["vs"] == ["L-003"] and e["L-003"]["vs"] == ["L-001"]


@pytest.mark.parametrize("raw,values", [
    ({"value": "4,200 acres"}, ["4,200 acres"]),
    ({"values": "5:1"}, ["5:1"]),
    ({"values": 60}, ["60"]),
    ({"value": ["60", "DTPA"]}, ["60", "DTPA"]),
])
def test_value_shapes(raw, values):
    assert mc.make_entry({"kind": "figure", "claim": "c", **raw}, [])["values"] == values


@pytest.mark.parametrize("value,kind,norm", [
    ("4,200 acres", "number", 4200.0),
    ("$4.2M", "number", 4.2e6),
    ("18%", "number", 18.0),
    ("327,600 MT CO2e", "number", 327600.0),
    ("5:1", "ratio", "5:1"),
    ("6-054", "text", "6-054"),
    ("Coyote Flats", "text", "coyote flats"),
])
def test_classify_value(value, kind, norm):
    assert mc.classify_value(value) == (kind, norm)


def _write_docx(path, paragraphs, deleted=""):
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    if deleted:
        body += f"<w:p><w:del><w:r><w:delText>{deleted}</w:delText></w:r></w:del></w:p>"
    xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
           f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


def test_audit_reports_missing_entries(ledger, capsys, monkeypatch):
    monkeypatch.setattr(mc.shutil, "which", lambda _: None)  # exercise the no-pandoc docx path
    for args in (
        ("--kind", "figure", "--claim", "FEIS take 60", "--value", "60", "--salience", "3"),
        ("--kind", "figure", "--claim", "Comment letters 847, answered 723", "--value", "847", "--value", "723"),
        ("--kind", "party_position", "--claim", "DTPA wants 5:1", "--value", "5:1", "--value", "DTPA"),
        ("--kind", "figure", "--claim", "Project spans 4,200 acres", "--value", "4,200 acres"),
        ("--kind", "fact", "--claim", "minor", "--value", "999", "--salience", "1"),
        ("--kind", "rule", "--claim", "Quantify every discrepancy", "--salience", "3"),
    ):
        run("add", *args, capsys=capsys)
    doc = ledger / "memo.docx"
    _write_docx(doc, ["The FEIS predicts take of 60 tortoises.", "DTPA asks for 5 : 1 mitigation.",
                      "The site covers 4200 acres."], deleted="847 letters")
    code, out, _ = run("audit", str(doc), "--json", capsys=capsys)
    rep = json.loads(out)
    assert code == 0
    assert rep["n_checked"] == 4  # salience-1 and rule entries are not scored
    assert [m["id"] for m in rep["missing"]] == ["L-002"]  # deleted text does not count
    assert rep["coverage"] == 0.75
    assert [r["id"] for r in rep["rules_checklist"]] == ["L-006"]
    assert (ledger / ".matter" / "audit.json").exists()


def test_audit_scaled_and_missing_file(ledger, capsys):
    run("add", "--kind", "figure", "--claim", "Fees $4.2M", "--value", "$4.2M", capsys=capsys)
    md = ledger / "memo.md"
    md.write_text("Transaction expenses of $4,200,000 are uncapped.")
    _, out, _ = run("audit", str(md), str(ledger / "absent.docx"), "--json", capsys=capsys)
    rep = json.loads(out)
    assert rep["coverage"] == 1.0 and rep["missing_files"] == [str(ledger / "absent.docx")]
