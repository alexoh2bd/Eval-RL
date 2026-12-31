#!/usr/bin/env bash
# Step 4. Prepare the rented VM for policy.server and trainer.update.
# Use nvidia-smi to verify the driver, then uv to install pinned, compatible
# serving and training environments. Cache the chosen Qwen revision on disk.
# Report versions and available GPU memory. Check one short generation and
# confirm a second setup run can reuse the environments and weights.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=common.sh
source "${SCRIPT_DIR}/common.sh"

usage() {
  cat <<'EOF'
usage: setup_gpu.sh [--config PATH] [--model-dir DIR] [--dry-run]

Defaults come from train/configs/vm.yaml. CLI flags override those values.
Run this on the GPU VM from a copy of the repository.
EOF
}

ensure_uv() {
  if command -v uv >/dev/null 2>&1; then
    return 0
  fi
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="${HOME}/.local/bin:${PATH}"
  command -v uv >/dev/null 2>&1
}

model_cache_ready() {
  local model_dir="$1"
  local shard
  [[ -f "${model_dir}/config.json" && -f "${model_dir}/tokenizer.json" ]] || return 1
  for shard in 1 2 3 4; do
    [[ -f "${model_dir}/model.safetensors-0000${shard}-of-00004.safetensors" ]] || return 1
  done
}

REPO_ROOT="$(infra_repo_root)"
cd "${REPO_ROOT}"

if [[ "${1-}" == "-h" || "${1-}" == "--help" ]]; then
  usage
  exit 0
fi

echo "checking NVIDIA driver"
nvidia-smi

ensure_uv
echo "syncing train environment from train/uv.lock"
uv sync --project train --locked --python 3.12

resolve_infra_settings "${REPO_ROOT}" "$@"

if [[ "${MODEL_DIR}" != /* ]]; then
  MODEL_DIR="${REPO_ROOT}/${MODEL_DIR}"
fi

echo "uv $(uv --version)"
uv run --project train --locked python -c 'import sys; print("python", sys.version.split()[0])'
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.free --format=csv

if model_cache_ready "${MODEL_DIR}"; then
  echo "reusing cached weights in ${MODEL_DIR}"
else
  echo "downloading ${MODEL_NAME} revision ${MODEL_REVISION}"
  download_args=(
    "${MODEL_NAME}"
    --revision "${MODEL_REVISION}"
    --local-dir "${MODEL_DIR}"
  )
  if [[ "${DRY_RUN}" == "1" ]]; then
    download_args+=(--dry-run)
  fi
  HF_XET_HIGH_PERFORMANCE=1 uv run --project train --locked hf download "${download_args[@]}"
fi

if [[ "${DRY_RUN}" == "1" ]]; then
  echo "dry run finished before generation check"
  exit 0
fi

if ! model_cache_ready "${MODEL_DIR}"; then
  echo "model cache is incomplete: ${MODEL_DIR}" >&2
  exit 1
fi

echo "checking one short generation if GPU libraries are installed"
if uv run --project train --locked python -c 'import torch, transformers' >/dev/null 2>&1; then
  MODEL_DIR="${MODEL_DIR}" uv run --project train --locked python - <<'PY'
import os
from transformers import AutoModelForCausalLM, AutoTokenizer

model_dir = os.environ["MODEL_DIR"]
tokenizer = AutoTokenizer.from_pretrained(model_dir, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    model_dir,
    torch_dtype="auto",
    device_map="auto",
    trust_remote_code=True,
)
prompt = tokenizer.apply_chat_template(
    [{"role": "user", "content": "Reply with the word ready."}],
    tokenize=False,
    add_generation_prompt=True,
)
inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
output = model.generate(**inputs, max_new_tokens=8)
print(tokenizer.decode(output[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True))
PY
else
  echo "weights and tokenizer are cached; GPU generation waits for torch and transformers"
fi

echo "setup complete"
echo "MODEL_DIR=${MODEL_DIR}"
