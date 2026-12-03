import asyncio
import time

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


def test_gate_message_without_coverage():
    msg = ha.gate_message({"coverage": None, "min_salience": 2, "missing_files": ["/app/m.docx"], "missing": []}, 1, 2)
    assert "Coverage is 0%" in msg and "MISSING FILE /app/m.docx" in msg


def make(tmp_path, **kw):
    return ha.LedgerCodex(logs_dir=tmp_path, model_name="openai/gpt-6-luna", **kw)


def test_config_adds_compaction_keys(tmp_path):
    cfg = make(tmp_path, compaction="ledger_aware")._build_effective_config()
    assert cfg["compact_prompt"].endswith("log any unlogged specifics above with `matter add` first.")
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


class _Env:
    async def exec(self, *a, **k):
        return None


def _report(coverage, missing_files=()):
    return {"coverage": coverage, "n_checked": 0 if coverage is None else 4, "min_salience": 2,
            "missing": [] if coverage in (None, 1.0) else [{"id": "L-001", "kind": "figure", "claim": "x",
                                                            "missing_values": ["60"], "src": {}}],
            "missing_files": list(missing_files), "rules_checklist": []}


@pytest.mark.parametrize("reports,actions,resumes", [
    ([_report(1.0)], ["pass"], 0),
    ([_report(0.5), _report(0.95)], ["resume", "pass"], 1),
    ([_report(0.5), _report(0.5)], ["resume", "resume"], 2),
    ([_report(None, ["/app/m.docx"]), _report(1.0)], ["resume", "pass"], 1),
    ([_report(None)], ["skip: ledger has no checkable entries"], 0),
])
def test_gate_decisions(tmp_path, reports, actions, resumes):
    agent = make(tmp_path, audit_gate="block", max_gate_rounds=2)
    queue, logs, resumed = list(reports), [], []

    async def audit(env, paths):
        return queue.pop(0)

    async def write_log(env, name, payload):
        logs.append(payload)

    async def resume(msg, env, ctx):
        resumed.append(msg)

    agent._audit, agent._write_log, agent.resume = audit, write_log, resume
    asyncio.run(agent._gate(INSTRUCTION, _Env(), None, time.monotonic()))
    assert [r["action"] for r in logs[-1]["rounds"]] == actions
    assert len(resumed) == resumes
