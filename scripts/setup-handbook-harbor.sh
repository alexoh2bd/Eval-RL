#!/usr/bin/env bash
# Install the pinned DAYJOB Harbor 0.22 env used by handbook actor jobs.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
DAYJOB="$ROOT/vendor/dayjob"
cd "$DAYJOB"
uv sync
# DAYJOB pins harbor==0.22.0 without the Daytona extra. Handbook jobs need it.
# daytona 2.x no longer exports AsyncSandbox from the package root, so pin the
# 0.231.1 SDK already used by this repo's Harbor 0.25 Daytona runs.
uv pip install 'daytona==0.231.1'
"$DAYJOB/.venv/bin/python" - <<'PY'
from harbor_agents import HarborInstalledAgent
from harbor.environments.daytona.environment import DaytonaEnvironment
print(HarborInstalledAgent.name(), DaytonaEnvironment.__name__)
PY
