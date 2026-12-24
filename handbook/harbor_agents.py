"""Context: Harbor OpenHands wrapper for HANDBOOK.md v1.1 tasks.

HANDBOOK images have no CMD, expose company tools only through an MCP proxy on
port 8000, and expect the agent to run as `model`. Harbor's stock OpenHands SDK
agent does none of that, so this wrapper starts `/app/scripts/start.sh`, waits
for the proxy, installs the MCP-only runner, and executes as `model`.

Use via import_path (repo root on PYTHONPATH):

    agents:
      - import_path: handbook.harbor_agents:HandbookOpenHands
        model_name: openrouter/nvidia/nemotron-3.5-super-vl
        kwargs: {start_cmd: /app/scripts/start.sh, runner_user: model}
"""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import Any, override

from harbor.agents.installed.openhands_sdk import OpenHandsSDK
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

OWN_KWARGS = ("start_cmd", "start_timeout_sec", "runner_user")
START_LOG = "/tmp/handbook-start.log"
RUNNER_SOURCE = Path(__file__).with_name("openhands_sdk_runner.py")
# Poll each MCP URL until it answers with any HTTP status (a 4xx still means the server is up).
WAIT_FOR_URLS = """
import sys, time, urllib.error, urllib.request
deadline = time.monotonic() + float(sys.argv[1])
pending = sys.argv[2:]
while pending and time.monotonic() < deadline:
    for url in list(pending):
        try:
            urllib.request.urlopen(url, timeout=5)
            pending.remove(url)
        except urllib.error.HTTPError:
            pending.remove(url)
        except Exception:
            pass
    if pending:
        time.sleep(2)
sys.exit(1 if pending else 0)
"""


class HandbookOpenHands(OpenHandsSDK):
    """OpenHands SDK agent that boots HANDBOOK MCP services and runs as `model`."""

    @classmethod
    def parse_options(cls, kwargs=None, env=None):
        raw = {k: v for k, v in dict(kwargs or {}).items() if k not in OWN_KWARGS}
        return super().parse_options(raw, env)

    def __init__(self, logs_dir: Path, *args: Any, **kwargs: Any) -> None:
        own = {k: kwargs.pop(k) for k in OWN_KWARGS if k in kwargs}
        self.start_cmd = own.get("start_cmd", "bash /app/scripts/start.sh --method http --port 8000")
        self.start_timeout_sec = float(own.get("start_timeout_sec", 600))
        self.runner_user = str(own.get("runner_user", "model"))
        self._run_as_model = False
        # OpenHandsSDK.__init__ takes option kwargs first; logs_dir must stay a keyword.
        super().__init__(*args, logs_dir=logs_dir, **kwargs)

    @override
    async def setup(self, environment: BaseEnvironment) -> None:
        """Goals: Install OpenHands, swap in the MCP-only runner, and start the task proxy.

        Args:
            environment: Live Harbor sandbox for this trial.
        """
        await super().setup(environment)
        await environment.upload_file(RUNNER_SOURCE, "/installed-agent/run_agent.py")
        await environment.exec(
            "chmod +x /installed-agent/run_agent.py && "
            "chmod 755 /root /root/.local /root/.local/share 2>/dev/null || true; "
            "if [ -d /root/.local/share/uv ]; then chmod -R a+rX /root/.local/share/uv; fi; "
            "chmod -R a+rX /opt/openhands-sdk-venv /installed-agent && "
            "mkdir -p /logs/agent && chmod 777 /logs /logs/agent",
            user="root",
            timeout_sec=30,
        )
        await self._start_services(environment)

    async def _start_services(self, environment: BaseEnvironment) -> None:
        """Goals: Launch the HANDBOOK MCP proxy and wait until its URL answers.

        Args:
            environment: Live Harbor sandbox for this trial.

        Returns:
            None. Raises RuntimeError if the proxy never answers.
        """
        await environment.exec(
            f"setsid nohup sh -c {shlex.quote(self.start_cmd)} > {START_LOG} 2>&1 < /dev/null &",
            user="root",
            timeout_sec=60,
        )
        urls = [s.url for s in self.mcp_servers if getattr(s, "url", None)]
        if not urls:
            return
        res = await environment.exec(
            "python3 -c {} {} {}".format(
                shlex.quote(WAIT_FOR_URLS),
                self.start_timeout_sec,
                " ".join(shlex.quote(u) for u in urls),
            ),
            timeout_sec=self.start_timeout_sec + 60,
        )
        if res is None or res.return_code != 0:
            log = await environment.exec(f"tail -40 {START_LOG}", user="root", timeout_sec=30)
            raise RuntimeError(
                f"MCP services never answered at {urls}: {getattr(log, 'stdout', '') or ''}"
            )

    @override
    async def exec_as_agent(
        self,
        environment: BaseEnvironment,
        command: str,
        env: dict[str, str] | None = None,
        cwd: str | None = None,
        timeout_sec: int | None = None,
    ) -> Any:
        """Goals: Install as the sandbox default user, then run OpenHands as `model`.

        Args:
            environment: Live Harbor sandbox for this trial.
            command: Shell command to execute.
            env: Extra environment variables for the process.
            cwd: Working directory inside the sandbox.
            timeout_sec: Optional command timeout.

        Returns:
            The environment exec result.
        """
        user = self.runner_user if self._run_as_model else None
        return await self._exec(
            environment,
            command,
            user=user,
            env=env,
            cwd=cwd,
            timeout_sec=timeout_sec,
        )

    @override
    async def run(
        self, instruction: str, environment: BaseEnvironment, context: AgentContext
    ) -> None:
        """Goals: Confirm the MCP proxy is up, then run OpenHands as `model`.

        Args:
            instruction: Task instruction text.
            environment: Live Harbor sandbox for this trial.
            context: Harbor agent context populated after the run.
        """
        user = shlex.quote(self.runner_user)
        await environment.exec(
            f"chmod 777 /logs/agent /installed-agent && chown -R {user}:{user} /logs/agent /installed-agent",
            user="root",
            timeout_sec=30,
        )
        self._run_as_model = True
        try:
            await super().run(instruction, environment, context)
        finally:
            self._run_as_model = False
