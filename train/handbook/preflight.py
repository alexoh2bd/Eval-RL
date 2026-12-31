"""Run Vendors acceptance fixtures without a policy, GPU, public tasks or cloud access."""

import asyncio
import json
import tempfile
from pathlib import Path

from train.handbook.reference import resolve
from train.handbook.runtime import local_trial, state_hash
from train.handbook.vendors import build_vendor_task, grade_vendor_task


async def check_vendors(root, seeds=(0, 42)):
    results = []
    for seed in seeds:
        decisions = {}
        for name in ("base", "scale", "complexity", "control"):
            path = root / str(seed) / name
            task = build_vendor_task(path / "task", "complexity" if name == "control" else name,
                                     seed, control=name == "control")
            out = path / "output"
            async with local_trial(task, out) as act:
                empty = grade_vendor_task(task, out / "workspace", out / "services")
                # Complexity has independent invoice atoms whose initial ledger
                # can already satisfy a check; require a clean, non-vetoed
                # baseline there and reserve the zero-credit invariant for the
                # original vendor-only variants.
                if (name in {"base", "scale"} and empty["passed"] != 0) or empty["veto"]:
                    raise ValueError(f"{name} seed {seed} has nonzero baseline")
                decisions[name] = await resolve(act, reverse=bool(seed % 2))
            report = grade_vendor_task(task, out / "workspace", out / "services")
            if report["veto"] or report["passed"] != report["eligible"]:
                raise ValueError(f"{name} seed {seed}: {report}")
            results.append({"seed": seed, "version": name, "initial_state_hash": state_hash(task),
                            "baseline": empty["passed"], "passed": report["passed"],
                            "eligible": report["eligible"], "veto": report["veto"]})
        if any(decisions["scale"][k] != v for k, v in decisions["base"].items()):
            raise ValueError("Scale changed matched decisions")
        if decisions["control"] != decisions["base"]:
            raise ValueError("Control unexpectedly changed Base decisions")
        if decisions["complexity"] != decisions["base"]:
            raise ValueError("AP/AR complexity changed vendor-account decisions")
    return results


async def preflight():
    with tempfile.TemporaryDirectory() as root:
        return await check_vendors(Path(root), (0, 41, 42))


if __name__ == "__main__":
    print(json.dumps(asyncio.run(preflight()), indent=2))
