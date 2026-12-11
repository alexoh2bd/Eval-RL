"""Construct the Harbor wrapper agents and run their sandbox setup against a fake environment. No LLM, no sandbox."""

import json
from pathlib import Path

import anyio
import pytest
import yaml

from harbor.models.job.config import JobConfig
from retrieval import make_arm_configs
from retrieval.harbor_agents import RetrievalCodex, RetrievalTerminus2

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
    with pytest.raises(ValueError):  # terminus-2 has no MCP client, so no Nexus arm
        RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a3")
    with pytest.raises(ValueError):  # codex a2 without an MCP server
        RetrievalCodex(logs_dir(tmp_path), model_name="openai/gpt-6-luna", arm="a2")
    with pytest.raises(ValueError):  # a4 needs a memory folder
        RetrievalCodex(logs_dir(tmp_path), model_name="openai/gpt-6-luna", arm="a4")
    with pytest.raises(ValueError):  # memory only in a4
        RetrievalCodex(logs_dir(tmp_path), model_name="openai/gpt-6-luna", arm="a0", memory_dir=str(tmp_path))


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


CODEX = "openai/gpt-6-luna"


def make_memory(tmp_path):
    mem = tmp_path / "memory"
    mem.mkdir()
    (mem / "MEMORY.md").write_text("# Lessons\n- run the tests before finishing\n")
    return mem


def test_codex_a2_mcp_config_keeps_secrets_out(tmp_path, monkeypatch):
    monkeypatch.setenv("RETRIEVAL_PROXY_TOKEN", "tok-secret")
    servers = mcp_servers_from("configs/retrieval/codex/arm-a2.yaml")
    agent = RetrievalCodex(logs_dir(tmp_path), model_name=CODEX, arm="a2", mcp_servers=servers)
    header_env = agent.mcp_header_env
    # header values travel only via generated MCP_AUTH_* exec env vars
    assert set(header_env.env.values()) == {"Bearer tok-secret", "task__abc123"}
    assert "tok-secret" in "".join(header_env.secrets)
    config = agent._build_effective_config()
    entry = config["mcp_servers"]["corpus-search"]
    assert entry["url"].endswith("/mcp")
    assert set(entry["env_http_headers"]) == {"Authorization", "X-Retrieval-Trial"}
    assert "tok-secret" not in json.dumps(config)
    assert config["features"]["memories"] is True  # on in every arm, as in FrontierMemory


def test_codex_web_search_off_and_memories_on_in_a0(tmp_path):
    agent = RetrievalCodex(logs_dir(tmp_path), model_name=CODEX, arm="a0")
    config = agent._build_effective_config()
    assert config["web_search"] == "disabled"
    assert config["features"]["memories"] is True
    assert "mcp_servers" not in config


def test_codex_a4_uses_native_memory(tmp_path):
    mem = make_memory(tmp_path)
    agent = RetrievalCodex(logs_dir(tmp_path), model_name=CODEX, arm="a4", memory_dir=str(mem))
    assert agent.options.memory_dir == str(mem)  # handed to MemoryCodex, which seeds $CODEX_HOME/memories
    env = FakeEnv()
    anyio.run(agent._setup_arm, env)
    assert env.calls == []  # no /memory upload for codex


def test_terminus_a4_uploads_memory_read_only(tmp_path):
    mem = make_memory(tmp_path)
    agent = RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a4",
                               memory_dir=str(mem))
    env = FakeEnv()
    anyio.run(agent._setup_arm, env)
    assert ("upload_dir", str(mem.resolve()), "/memory") in env.calls
    with pytest.raises(ValueError):  # invalid memory folder (no MEMORY.md)
        RetrievalTerminus2(logs_dir(tmp_path), model_name="anthropic/claude-sonnet-5-5", arm="a4",
                           memory_dir=str(tmp_path / "task__abc123"))


def test_task_mcp_servers_are_allowed_in_every_arm(tmp_path):
    from harbor.models.task.config import MCPServerConfig

    world = MCPServerConfig(name="world", transport="streamable-http", url="http://world:8000/mcp")
    RetrievalCodex(logs_dir(tmp_path), model_name=CODEX, arm="a0", mcp_servers=[world])
    with pytest.raises(ValueError):  # a0 must not get the retrieval server
        RetrievalCodex(logs_dir(tmp_path), model_name=CODEX, arm="a0",
                       mcp_servers=[world, *mcp_servers_from("configs/retrieval/codex/arm-a2.yaml")])


