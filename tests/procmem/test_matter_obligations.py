"""Obligation/source entries (arm M2): binding checks, must_not, non-in-force sources, SKILL.md.

Fixtures mirror real misses in the M0 Harvey run: the NDA memo named the target ("Calyx") instead of
the code name, and the healthcare cover note left out the sender (Osei, HLM) and matter number.
"""
import asyncio
import json
import time

import pytest

from procmem import matter_cli as mc
from procmem.harbor_agents import gate_message
from tests.procmem.test_harbor_agents import INSTRUCTION, _Env, _report, make


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("MATTER_DIR", str(tmp_path / ".matter"))
    rows = [
        {"kind": "source", "claim": "Partner's instruction email governs the counter-turn", "src": "tsao-to-osei.eml",
         "role": "instruction", "issuer": "Evelyn Tsao", "basis": "client instruction to outside counsel"},
        {"kind": "source", "claim": "Playbook v4.1 replaced by v4.2", "src": "playbook-v4-1.docx", "role": "playbook",
         "status": "superseded"},
        {"kind": "obligation", "claim": "Cover note is sent by Daniel K. Osei of HLM", "values": ["Osei", "HLM"],
         "src": "tsao-to-osei.eml", "class": "metadata", "salience": 3},
        {"kind": "obligation", "claim": "Cite matter number MM-2024-0047", "values": ["MM-2024-0047"],
         "src": "tsao-to-osei.eml", "class": "metadata", "salience": 3},
        {"kind": "obligation", "claim": "Base rebate counter at 22.0% of WAC", "values": ["22.0%"],
         "src": "tsao-to-osei.eml", "salience": 3},
        {"kind": "obligation", "polarity": "must_not", "claim": "Do not name the target; use Canopy",
         "values": ["Calyx"], "src": "prescott.eml", "class": "metadata"},
        {"kind": "obligation", "status": "superseded", "claim": "v4.1: base rebate floor 25%", "values": ["25%", "22.0%"],
         "src": "playbook-v4-1.docx"},
        {"kind": "obligation", "claim": "Rate each deviation using the playbook's own tiers", "src": "playbook-v4-2.docx"},
    ]
    mc.add_entries(rows)
    return tmp_path


def audit_of(tmp_path, text):
    doc = tmp_path / "cover-note.md"
    doc.write_text(text)
    return mc.audit([doc], 2)


def test_metadata_obligations_flag_the_m0_misses(ledger):
    rep = audit_of(ledger, "From Evelyn Tsao, PharmaCrest. We counter the base rebate at 22.0% of WAC.")
    missing = {m["id"]: m["missing_values"] for m in rep["missing"]}
    assert missing == {"L-003": ["Osei", "HLM"], "L-004": ["MM-2024-0047"]}
    assert rep["n_checked"] == 3 and rep["n_covered"] == 1
    assert [r["id"] for r in rep["rules_checklist"]] == ["L-008"]  # judgment item: checklist, not a string check


def test_all_values_required_and_clean_pass(ledger):
    rep = audit_of(ledger, "Daniel K. Osei, Partner, HLM, re MM-2024-0047 (Project Canopy): base rebate 22.0%.")
    assert rep["missing"] == [] and rep["violations"] == [] and rep["distractor_hits"] == []
    rep = audit_of(ledger, "Osei, MM-2024-0047, 22.0%")  # HLM absent: one value short is still a miss
    assert [m["id"] for m in rep["missing"]] == ["L-003"]


def test_must_not_violation_and_superseded_values(ledger):
    rep = audit_of(ledger, "Osei HLM MM-2024-0047. Calyx's draft: rebate 22.0%, though v4.1 set a 25% floor.")
    assert [(v["id"], v["forbidden_present"]) for v in rep["violations"]] == [("L-006", ["Calyx"])]
    # 25% is reported; 22.0% is shared with an in-force obligation, so it is not evidence of the old source
    assert [(d["id"], d["values_present"]) for d in rep["distractor_hits"]] == [("L-007", ["25%"])]
    assert "L-007" not in {m["id"] for m in rep["missing"]}


