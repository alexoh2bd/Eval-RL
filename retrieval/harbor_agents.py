"""Harbor agent wrappers that set up one retrieval arm per run.

Use via ``import_path`` (needs the repo root on PYTHONPATH):

    agents:
      - import_path: retrieval.harbor_agents:RetrievalCodex
        kwargs: {arm: a1, corpus_dir: datasets/frontiermemory/corpus}

The study uses two harnesses: Codex (runs inside the sandbox, native MCP client,
native memories) and terminus-2 (runs on the host, drives a tmux shell, no MCP
client). One kwarg, ``arm``, selects the arm; everything else stays the same.

- ``a0``: nothing added (floor).
- ``a1``: ``corpus_dir`` (host path) is uploaded read-only to ``corpus_target``
  (default ``/corpus``) during agent setup and searched with shell tools. Uses
  ``environment.upload_dir``, which works on Daytona (Harbor's
  ``environment.mounts`` do not: Daytona rewrites bind mounts to self-binds on
  the VM, so host data never arrives).
- ``a2``: embedding search. Codex gets the host-side server as an MCP server
  from the job's ``mcp_servers``. terminus-2 gets the ``search_corpus`` CLI
  installed in the sandbox, pointed at the same server (``retrieval_url`` +
  ``$RETRIEVAL_PROXY_TOKEN``).
- ``a3``: Pinecone Nexus over MCP. Codex only (terminus-2 cannot call MCP tools).
- ``a4``: a FrontierMemory memory folder (``memory_dir``, host path). Codex
  loads it natively as Codex memories (vendored ``MemoryCodex``); terminus-2 has
  no memory feature, so the folder is uploaded read-only to ``/memory`` and the
  arm prompt points at it.

Codex always runs with the ``memories`` feature on (also with no memory), as in
FrontierMemory, so the memory is the only difference between a0 and a4.

Every arm sets ``RETRIEVAL_TRIAL_ID`` (the trial dir name) in the agent env so MCP
configs can send it as the ``X-Retrieval-Trial`` header, which the server logs;
``metrics/`` joins tool-call logs to trials on it.

The arm's tool description for the prompt comes from the job's
``extra_instruction_paths`` (``retrieval/prompts/arm-*.md``), not from here, so
prompt text is controlled in one visible place.
"""

from __future__ import annotations

import json
import os
import shlex
import tempfile
import uuid
from pathlib import Path
from typing import Any

from harbor.agents.terminus_2.terminus_2 import Terminus2
from harbor.environments.base import BaseEnvironment

from retrieval.vendor.frontier_memory.codex import MemoryCodex
from retrieval.vendor.frontier_memory.memory import check_memory

ARMS = ("a0", "a1", "a2", "a3", "a4")
CLI_SOURCE = Path(__file__).with_name("search_corpus_cli.py")
REMOTE_TOOL_DIR = "/opt/retrieval"
REMOTE_MEMORY_DIR = "/memory"
# MCP server name per arm; tools appear in trajectories as mcp__<server>__<tool>.
RETRIEVAL_SERVERS = {"a2": "corpus-search", "a3": "nexus"}


