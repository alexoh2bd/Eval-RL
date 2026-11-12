"""Exercise the MCP server end to end over stdio (and HTTP) with the fake backend. No network."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import anyio
import pytest

from mcp import Client
from mcp.client.stdio import StdioServerParameters

REPO = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures" / "corpus"
LOG_KEYS = {"ts", "arm", "tool", "query", "k", "latency_ms", "n_results", "result_ids", "backend_usage"}


def server_params(log_path: Path, *extra: str) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "retrieval.mcp_embedding_server", "--backend", "fake", "--corpus", str(FIXTURE), *extra],
        env={"RETRIEVAL_LOG_PATH": str(log_path), "RETRIEVAL_ARM": "a2", "PYTHONPATH": str(REPO)},
        cwd=str(REPO),
    )


def text_of(result) -> str:
    return "\n".join(getattr(c, "text", "") for c in result.content)


def test_stdio_search_and_log(tmp_path):
    log = tmp_path / "calls.jsonl"

    async def go():
        async with Client(server_params(log)) as client:
            tools = (await client.list_tools()).tools
            assert [t.name for t in tools] == ["search_corpus"]
            props = tools[0].input_schema["properties"] if hasattr(tools[0], "input_schema") else tools[0].inputSchema["properties"]
            assert set(props) == {"query", "k"}  # ctx is not exposed
            r1 = await client.call_tool("search_corpus", {"query": "nginx reload webserver", "k": 3})
            r2 = await client.call_tool("search_corpus", {"query": "changelog compositional sections"})
            r3 = await client.call_tool("search_corpus", {"query": "zzzz-nothing-matches"})
            return text_of(r1), text_of(r2), text_of(r3)

    t1, t2, t3 = anyio.run(go)
    assert "inputs/t0002.jsonl" in t1.split("\n")[0]
    assert "inputs/t0001.json" in t2.split("\n")[0]
    assert t3 == "No results."

    entries = [json.loads(line) for line in log.read_text().splitlines()]
    assert len(entries) == 3
    for e in entries:
        assert LOG_KEYS <= set(e)
        assert e["arm"] == "a2" and e["tool"] == "search_corpus" and e["backend"] == "fake"
        assert e["latency_ms"] >= 0 and e["n_results"] == len(e["result_ids"])
        assert e["transport"] == "stdio" and e["trial_id"] is None and e["error"] is None
    assert entries[0]["k"] == 3 and entries[1]["k"] == 8
    assert entries[2]["n_results"] == 0
    assert entries[0]["backend_usage"]["simulated"] is True


def test_k_is_clamped(tmp_path):
    log = tmp_path / "calls.jsonl"

    async def go():
        async with Client(server_params(log)) as client:
            await client.call_tool("search_corpus", {"query": "verifier", "k": 500})
            await client.call_tool("search_corpus", {"query": "verifier", "k": 0})

    anyio.run(go)
    ks = [json.loads(line)["k"] for line in log.read_text().splitlines()]
    assert ks == [20, 1]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def http_server(tmp_path):
    port = free_port()
    log = tmp_path / "http.jsonl"
    env = {**os.environ, "RETRIEVAL_LOG_PATH": str(log), "RETRIEVAL_PROXY_TOKEN": "test-token", "PYTHONPATH": str(REPO)}
    proc = subprocess.Popen(
        [sys.executable, "-m", "retrieval.mcp_embedding_server", "--backend", "fake", "--corpus", str(FIXTURE),
         "--transport", "streamable-http", "--port", str(port)],
        cwd=REPO, env=env, stderr=subprocess.PIPE,
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/healthz", timeout=1)
            break
        except Exception:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail(proc.stderr.read().decode())
    yield url, log
    proc.terminate()
    proc.wait(timeout=10)


def post(url, body, token):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Retrieval-Trial": "trial-abc",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def test_http_rest_and_auth(http_server, tmp_path):
    url, log = http_server
    with pytest.raises(urllib.error.HTTPError) as exc:
        post(url + "/search", {"query": "nginx"}, token=None)
    assert exc.value.code == 401
    data = post(url + "/search", {"query": "nginx reload", "k": 2}, token="test-token")
    assert data["results"][0]["source"] == "inputs/t0002.jsonl"
    entry = json.loads(log.read_text().splitlines()[-1])
    assert entry["trial_id"] == "trial-abc" and entry["transport"] == "streamable-http" and entry["k"] == 2

    # the in-sandbox CLI shim against the same server
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"url": url, "token": "test-token", "trial_id": "trial-cli"}))
    out = subprocess.run([sys.executable, str(REPO / "retrieval" / "search_corpus_cli.py"), "changelog", "sections",
                          "-k", "1", "--config", str(cfg)], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "inputs/t0001.json" in out.stdout
    assert json.loads(log.read_text().splitlines()[-1])["trial_id"] == "trial-cli"


def test_http_mcp_client_with_headers(http_server):
    url, log = http_server
    import httpx2  # mcp 2.x HTTP client dependency
    from mcp.client.streamable_http import streamable_http_client

    async def go():
        headers = {"Authorization": "Bearer test-token", "X-Retrieval-Trial": "trial-mcp"}
        async with httpx2.AsyncClient(headers=headers) as http:
            async with Client(streamable_http_client(url + "/mcp", http_client=http)) as client:
                r = await client.call_tool("search_corpus", {"query": "nginx", "k": 1})
                return text_of(r)

    text = anyio.run(go)
    assert "inputs/t0002.jsonl" in text
    entry = json.loads(log.read_text().splitlines()[-1])
    assert entry["trial_id"] == "trial-mcp" and entry["transport"] == "streamable-http"
