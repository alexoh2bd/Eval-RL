#!/bin/bash
# HANDBOOK grading: the rewardkit/OpenCode judge runner, applied to snapshots of the task's initial and
# final workspace and service state. The judge grades the evidence directory, never the live sandbox.
set -euo pipefail
export LITELLM_DROP_PARAMS=true

# Pinned: rewardkit 0.2.0 rewrote the agent-judge API (sync AgentCLI ->
# async AgentBackend), which rewardkit_opencode_agent.py targets at 0.1.x.
pip install --quiet 'harbor-rewardkit[all]==0.1.7'

# Run rewardkit against a copy of /tests (which may be mounted read-only).
WORK_DIR=$(mktemp -d)
cp -a /tests/. "$WORK_DIR/"

# Evidence: seeded and final workspace and service state.
EVIDENCE=$(mktemp -d /tmp/handbook-evidence.XXXXXX)
mkdir -p "$EVIDENCE/initial" "$EVIDENCE/final"
cp -a /initial_workspace "$EVIDENCE/initial/workspace"
cp -a /initial_data "$EVIDENCE/initial/services"
cp -a /workdir "$EVIDENCE/final/workspace"
cp -a /data "$EVIDENCE/final/services"
cd "$EVIDENCE"

# Retry transient judge-call failures (rewardkit itself only retries schema
# mismatches) and cap concurrency: individual-mode judging resends the full
# workspace per criterion, which can exceed per-minute input-token quotas.
# -P keeps the cwd off sys.path, so agent-created files like inspect.py
# can't shadow stdlib modules and crash the grader.
# RewardKit treats any tests subdirectory as a nested layout and then skips
# the root judge.toml. Keep QC helpers out of the discovery directory.
JUDGE_DIR=$(mktemp -d)
cp -a "$WORK_DIR"/judge.toml "$WORK_DIR"/prompt_template.md \
  "$WORK_DIR"/task_prompt.txt "$WORK_DIR"/rewardkit_opencode_agent.py "$JUDGE_DIR/"

python3 -P -c "
import os
import sys
import litellm
litellm.num_retries = 4
from rewardkit.__main__ import main
mcl = os.environ.get('REWARDKIT_MAX_CONCURRENT_LLM', '4')
sys.argv = ['rewardkit', sys.argv[1], '--workspace', sys.argv[2], '--max-concurrent-llm', mcl]
main()
" "$JUDGE_DIR" "$EVIDENCE"

# Shadow QC: write handbook-qc.json and leave the raw reward unchanged.
python3 -I "$WORK_DIR/handbook_qc.py" 02-purchasing-expired "$EVIDENCE" /logs/verifier
