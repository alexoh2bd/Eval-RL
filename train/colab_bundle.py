"""Run python -m train.colab_bundle to package just the Colab imports."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

FILES = (
    "__init__.py", "config.py", "configs/smoke.yaml",
    "algorithms/__init__.py", "algorithms/rloo.py", "algorithms/grpo.py", "algorithms/loss.py",
    "policy/__init__.py", "policy/notebook.py",
    "rollout/__init__.py", "rollout/trajectory.py", "rollout/mini.py",
)


def build_handbook():
    """Build the Vendors pilot with an explicit allowlist of office fixtures."""
    root = Path(__file__).resolve().parent
    path = root / "runs" / "handbook-support.zip"
    path.parent.mkdir(exist_ok=True)
    inputs = root.parent / "datasets/handbook-train/01-vendors/environment"
    files = [root / name for name in FILES if name not in ("configs/smoke.yaml", "rollout/mini.py")]
    files += [root / "configs/handbook.yaml", root / "handbook/environment/Dockerfile"]
    files += sorted((root / "handbook").glob("*.py"))
    files += [inputs / name for name in (
        "initial_workspace/Treasury_Operations.html",
        "initial_external_services/google_mail/inbox.json",
        "initial_external_services/jira/jira_state.json",
    )]
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as bundle:
        for source in files:
            bundle.write(source, source.relative_to(root.parent))
    return path


def build():
    root = Path(__file__).resolve().parent
    path = root / "runs" / "colab-support.zip"
    path.parent.mkdir(exist_ok=True)
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as bundle:
        for name in FILES:
            bundle.write(root / name, f"train/{name}")
    return path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--handbook", action="store_true")
    print(build_handbook() if parser.parse_args().handbook else build())
