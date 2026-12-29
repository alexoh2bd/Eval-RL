#!/usr/bin/env bash
# Step 4. Plan a single Compute Engine A100 VM for inference and training.
# Inputs include project, zone, machine type, disk size and service account.
# Use gcloud to check quota and existing instances before provisioning.
# Return the VM name and zone for setup_gpu.sh and stop_vm.sh.
# Verify an automatic shutdown deadline is configured.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

usage() {
  cat <<'EOF'
usage: create_vm.sh [--config PATH] [--project PROJECT] [--zone ZONE] [--name VM_NAME]
                    [--machine-type TYPE] [--disk-size SIZE]
                    [--max-run-duration DURATION]

Defaults come from train/configs/vm.yaml. CLI flags override those values.
EOF
}

REPO_ROOT="$(infra_repo_root)"
resolve_vm_settings "${REPO_ROOT}" "$@"

REGION="${ZONE%-*}"
ACCELERATOR="nvidia-tesla-a100"
if [[ "${MACHINE_TYPE}" == a2-ultragpu-* ]]; then
  ACCELERATOR="nvidia-a100-80gb"
fi

echo "checking existing instance ${VM_NAME} in ${ZONE}"
if gcloud compute instances describe "${VM_NAME}" \
  --project="${PROJECT}" \
  --zone="${ZONE}" >/dev/null 2>&1; then
  echo "instance ${VM_NAME} already exists"
  gcloud compute instances describe "${VM_NAME}" \
    --project="${PROJECT}" \
    --zone="${ZONE}" \
    --format="value(status)"
  print_vm_identity
  exit 0
fi

echo "checking ${ACCELERATOR} in ${ZONE}"
if ! gcloud compute accelerator-types describe "${ACCELERATOR}" \
  --project="${PROJECT}" \
  --zone="${ZONE}" >/dev/null; then
  echo "${ACCELERATOR} is not available in ${ZONE}" >&2
  exit 1
fi

echo "checking A100 quota in ${REGION}"
gcloud compute regions describe "${REGION}" \
  --project="${PROJECT}" \
  --format="table(quotas.metric,quotas.limit,quotas.usage)" \
  | awk 'NR==1 || /NVIDIA_A100_GPUS|PREEMPTIBLE_NVIDIA_A100_GPUS/'

gcloud compute instances create "${VM_NAME}" \
  --project="${PROJECT}" \
  --zone="${ZONE}" \
  --machine-type="${MACHINE_TYPE}" \
  --maintenance-policy="${MAINTENANCE_POLICY}" \
  --boot-disk-size="${DISK_SIZE}" \
  --image-family="${IMAGE_FAMILY}" \
  --image-project="${IMAGE_PROJECT}" \
  --scopes="${SCOPES}" \
  --metadata=install-nvidia-driver=True \
  --max-run-duration="${MAX_RUN_DURATION}" \
  --instance-termination-action="${INSTANCE_TERMINATION_ACTION}"

print_vm_identity
