#!/usr/bin/env bash
# Step 4. Transfer one experiment between local runs/ and a GCS prefix.
# Use gcloud storage with explicit direction, bucket and experiment ID.
# Upload batch records and checkpoint files before their completion manifests.
# Exclude credentials and virtual environments. Never delete remote objects.
# Check a dry run and a round trip using a temporary test prefix.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

usage() {
  cat <<'EOF'
usage: sync.sh upload|download [--config PATH] [--bucket BUCKET]
                              [--experiment ID] [--dry-run]

Defaults come from train/configs/vm.yaml. CLI flags override those values.
EOF
}

is_manifest() {
  local path="$1"
  [[ "$(basename "${path}")" == *manifest* ]]
}

REPO_ROOT="$(infra_repo_root)"

if [[ "${1-}" == "-h" || "${1-}" == "--help" || $# -eq 0 ]]; then
  usage
  if [[ $# -eq 0 ]]; then
    exit 1
  fi
  exit 0
fi

DIRECTION="$1"
shift
if [[ "${DIRECTION}" != "upload" && "${DIRECTION}" != "download" ]]; then
  echo "direction must be upload or download" >&2
  usage >&2
  exit 1
fi

resolve_infra_settings "${REPO_ROOT}" "$@"

LOCAL_DIR="${REPO_ROOT}/train/runs/${EXPERIMENT}"
REMOTE_URI="gs://${GCS_BUCKET}/${EXPERIMENT}"
RSYNC_FLAGS=(--recursive)
EXCLUDE_FLAGS=(
  --exclude='.*\.env$'
  --exclude='.*\.venv/.*'
  --exclude='.*credentials.*'
  --exclude='.*\.pem$'
)

if [[ "${DRY_RUN}" == "1" ]]; then
  RSYNC_FLAGS+=(--dry-run)
fi

if [[ "${DIRECTION}" == "upload" ]]; then
  if [[ ! -d "${LOCAL_DIR}" ]]; then
    echo "local experiment directory not found: ${LOCAL_DIR}" >&2
    exit 1
  fi

  if ! gcloud storage buckets describe "gs://${GCS_BUCKET}" >/dev/null 2>&1; then
    if [[ "${DRY_RUN}" == "1" ]]; then
      echo "dry-run would create bucket gs://${GCS_BUCKET}"
    else
      echo "creating bucket gs://${GCS_BUCKET}"
      gcloud storage buckets create "gs://${GCS_BUCKET}" \
        --project="${PROJECT}" \
        --location="${ZONE%-*}" \
        --uniform-bucket-level-access
    fi
  fi

  echo "uploading batch records and checkpoints from ${LOCAL_DIR}"
  if [[ "${DRY_RUN}" == "1" ]] && ! gcloud storage buckets describe "gs://${GCS_BUCKET}" >/dev/null 2>&1; then
    echo "dry-run listing local files that would upload to ${REMOTE_URI}"
    find "${LOCAL_DIR}" -type f ! -name '*manifest*' ! -name '.env' ! -path '*/.venv/*' | sort
  else
    gcloud storage rsync "${LOCAL_DIR}" "${REMOTE_URI}" \
      "${RSYNC_FLAGS[@]}" \
      "${EXCLUDE_FLAGS[@]}" \
      --exclude='.*manifest.*'
  fi

  echo "uploading completion manifests"
  while IFS= read -r manifest; do
    relative="${manifest#${LOCAL_DIR}/}"
    if [[ "${DRY_RUN}" == "1" ]]; then
      echo "dry-run copy ${manifest} -> ${REMOTE_URI}/${relative}"
    else
      gcloud storage cp "${manifest}" "${REMOTE_URI}/${relative}"
    fi
  done < <(find "${LOCAL_DIR}" -type f -name '*manifest*' | sort)
else
  echo "downloading ${REMOTE_URI} to ${LOCAL_DIR}"
  mkdir -p "${LOCAL_DIR}"
  gcloud storage rsync "${REMOTE_URI}" "${LOCAL_DIR}" \
    "${RSYNC_FLAGS[@]}" \
    "${EXCLUDE_FLAGS[@]}"
fi
