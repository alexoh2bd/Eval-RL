#!/usr/bin/env bash
# Step 4. Stop billing for GPU compute after a run or an interrupted session.
# Take an explicit project, zone and instance name. Use gcloud to check status,
# stop only the named instance and report its final state. Leave disks intact.
# Check both running and already-stopped cases. Keep this usable independently
# of the training process so a crash cannot prevent manual shutdown.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

usage() {
  cat <<'EOF'
usage: stop_vm.sh [--config PATH] [--project PROJECT] [--zone ZONE] [--name VM_NAME]

Defaults come from train/configs/vm.yaml. CLI flags override those values.
EOF
}

REPO_ROOT="$(infra_repo_root)"
resolve_vm_settings "${REPO_ROOT}" "$@"

if ! STATUS="$(gcloud compute instances describe "${VM_NAME}" \
  --project="${PROJECT}" \
  --zone="${ZONE}" \
  --format="value(status)" 2>/dev/null)"; then
  echo "instance ${VM_NAME} was not found in ${ZONE}" >&2
  exit 1
fi

echo "instance ${VM_NAME} is ${STATUS}"
if [[ "${STATUS}" == "TERMINATED" || "${STATUS}" == "STOPPED" ]]; then
  echo "instance ${VM_NAME} is already stopped"
  print_vm_identity
  exit 0
fi

gcloud compute instances stop "${VM_NAME}" \
  --project="${PROJECT}" \
  --zone="${ZONE}"

gcloud compute instances describe "${VM_NAME}" \
  --project="${PROJECT}" \
  --zone="${ZONE}" \
  --format="value(status)"
print_vm_identity
