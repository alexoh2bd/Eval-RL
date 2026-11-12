"""Construct the Harbor wrapper agents and run their sandbox setup against a fake environment. No LLM, no sandbox."""

import json
from pathlib import Path

import anyio
import pytest
import yaml

from harbor.models.job.config import JobConfig
from retrieval.harbor_agents import RetrievalClaudeCode, RetrievalTerminus2

REPO = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures" / "corpus"


class FakeEnv:
    def __init__(self):
        self.calls = []

    async def exec(self, command, cwd=None, env=None, timeout_sec=None, user=None):
        self.calls.append(("exec", command, user))

        class R:
            return_code = 0
            stdout = "/usr/bin/python3"
            stderr = ""

        return R()

    async def upload_dir(self, src, dst):
        self.calls.append(("upload_dir", str(src), dst))

    async def upload_file(self, src, dst):
        content = Path(src).read_text() if str(src).endswith(".json") else None
        self.calls.append(("upload_file", dst, content))


def logs_dir(tmp_path):
    d = tmp_path / "task__abc123" / "agent"
    d.mkdir(parents=True, exist_ok=True)
    return d


def mcp_servers_from(config_path):
    cfg = JobConfig.model_validate(yaml.safe_load((REPO / config_path).read_text()))
    return cfg.agents[0].mcp_servers


def test_a1_uploads_corpus_read_only(tmp_path):
    agent = RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a1",
                               corpus_dir=str(FIXTURE))
    env = FakeEnv()
    anyio.run(agent._setup_arm, env)
    assert ("upload_dir", str(FIXTURE.resolve()), "/corpus") in env.calls
    assert any("chmod -R a+rX,a-w /corpus" in c[1] for c in env.calls if c[0] == "exec")


def test_arm_validation(tmp_path):
    with pytest.raises(ValueError):
        RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a1")
    with pytest.raises(ValueError):
        RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a0",
                           corpus_dir=str(FIXTURE))
    with pytest.raises(ValueError):
        RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a3")
    with pytest.raises(ValueError):  # claude-code a2 without an MCP server
        RetrievalClaudeCode(logs_dir(tmp_path), model_name="anthropic/claude-opus-5-5", arm="a2")


def test_terminus_a2_installs_cli(tmp_path, monkeypatch):
    monkeypatch.setenv("RETRIEVAL_PROXY_TOKEN", "tok")
    agent = RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a2",
                               retrieval_url="https://example.test")
    env = FakeEnv()
    anyio.run(agent._setup_arm, env)
    uploads = {c[1]: c[2] for c in env.calls if c[0] == "upload_file"}
    assert json.loads(uploads["/opt/retrieval/config.json"]) == {
        "url": "https://example.test", "token": "tok", "trial_id": "task__abc123"}
    assert "/opt/retrieval/search_corpus_cli.py" in uploads
    assert any("/usr/local/bin/search_corpus" in c[1] for c in env.calls if c[0] == "exec")


def test_claude_code_a2_mcp_registration(tmp_path, monkeypatch):
    monkeypatch.setenv("RETRIEVAL_PROXY_TOKEN", "tok-secret")
    servers = mcp_servers_from("configs/retrieval/claude-code/arm-a2.yaml")
    agent = RetrievalClaudeCode(logs_dir(tmp_path), model_name="anthropic/claude-opus-5-5", arm="a2",
                                mcp_servers=servers)
    header_env = agent.mcp_header_env
    # header values travel only via generated MCP_AUTH_* exec env vars
    assert set(header_env.env.values()) == {"Bearer tok-secret", "task__abc123"}
    assert "tok-secret" in "".join(header_env.secrets)
    cmd = agent._build_register_mcp_servers_command()
    assert "tok-secret" not in cmd and "corpus-search" in cmd and "${MCP_AUTH_" in cmd


def test_task_mcp_servers_are_allowed_in_every_arm(tmp_path):
    from harbor.models.task.config import MCPServerConfig

    world = MCPServerConfig(name="world", transport="streamable-http", url="http://world:8000/mcp")
    RetrievalClaudeCode(logs_dir(tmp_path), model_name="anthropic/claude-opus-5-5", arm="a0", mcp_servers=[world])
    with pytest.raises(ValueError):  # a0 must not get the retrieval server
        RetrievalClaudeCode(logs_dir(tmp_path), model_name="anthropic/claude-opus-5-5", arm="a0",
                            mcp_servers=[world, *mcp_servers_from("configs/retrieval/claude-code/arm-a2.yaml")])
