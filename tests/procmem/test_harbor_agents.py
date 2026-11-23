import pytest

from procmem import harbor_agents as ha

INSTRUCTION = """Review the attached FEIS and prepare a memo. Output: `feis-issue-memorandum.docx`.

- Write your deliverable(s) directly in `/app/` using these exact filenames:
  - `feis-issue-memorandum.docx`
"""


def test_deliverables_from_instruction():
    assert ha.deliverables_from_instruction(INSTRUCTION) == ["/app/feis-issue-memorandum.docx"]
    assert ha.deliverables_from_instruction("ledger at `/app/.matter/ledger.jsonl`") == []


def test_gate_message_lists_missing_and_rules():
    report = {"coverage": 0.5, "min_salience": 2, "missing_files": [],
              "missing": [{"id": "L-002", "kind": "figure", "claim": "847 letters, 723 answered",
                           "missing_values": ["847"], "src": {"doc": "feis.docx", "loc": "App K"}}],
              "rules_checklist": [{"id": "L-009", "claim": "Quantify discrepancies"}]}
    msg = ha.gate_message(report, 1, 2)
    assert "round 1 of 2" in msg and "50%" in msg
    assert "L-002 [figure] 847 letters, 723 answered (missing: 847; source feis.docx:App K)" in msg
    assert "L-009 Quantify discrepancies" in msg


def make(tmp_path, **kw):
    return ha.LedgerCodex(logs_dir=tmp_path, model_name="openai/gpt-6-luna", **kw)


def test_config_adds_compaction_keys(tmp_path):
    agent = make(tmp_path, compaction="ledger_aware", auto_compact_token_limit=200000)
    cfg = agent._build_effective_config()
    assert cfg["compact_prompt"].endswith("log any unlogged specifics above with `matter add` first.")
    assert cfg["model_auto_compact_token_limit"] == 200000
    assert "compact_prompt" not in make(tmp_path)._build_effective_config()


def test_parse_options_drops_own_kwargs():
    if not hasattr(ha.Codex, "parse_options"):
        pytest.skip("harbor < 0.25 has no parse_options")
    ha.LedgerCodex.parse_options({"audit_gate": "block", "ledger": True, "compaction": "ledger_aware"})


@pytest.mark.parametrize("kw,err", [
    ({"audit_gate": "sometimes"}, "audit_gate"),
    ({"ledger": False, "audit_gate": "block"}, "needs ledger"),
    ({"ledger": False, "compaction": "ledger_aware"}, "needs ledger"),
    ({"coverage_threshold": 0}, "coverage_threshold"),
])
def test_invalid_kwargs(tmp_path, kw, err):
    with pytest.raises(ValueError, match=err):
        make(tmp_path, **kw)
