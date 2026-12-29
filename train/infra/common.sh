# Shared GCP identity for train/infra create and stop.
# Defaults come from train/configs/vm.yaml. CLI flags override those values.

infra_repo_root() {
  cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd
}

load_vm_config() {
  local repo_root="$1"
  local config_path="$2"
  local assignment

  if [[ ! -f "${config_path}" ]]; then
    echo "VM config not found: ${config_path}" >&2
    exit 1
  fi

  while IFS= read -r assignment; do
    eval "${assignment}"
  done < <(
    uv run --project "${repo_root}/train" --locked python \
      "${repo_root}/train/infra/load_vm_config.py" "${config_path}"
  )
}

require_flag_value() {
  local flag="$1"
  local value="${2-}"
  if [[ -z "${value}" || "${value}" == --* ]]; then
    echo "missing value for ${flag}" >&2
    exit 1
  fi
}

parse_vm_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --config)
        require_flag_value "$1" "${2-}"
        CONFIG_PATH="$2"
        shift 2
        ;;
      --project)
        require_flag_value "$1" "${2-}"
        PROJECT="$2"
        shift 2
        ;;
      --zone)
        require_flag_value "$1" "${2-}"
        ZONE="$2"
        shift 2
        ;;
      --name)
        require_flag_value "$1" "${2-}"
        VM_NAME="$2"
        shift 2
        ;;
      --machine-type)
        require_flag_value "$1" "${2-}"
        MACHINE_TYPE="$2"
        shift 2
        ;;
      --disk-size)
        require_flag_value "$1" "${2-}"
        DISK_SIZE="$2"
        shift 2
        ;;
      --max-run-duration)
        require_flag_value "$1" "${2-}"
        MAX_RUN_DURATION="$2"
        shift 2
        ;;
      --model-dir)
        require_flag_value "$1" "${2-}"
        MODEL_DIR="$2"
        shift 2
        ;;
      --bucket)
        require_flag_value "$1" "${2-}"
        GCS_BUCKET="$2"
        shift 2
        ;;
      --experiment)
        require_flag_value "$1" "${2-}"
        EXPERIMENT="$2"
        shift 2
        ;;
      --dry-run)
        DRY_RUN=1
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "unknown argument: $1" >&2
        usage >&2
        exit 1
        ;;
    esac
  done
}

require_vm_identity() {
  local missing=()
  [[ -n "${PROJECT}" ]] || missing+=("project")
  [[ -n "${ZONE}" ]] || missing+=("zone")
  [[ -n "${VM_NAME}" ]] || missing+=("name")
  if [[ ${#missing[@]} -gt 0 ]]; then
    echo "missing ${missing[*]}: set train/configs/vm.yaml or pass --project --zone --name" >&2
    exit 1
  fi
  if [[ ! "${ZONE}" =~ ^[a-z]+-[a-z0-9]+-[a-z]$ ]]; then
    echo "zone must look like us-central1-a, got: ${ZONE}" >&2
    exit 1
  fi
  if [[ ! "${VM_NAME}" =~ ^[a-z]([-a-z0-9]{0,61}[a-z0-9])?$ ]]; then
    echo "VM name must be lowercase letters, digits and hyphens, got: ${VM_NAME}" >&2
    exit 1
  fi
}

print_vm_identity() {
  echo "VM_NAME=${VM_NAME}"
  echo "ZONE=${ZONE}"
  echo "PROJECT=${PROJECT}"
}

resolve_vm_settings() {
  local repo_root="$1"
  shift
  CONFIG_PATH="${repo_root}/train/configs/vm.yaml"

  # Read --config first so the chosen file is loaded before other overrides.
  local args=("$@")
  local i
  for ((i = 0; i < ${#args[@]}; i++)); do
    if [[ "${args[$i]}" == "--config" ]]; then
      require_flag_value "--config" "${args[$((i + 1))]-}"
      CONFIG_PATH="${args[$((i + 1))]}"
    fi
  done

  load_vm_config "${repo_root}" "${CONFIG_PATH}"
  DRY_RUN="${DRY_RUN:-0}"
  parse_vm_args "$@"
  require_vm_identity
}

resolve_infra_settings() {
  local repo_root="$1"
  shift
  CONFIG_PATH="${repo_root}/train/configs/vm.yaml"

  local args=("$@")
  local i
  for ((i = 0; i < ${#args[@]}; i++)); do
    if [[ "${args[$i]}" == "--config" ]]; then
      require_flag_value "--config" "${args[$((i + 1))]-}"
      CONFIG_PATH="${args[$((i + 1))]}"
    fi
  done

  load_vm_config "${repo_root}" "${CONFIG_PATH}"
  DRY_RUN="${DRY_RUN:-0}"
  parse_vm_args "$@"
}
