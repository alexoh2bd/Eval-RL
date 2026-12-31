import asyncio
import time
from types import SimpleNamespace

import pytest

from harbor.environments.base import ExecResult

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


class _RecEnv:
    def __init__(self, wait_rc):
        self.calls, self.wait_rc = [], wait_rc

    async def exec(self, cmd, **k):
        self.calls.append((cmd, k.get("user")))
        rc = self.wait_rc if cmd.startswith("python3 -c") else 0
        return ExecResult(stdout="boot log", return_code=rc)


@pytest.mark.parametrize("wait_rc", [0, 1])
def test_start_services_launches_as_root_and_waits_for_mcp(tmp_path, wait_rc):
    # HANDBOOK images ship no CMD: the task's MCP proxy must be started before Codex looks for it
    agent = make(tmp_path, ledger=False, start_cmd="/app/scripts/start.sh", start_timeout_sec=5)
    agent.mcp_servers = [SimpleNamespace(url="http://localhost:8000/mcp")]
    env = _RecEnv(wait_rc)
    run = agent._start_services(env)
    if wait_rc:
        with pytest.raises(RuntimeError, match="boot log"):
            asyncio.run(run)
    else:
        asyncio.run(run)
    launch, wait = env.calls[0], env.calls[1]
    assert launch[1] == "root" and "setsid nohup sh -c /app/scripts/start.sh" in launch[0]
    assert wait[0].endswith("5.0 http://localhost:8000/mcp")


# ---------------------------------------------------------------- LedgerTerminus

def make_terminus(tmp_path, **kw):
    return ha.LedgerTerminus(logs_dir=tmp_path, model_name="vertex_ai/test-model", max_turns=30, **kw)


def test_terminus_kwargs_validation(tmp_path):
    with pytest.raises(ValueError, match="needs ledger"):
        make_terminus(tmp_path, ledger=False, audit_gate="block")
    with pytest.raises(ValueError, match="default or ledger_aware"):
        make_terminus(tmp_path, compaction="preserve_specifics")
    assert make_terminus(tmp_path, audit_gate="block", gate_max_turns=7).gate_max_turns == 7


def test_terminus_parse_options_drops_own_kwargs():
    ha.LedgerTerminus.parse_options({"audit_gate": "block", "ledger": True, "compaction": "ledger_aware",
                                     "gate_max_turns": 5, "max_turns": 10})


def test_terminus_gate_reenters_loop_with_capped_turns(tmp_path):
    agent = make_terminus(tmp_path, audit_gate="block", max_gate_rounds=2, gate_max_turns=5)
    agent._chat, agent._instruction, agent._trajectory_steps = object(), INSTRUCTION, []
    agent._n_episodes, agent._pending_completion = 12, True
    calls = []

    async def inner(self, prompt, chat, original_instruction=""):
        calls.append((prompt, agent._max_episodes, agent._pending_completion, agent._in_gate))
        agent._n_episodes = 3  # the loop restarts its counter

    # the real Terminus2 loop is replaced; LedgerTerminus must route gate rounds straight to it
    from harbor.agents.terminus_2.terminus_2 import Terminus2
    orig, Terminus2._run_agent_loop = Terminus2._run_agent_loop, inner
    try:
        asyncio.run(agent._gate_resume("fix it", 1, _Env(), None))
    finally:
        Terminus2._run_agent_loop = orig
    assert calls == [("fix it", 5, False, True)]
    assert agent._max_episodes == 30 and not agent._in_gate and agent._n_episodes == 15
    assert agent._trajectory_steps[0].source == "user" and agent._trajectory_steps[0].message == "fix it"


def test_terminus_summarize_appends_reload_note_only_when_ledger_aware(tmp_path):
    from harbor.agents.terminus_2.terminus_2 import Terminus2

    async def fake(self, chat, instruction, session):
        return "handoff", ["ref"]

    orig, Terminus2._summarize = Terminus2._summarize, fake
    try:
        plain = asyncio.run(make_terminus(tmp_path)._summarize(None, "", None))
        aware = asyncio.run(make_terminus(tmp_path, compaction="ledger_aware")._summarize(None, "", None))
    finally:
        Terminus2._summarize = orig
    assert plain == ("handoff", ["ref"])
    assert aware[0].startswith("handoff") and "matter show --min-salience 2" in aware[0]
