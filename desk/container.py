"""Run a Handbook task image and call its MCP tools, the same way an agent's harness does."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import time
import tomllib
import urllib.request
from pathlib import Path

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

PLATFORM = "linux/amd64"  # the task images pin wheels that have no arm64 build


def docker(*args: str) -> str:
    done = subprocess.run(["docker", *args], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"docker {args[0]} failed: {done.stderr.strip()[-800:]}")
    return done.stdout.strip()


def start(task: Path) -> tuple[str, str]:
    """Build the task image (cached after the first time), run it, and wait for the MCP proxy."""
    tag = f"desk/{task.parent.name}-{task.name}".lower()
    docker("build", "--platform", PLATFORM, "-q", "-t", tag, str(task / "environment"))
    env = tomllib.loads((task / "task.toml").read_text()).get("environment", {}).get("env", {})
    flags = [arg for key, value in env.items() for arg in ("-e", f"{key}={value}")]
    cid = docker("run", "-d", "--platform", PLATFORM, "-p", "127.0.0.1::8000", *flags, tag,
                 "bash", "/app/scripts/start.sh", "--method", "http", "--port", "8000")
    port = docker("port", cid, "8000").splitlines()[0].rsplit(":", 1)[1]
    deadline = time.time() + 180
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2)
            return cid, f"http://127.0.0.1:{port}/mcp"
        except OSError:
            time.sleep(1)
    logs = subprocess.run(["docker", "logs", "--tail", "30", cid], capture_output=True, text=True).stderr
    stop(cid)
    raise RuntimeError(f"MCP proxy did not become healthy in 180s:\n{logs}")


def copy_out(cid: str, src: str, dest: Path) -> None:
    """Replace dest with a copy of a container directory."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    docker("cp", f"{cid}:{src}", str(dest))


def stop(cid: str) -> None:
    subprocess.run(["docker", "rm", "-f", cid], capture_output=True)


async def _session(url: str, work):
    async with streamable_http_client(url) as (read, write, *_):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await work(session)


def list_tools(url: str) -> list[dict]:
    async def work(session):
        return [{"name": t.name, "description": t.description or "", "schema": t.input_schema}
                for t in (await session.list_tools()).tools]
    return asyncio.run(_session(url, work))


def call_tool(url: str, name: str, args: dict) -> tuple[bool, str]:
    """(is_error, text) for one tool call. Each call opens its own MCP session; the state lives in files."""
    async def work(session):
        result = await session.call_tool(name, args)
        return result.is_error, "\n".join(getattr(part, "text", "") for part in result.content)
    return asyncio.run(_session(url, work))
