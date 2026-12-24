"""Context: Daytona environment for HANDBOOK.md runs on a restricted org tier.

This org's Daytona tier rejects sandbox-level network overrides. Harbor still
tries to apply the task allowlist at agent start, which raises
DaytonaBadRequestError. This subclass leaves the sandbox on Daytona's default
tier policy, which already allows OpenRouter and other essential model hosts.
"""

from __future__ import annotations

from typing import override

from harbor.environments.daytona.environment import DaytonaEnvironment
from harbor.models.task.config import NetworkPolicy


class HandbookDaytonaEnvironment(DaytonaEnvironment):
    """Daytona sandbox that keeps the org default network policy."""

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
