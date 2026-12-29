"""Step 4. Load VM defaults from train/configs/vm.yaml for the infra scripts.

The shell scripts call this helper, then apply CLI overrides. Keep credentials
outside the YAML file.
"""

from __future__ import annotations

import argparse
import shlex
import sys
from pathlib import Path

import yaml

REQUIRED_KEYS = (
    "project",
    "zone",
    "name",
    "machine_type",
    "boot_disk_size",
    "image_family",
    "image_project",
    "maintenance_policy",
    "scopes",
    "max_run_duration",
    "instance_termination_action",
    "model_name",
    "model_revision",
    "model_dir",
    "gcs_bucket",
    "experiment",
)

SHELL_NAMES = {
    "project": "PROJECT",
    "zone": "ZONE",
    "name": "VM_NAME",
    "machine_type": "MACHINE_TYPE",
    "boot_disk_size": "DISK_SIZE",
    "image_family": "IMAGE_FAMILY",
    "image_project": "IMAGE_PROJECT",
    "maintenance_policy": "MAINTENANCE_POLICY",
    "scopes": "SCOPES",
    "max_run_duration": "MAX_RUN_DURATION",
    "instance_termination_action": "INSTANCE_TERMINATION_ACTION",
    "model_name": "MODEL_NAME",
    "model_revision": "MODEL_REVISION",
    "model_dir": "MODEL_DIR",
    "gcs_bucket": "GCS_BUCKET",
    "experiment": "EXPERIMENT",
}


def load_vm_config(path: Path) -> dict[str, str]:
    """Read one VM YAML file and reject missing or unknown keys."""
    with path.open(encoding="utf-8") as source:
        raw = yaml.safe_load(source)
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must contain a mapping of VM settings")

    unknown = sorted(set(raw) - set(REQUIRED_KEYS))
    missing = [key for key in REQUIRED_KEYS if key not in raw]
    if unknown:
        raise ValueError(f"{path} has unknown keys: {', '.join(unknown)}")
    if missing:
        raise ValueError(f"{path} is missing keys: {', '.join(missing)}")

    config: dict[str, str] = {}
    for key in REQUIRED_KEYS:
        value = raw[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{path} key {key} must be a non-empty string")
        config[key] = value.strip()
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        config = load_vm_config(args.path)
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1

    for key, value in config.items():
        print(f"{SHELL_NAMES[key]}={shlex.quote(value)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