def test_validation():
    with pytest.raises(ValueError, match="must_not"):
        mc.make_entry({"kind": "obligation", "polarity": "must_not", "claim": "no X"}, [])
    with pytest.raises(ValueError, match="status"):
        mc.make_entry({"kind": "obligation", "status": "stale", "claim": "x", "values": ["x"]}, [])
    e = mc.make_entry({"kind": "obligation", "claim": "pay 18% by 2025"}, [])
    assert e["values"] == [] and (e["polarity"], e["class"], e["status"]) == ("must", "substantive", "in_force")
    assert mc.make_entry({"kind": "fact", "claim": "x", "status": "superseded"}, [])["status"] == "open"


def test_cli_add_and_skill(ledger, capsys):
    assert mc.main(["add", "--kind", "obligation", "--claim", "cc Prescott", "--value", "Prescott",
                    "--class", "metadata", "--issuer", "VP Prescott", "--note", "partner prefers bcc; following cc"]) == 0
    assert capsys.readouterr().out.strip() == "L-009"
    assert mc.main(["skill"]) == 0
    skill = (ledger / ".matter" / "SKILL.md").read_text()
    for needle in ("## Authority map", "tsao-to-osei.eml: instruction, in_force, issued by Evelyn Tsao",
                   "## Must do: form, names, addressing, numbers", "- [ ] L-004 Cite matter number",
                   "## Must not do", "forbidden: Calyx", "## Not binding: do NOT follow", "L-007 (superseded)",
                   "## Flag-but-follow notes", "L-009: partner prefers bcc"):
        assert needle in skill, needle
    assert mc.main(["show", "--kind", "obligation", "--ids", "L-006"]) == 0
    assert "[obligation must_not metadata in_force s2]" in capsys.readouterr().out


def test_gate_message_lists_violations_and_distractors():
    rep = _report(1.0) | {"violations": [{"id": "L-006", "claim": "no target name", "forbidden_present": ["Calyx"]}],
                          "distractor_hits": [{"id": "L-007", "status": "superseded", "claim": "v4.1 floor",
                                               "values_present": ["25%"]}]}
    msg = gate_message(rep, 1, 2)
    assert "L-006 no target name (present: Calyx)" in msg and "L-007 (superseded) v4.1 floor (present: 25%)" in msg


def _obl_missing():
    rep = _report(0.95)
    rep["missing"] = [{"id": "L-003", "kind": "obligation", "claim": "sender", "missing_values": ["Osei"], "src": {}}]
    return rep


@pytest.mark.parametrize("reports,actions", [
    ([_report(1.0) | {"violations": [{"id": "L-6", "claim": "x", "forbidden_present": ["Calyx"]}]}, _report(1.0)],
     ["resume", "pass"]),
    ([_obl_missing(), _report(1.0)], ["resume", "pass"]),  # above the coverage threshold, but binding
    ([_report(None) | {"violations": [{"id": "L-6", "claim": "x", "forbidden_present": ["Calyx"]}]}, _report(1.0)],
     ["resume", "pass"]),  # no checkable values, yet a violation still gates
])
def test_gate_blocks_on_obligations(tmp_path, reports, actions):
    agent = make(tmp_path, audit_gate="block", max_gate_rounds=2, coverage_threshold=0.9)
    queue, logs = list(reports), []

    async def audit(env, paths):
        return queue.pop(0)

    async def write_log(env, name, payload):
        logs.append(json.loads(json.dumps(payload)))

    async def resume(msg, env, ctx):
        pass

    agent._audit, agent._write_log, agent.resume = audit, write_log, resume
    asyncio.run(agent._gate(INSTRUCTION, _Env(), None, time.monotonic()))
    assert [r["action"] for r in logs[-1]["rounds"]] == actions


@pytest.mark.skipif(not mc.shutil.which("pandoc"), reason="needs pandoc, as the grader does")
def test_docx_pandoc_cannot_read_counts_as_missing(ledger):
    # M2 NDA run: the redline's text was readable from the zip, but pandoc (the grader's extractor) failed on it
    import zipfile
    bad = ledger / "redline.docx"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("word/document.xml", "<w:document><w:body><w:p><w:t>Osei HLM MM-2024-0047 22.0%</w:t></w:p>")
    rep = mc.audit([bad], 2)
    assert len(rep["missing_files"]) == 1 and "unreadable" in rep["missing_files"][0]
    assert rep["n_covered"] == 0
    assert "pandoc <file> -t plain" in gate_message(rep, 1, 2)
