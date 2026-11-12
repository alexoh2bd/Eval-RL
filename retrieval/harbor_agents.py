"""Harbor agent wrappers that set up one retrieval arm per run.

Use via ``import_path`` (needs the repo root on PYTHONPATH):

    agents:
      - import_path: retrieval.harbor_agents:RetrievalClaudeCode
        kwargs: {arm: a1, corpus_dir: /abs/path/to/corpus}

Arms (one kwarg, ``arm``, selects the arm; everything else stays the same):

- ``a0``: nothing added.
- ``a1``: ``corpus_dir`` (host path) is uploaded read-only to ``corpus_target``
  (default ``/corpus``) during agent setup. Uses ``environment.upload_dir``,
  which works on Daytona (Harbor's ``environment.mounts`` do not: Daytona
  rewrites bind mounts to self-binds on the VM, so host data never arrives).
- ``a2``/``a3``: claude-code gets the server from the job's ``mcp_servers``
  (native MCP client). terminus-2 has no MCP client (Harbor only appends the
  server's URL to the prompt), so for ``a2`` it gets the ``search_corpus`` CLI
  installed in the sandbox, pointed at the host-side retrieval server
  (``retrieval_url`` + ``$RETRIEVAL_PROXY_TOKEN``).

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

from harbor.agents.installed.claude_code import ClaudeCode
from harbor.agents.terminus_2.terminus_2 import Terminus2
from harbor.environments.base import BaseEnvironment

ARMS = ("a0", "a1", "a2", "a3")
CLI_SOURCE = Path(__file__).with_name("search_corpus_cli.py")
REMOTE_TOOL_DIR = "/opt/retrieval"
# MCP server name per arm; claude-code exposes tools as mcp__<server>__<tool>.
RETRIEVAL_SERVERS = {"a2": "corpus-search", "a3": "nexus"}


class _RetrievalArm:
    """Mixin: parses the arm kwargs and does the sandbox-side setup."""

    _NATIVE_MCP = False

    def _init_arm(self, logs_dir: Path, kwargs: dict[str, Any]) -> None:
        arm = str(kwargs.pop("arm", "a0")).lower()
        if arm not in ARMS:
            raise ValueError(f"arm must be one of {ARMS}, got {arm!r}")
        self.arm = arm
        corpus_dir = kwargs.pop("corpus_dir", None)
        self.corpus_dir = Path(corpus_dir).expanduser().resolve() if corpus_dir else None
        self.corpus_target = str(kwargs.pop("corpus_target", "/corpus"))
        self.retrieval_url = kwargs.pop("retrieval_url", None) or os.environ.get("RETRIEVAL_URL")
        if arm == "a1" and (self.corpus_dir is None or not self.corpus_dir.is_dir()):
            raise ValueError(f"arm a1 needs corpus_dir pointing at a directory, got {corpus_dir!r}")
        if arm != "a1" and self.corpus_dir is not None:
            raise ValueError("corpus_dir is only allowed for arm a1 (other arms must not see the corpus)")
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
            target = shlex.quote(self.corpus_target)
            await environment.exec(f"rm -rf {target} && mkdir -p {target}", user="root", timeout_sec=60)
            await environment.upload_dir(self.corpus_dir, self.corpus_target)
            # read-only for everyone: the agent searches it, it must not edit it
            await environment.exec(f"chmod -R a+rX,a-w {target}", user="root", timeout_sec=300)
        if self.arm == "a2" and not self._NATIVE_MCP:
            await self._install_cli(environment)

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


class RetrievalClaudeCode(_RetrievalArm, ClaudeCode):
    """Harbor's claude-code plus one retrieval arm. Web tools are off by default."""

    _NATIVE_MCP = True

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        self._init_arm(logs_dir, kwargs)
        kwargs.setdefault("disable_web_search", True)
        super().__init__(logs_dir, *args, **kwargs)
        self._extra_env.setdefault("RETRIEVAL_TRIAL_ID", self.trial_tag)
        self._check_mcp()

    @staticmethod
    def name() -> str:
        return "retrieval-claude-code"

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._setup_arm(environment)


class RetrievalTerminus2(_RetrievalArm, Terminus2):
    """Harbor's terminus-2 plus one retrieval arm (a0, a1, a2 via the CLI shim)."""

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        self._init_arm(logs_dir, kwargs)
        if self.arm == "a3":
            raise ValueError("terminus-2 has no MCP client; run a3 (Nexus) with RetrievalClaudeCode")
        super().__init__(logs_dir, *args, **kwargs)
        self._check_mcp()

    @staticmethod
    def name() -> str:
        return "retrieval-terminus-2"

    async def setup(self, environment: BaseEnvironment) -> None:
        await super().setup(environment)
        await self._setup_arm(environment)
