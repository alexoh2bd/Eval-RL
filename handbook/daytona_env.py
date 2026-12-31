"""Context: Daytona environment for HANDBOOK.md runs on a restricted org tier.

This org's Daytona tier rejects sandbox-level network overrides. Harbor still
tries to apply the task allowlist at agent start, which raises
DaytonaBadRequestError. This subclass leaves the sandbox on Daytona's default
tier policy, which already allows OpenRouter and other essential model hosts.
It also marks `/app/scripts/start.sh` executable and starts the handbook MCP
proxy with `setsid -f`. DAYJOB's `start.sh &` launch never returns on this
Daytona session exec path.
"""

from __future__ import annotations

from typing import override

from harbor.environments.daytona.environment import DaytonaEnvironment
from harbor.models.task.config import NetworkPolicy

# Detach the proxy from the Daytona session, then wait until /health answers.
_START_MCP = r"""
chmod +x /app/scripts/start.sh
if [ -x /app/scripts/start.sh ]; then
  if ! curl -fsS -o /dev/null --max-time 3 http://localhost:8000/health; then
    mkdir -p /logs/agent
    chmod 777 /logs /logs/agent || true
    setsid -f bash /app/scripts/start.sh --method http --port 8000 </dev/null >>/logs/agent/mcp-proxy.log 2>&1
  fi
  for _ in $(seq 1 90); do
    if curl -fsS -o /dev/null --max-time 3 http://localhost:8000/health; then
      exit 0
    fi
    sleep 2
  done
  echo "MCP proxy never became healthy" >&2
  tail -c 2000 /logs/agent/mcp-proxy.log >&2 || true
  exit 1
fi
"""


class HandbookDaytonaEnvironment(DaytonaEnvironment):
    """Daytona sandbox that keeps the org default network policy."""

    @override
    async def start(self, force_build: bool) -> None:
        """Start the sandbox, then boot the handbook MCP proxy when present.

        HarborInstalledAgent treats `/app/scripts/start.sh` as the MCP launcher
        only when the file is executable. The local handbook copies ship that
        script without the execute bit. Daytona session exec also waits forever
        on DAYJOB's `start.sh &` launch, so this environment starts the proxy
        with `setsid -f` before the agent setup runs.
        """
        await super().start(force_build)
        result = await self.exec(_START_MCP, user="root", timeout_sec=240)
        if result.return_code != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise RuntimeError(f"handbook MCP proxy failed to start: {detail}")

    @override
    async def _apply_network_policy(self, network_policy: NetworkPolicy) -> None:
        """Goals: Skip sandbox network updates that this Daytona tier rejects.

        Args:
            network_policy: Harbor phase policy that would normally be applied.
        """
        self.logger.warning(
            "Skipping Daytona network update to %s; this org tier cannot override "
            "sandbox network settings. Leaving the default tier policy in place.",
            network_policy.network_mode.value,
        )
