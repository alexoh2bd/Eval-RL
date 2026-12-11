#!/bin/bash
# datasets/agent-abstain -> Harbor tasks, using the community adapter linked from the upstream README.
# Run from the repo root: bash configs/abstain/generate.sh [adapter flags, e.g. --split smoke]
set -euo pipefail
commit=55a4fa501562287256a2915c5924e43b322fed48   # reviewed commit
src=datasets/.agentabstain-adapter
if [ ! -d "$src" ]; then
  git clone -q -b agentabstain-adapter https://github.com/PinkPig97/adapters "$src"
fi
git -C "$src" checkout -q "$commit"
PYTHONPATH="$src/src/agentabstain/src" .venv/bin/python -m agentabstain.main \
  --data-dir datasets/agent-abstain --output-dir datasets/agent-abstain-harbor --overwrite "$@"