class _RetrievalArm:
    """Mixin: parses the arm kwargs and does the sandbox-side setup."""

    _NATIVE_MCP = False
    _NATIVE_MEMORY = False
    _SUPPORTED_ARMS = ARMS
    _ARM_KWARGS = ("arm", "corpus_dir", "corpus_target", "retrieval_url", "memory_dir")

    @classmethod
    def parse_options(cls, kwargs=None, env=None):
        """Drop the study's own kwargs before Harbor validates the rest.

        ``harbor run`` preflights raw config kwargs through this before any
        ``__init__`` pops them; the base model forbids unknown keys.
        """
        raw = dict(kwargs or {})
        for key in cls._ARM_KWARGS:
            if key == "memory_dir" and cls._NATIVE_MEMORY:
                continue  # MemoryCodex declares memory_dir itself
            raw.pop(key, None)
        return super().parse_options(raw, env)

    def _init_arm(self, logs_dir: Path, kwargs: dict[str, Any]) -> None:
        arm = str(kwargs.pop("arm", "a0")).lower()
        if arm not in self._SUPPORTED_ARMS:
            raise ValueError(f"{type(self).__name__}: arm must be one of {self._SUPPORTED_ARMS}, got {arm!r}")
        self.arm = arm

        corpus_dir = kwargs.pop("corpus_dir", None)
        self.corpus_dir = Path(corpus_dir).expanduser().resolve() if corpus_dir else None
        self.corpus_target = str(kwargs.pop("corpus_target", "/corpus"))
        if arm == "a1" and (self.corpus_dir is None or not self.corpus_dir.is_dir()):
            raise ValueError(f"arm a1 needs corpus_dir pointing at a directory, got {corpus_dir!r}")
        if arm != "a1" and self.corpus_dir is not None:
            raise ValueError("corpus_dir is only allowed for arm a1 (other arms must not see the corpus)")

        # Codex consumes memory_dir itself (MemoryCodex option); terminus-2 gets an upload.
        memory_dir = kwargs.get("memory_dir") if self._NATIVE_MEMORY else kwargs.pop("memory_dir", None)
        if arm == "a4" and not memory_dir:
            raise ValueError("arm a4 needs memory_dir (a FrontierMemory memory folder)")
        if arm != "a4" and memory_dir:
            raise ValueError("memory_dir is only allowed for arm a4")
        self.memory_dir = Path(memory_dir).expanduser().resolve() if memory_dir else None
        if self.memory_dir is not None and not self._NATIVE_MEMORY:
            report = check_memory(self.memory_dir)
            if not report["ok"]:
                raise ValueError(f"invalid memory {self.memory_dir}: {report['errors']}")

        self.retrieval_url = kwargs.pop("retrieval_url", None) or os.environ.get("RETRIEVAL_URL")
        # Trial dir is logs_dir.parent (Harbor passes trial_paths.agent_dir).
        self.trial_tag = logs_dir.parent.name or uuid.uuid4().hex[:12]

    def _check_mcp(self) -> None:
        # Task MCP servers (e.g. FrontierMemory's ``world``/``company`` sidecars) are
        # merged into mcp_servers too; only the retrieval servers are arm-specific.
        names = {s.name for s in getattr(self, "mcp_servers", [])}
        ours = names & set(RETRIEVAL_SERVERS.values())
        expected = {RETRIEVAL_SERVERS[self.arm]} if self.arm in RETRIEVAL_SERVERS and self._NATIVE_MCP else set()
        if ours != expected:
            raise ValueError(f"arm {self.arm}: retrieval MCP servers {sorted(ours)} != expected {sorted(expected)}")

    async def _setup_arm(self, environment: BaseEnvironment) -> None:
        if self.arm == "a1":
            await self._upload_read_only(environment, self.corpus_dir, self.corpus_target)
        if self.arm == "a2" and not self._NATIVE_MCP:
            await self._install_cli(environment)
        if self.arm == "a4" and not self._NATIVE_MEMORY:
            await self._upload_read_only(environment, self.memory_dir, REMOTE_MEMORY_DIR)

    @staticmethod
    async def _upload_read_only(environment: BaseEnvironment, src: Path | None, target: str) -> None:
        assert src is not None
        quoted = shlex.quote(target)
        await environment.exec(f"rm -rf {quoted} && mkdir -p {quoted}", user="root", timeout_sec=60)
        await environment.upload_dir(src, target)
        # read-only for everyone: the agent reads it, it must not edit it
        await environment.exec(f"chmod -R a+rX,a-w {quoted}", user="root", timeout_sec=300)

    async def _install_cli(self, environment: BaseEnvironment) -> None:
        token = os.environ.get("RETRIEVAL_PROXY_TOKEN")
        if not self.retrieval_url or not token:
            raise ValueError("terminus-2 arm a2 needs retrieval_url (or $RETRIEVAL_URL) and $RETRIEVAL_PROXY_TOKEN")
        cfg = {"url": self.retrieval_url, "token": token, "trial_id": self.trial_tag}
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps(cfg))
            await environment.exec(f"mkdir -p {REMOTE_TOOL_DIR}", user="root", timeout_sec=30)
            await environment.upload_file(cfg_path, f"{REMOTE_TOOL_DIR}/config.json")
            await environment.upload_file(CLI_SOURCE, f"{REMOTE_TOOL_DIR}/search_corpus_cli.py")
        wrapper = (
            "#!/bin/sh\n"
            "command -v python3 >/dev/null 2>&1 || { echo 'search_corpus: python3 not found' >&2; exit 127; }\n"
            f'exec python3 {REMOTE_TOOL_DIR}/search_corpus_cli.py "$@"\n'
        )
        await environment.exec(
            f"printf %s {shlex.quote(wrapper)} > /usr/local/bin/search_corpus && "
            f"chmod 755 /usr/local/bin/search_corpus && chmod -R a+rX {REMOTE_TOOL_DIR}",
            user="root",
            timeout_sec=30,
        )
        probe = await environment.exec("command -v python3", timeout_sec=30)
        if probe.return_code != 0:
            raise RuntimeError("terminus-2 arm a2: task image has no python3 for the search_corpus CLI")


class RetrievalCodex(_RetrievalArm, MemoryCodex):
    """Codex (FrontierMemory's MemoryCodex: memories feature on, web search off) plus one retrieval arm."""

    _NATIVE_MCP = True
    _NATIVE_MEMORY = True

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        self._init_arm(logs_dir, kwargs)
        super().__init__(logs_dir, *args, **kwargs)
        # Must be set before mcp_header_env (a cached property) is first read.
        self._extra_env.setdefault("RETRIEVAL_TRIAL_ID", self.trial_tag)
        self._check_mcp()

    @staticmethod
    def name() -> str:
        return "retrieval-codex"

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._setup_arm(environment)


class RetrievalTerminus2(_RetrievalArm, Terminus2):
    """Harbor's terminus-2 plus one retrieval arm (a0, a1, a2 via the CLI shim, a4 via /memory)."""

    _SUPPORTED_ARMS = ("a0", "a1", "a2", "a4")

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        self._init_arm(logs_dir, kwargs)
        super().__init__(logs_dir, *args, **kwargs)
        self._check_mcp()

    @staticmethod
    def name() -> str:
        return "retrieval-terminus-2"

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._setup_arm(environment)