def _args(agent, **kw):
    import argparse
    base = dict(agent=agent, model=make_arm_configs.DEFAULT_MODELS[agent], max_turns=30, agent_timeout=None,
                corpus="datasets/frontiermemory/corpus", memory_dir="mem", retrieval_url="https://tunnel.example",
                nexus_url="https://nexus.example/mcp", allow_host=[], dataset_path=None, dataset_name="x",
                dataset_version="v1", task_names=None, grading_model="", n_attempts=3, n_concurrent=2,
                memory_mb=5120, storage_mb=15360, env="daytona", reasoning_effort=None)
    base.update(kw)
    return argparse.Namespace(**base)


def test_allowlist_per_agent():
    hosts = lambda agent, arm: make_arm_configs.build(_args(agent), arm)["agents"][0].get("extra_allowed_hosts")
    # codex calls the model from inside the sandbox: model host always listed
    assert hosts("codex", "a0") == ["api.openai.com"]
    assert hosts("codex", "a2") == ["api.openai.com", "tunnel.example"]
    assert hosts("codex", "a3") == ["api.openai.com", "nexus.example"]
    # terminus-2 calls the model from the host: only the retrieval host
    assert hosts("terminus-2", "a0") is None
    assert hosts("terminus-2", "a2") == ["tunnel.example"]


def test_defaults_fit_daytona_quota_one_at_a_time():
    """10 vCPU / 10 GiB / 30 GiB quota, 10 GB disk per sandbox: every task's CPU/RAM ask fits; disk is capped."""
    import tomllib

    cfg = make_arm_configs.build(_args("codex", n_concurrent=1, memory_mb=0, storage_mb=10240, agent_timeout=900), "a1")
    assert cfg["n_concurrent_trials"] == 1
    assert "override_memory_mb" not in cfg["environment"]
    assert cfg["environment"]["override_storage_mb"] == 10240
    assert cfg["agents"][0]["override_timeout_sec"] == 900
    root = REPO / "datasets/frontiermemory/tasks"
    if not root.is_dir():
        pytest.skip("FrontierMemory tasks not downloaded")
    for task in root.glob("*/task.toml"):
        env = tomllib.loads(task.read_text()).get("environment", {})
        assert env.get("cpus", 1) <= 10 and env.get("memory_mb", 0) <= 10 * 1024
        assert env.get("storage_mb", 0) <= 30 * 1024, task  # capped to 10 GB by override_storage_mb


def test_terminus_skips_mcp_tool_tasks():
    if not (REPO / "datasets/frontiermemory/tasks").is_dir():
        pytest.skip("FrontierMemory tasks not downloaded")
    names = make_arm_configs.task_names_for("terminus-2", "datasets/frontiermemory/tasks", None)
    assert names and not set(names) & make_arm_configs.MCP_TOOL_TASKS
    assert make_arm_configs.task_names_for("codex", "datasets/frontiermemory/tasks", None) is None


def test_generated_configs_validate():
    for path in sorted((REPO / "configs/retrieval").glob("*/arm-*.yaml")):
        JobConfig.model_validate(yaml.safe_load(path.read_text()))


def test_generated_configs_instantiate_via_harbor_factory(tmp_path, monkeypatch):
    """What a real run does: AgentFactory builds each config's agent (catches unknown kwargs)."""
    from harbor.agents.factory import AgentFactory

    for var in ("RETRIEVAL_PROXY_TOKEN", "PINECONE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(var, "dummy")
    mem = make_memory(tmp_path)
    paths = sorted((REPO / "configs/retrieval").glob("*/arm-*.yaml"))
    assert paths
    for path in paths:
        raw = yaml.safe_load(path.read_text())
        kw = raw["agents"][0]["kwargs"]
        if "memory_dir" in kw:
            kw["memory_dir"] = str(mem)
        if "corpus_dir" in kw:
            kw["corpus_dir"] = str(FIXTURE)
        cfg = JobConfig.model_validate(raw).agents[0]
        # as Trial._init_agent does: job-level MCP servers are passed in explicitly
        extra = {"mcp_servers": cfg.mcp_servers} if cfg.mcp_servers else {}
        # as `harbor run` does before queueing trials: raw kwargs through preflight
        agent_cls = type(AgentFactory.create_agent_from_config(cfg, logs_dir=logs_dir(tmp_path), **extra))
        agent_cls.preflight(dict(kw))
        agent = AgentFactory.create_agent_from_config(cfg, logs_dir=logs_dir(tmp_path), **extra)
        assert agent.arm == kw["arm"], path
