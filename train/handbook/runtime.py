"""Run the same allowlisted tools locally and in disposable Harbor environments."""

import base64
import hashlib
import json
import shutil
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

from openpyxl import load_workbook

from train.handbook import tools
from train.rollout.trajectory import Trajectory, TrajectoryStatus

HERE = Path(__file__).resolve().parent


def state_hash(task):
    """Hash agent-visible inputs, ignoring workbook zip timestamps."""
    digest = hashlib.sha256()
    for path in [task / "actor/instructions.md", *sorted((task / "actor/initial_workspace").iterdir()),
                 *sorted((task / "private/initial_services").iterdir())]:
        digest.update(str(path.relative_to(task)).encode() + b"\0")
        if path.suffix == ".xlsx":
            book = load_workbook(path)
            data = {sheet.title: list(sheet.values) for sheet in book}
            contents = json.dumps(data, default=str).encode()
            book.close()
        else:
            contents = path.read_bytes()
        digest.update(hashlib.sha256(contents).digest())
    return digest.hexdigest()


@asynccontextmanager
async def local_trial(task, output):
    """For deterministic fixtures only. No shell commands or generated Python."""
    for name in ("workspace", "services"):
        shutil.copytree(inputs(task, name), output / name)

    async def act(action):
        return tools.respond(output, action)
    yield act


def harbor_environment(trial, session_id):
    from harbor.environments.daytona.environment import DaytonaEnvironment
    from harbor.models.task.config import EnvironmentConfig, NetworkPolicy, NetworkMode
    from harbor.models.trial.paths import TrialPaths

    return DaytonaEnvironment(
        environment_dir=HERE / "environment", environment_name="evallab-vendors",
        session_id=session_id, trial_paths=TrialPaths(trial_dir=trial),
        task_env_config=EnvironmentConfig(cpus=2, memory_mb=4096),
        network_policy=NetworkPolicy(network_mode=NetworkMode.NO_NETWORK),
        auto_stop_interval_mins=20,
    )


@asynccontextmanager
async def daytona_trial(task, output):
    """Upload only actor inputs and tools. Keep grading and credentials in Colab."""
    with tempfile.TemporaryDirectory() as temp:
        env = harbor_environment(Path(temp), output.parent.name)
        try:
            await env.start(force_build=False)
            await env.upload_file(HERE / "tools.py", "/pilot/tools.py")
            for name in ("workspace", "services"):
                await env.upload_dir(inputs(task, name), f"/pilot/{name}")

            async def act(action):
                payload = base64.b64encode(json.dumps(action).encode()).decode()
                reply = await env.exec(f"python /pilot/tools.py {payload}", timeout_sec=30)
                if reply.return_code:
                    raise RuntimeError(f"Tool process failed: {reply.stderr or reply.stdout}")
                return json.loads(reply.stdout)

            yield act
            for name in ("workspace", "services"):
                folder = output / name
                folder.mkdir(parents=True, exist_ok=True)
                # Fixed filenames, independent of untrusted model output.
                for f in (inputs(task, name)).iterdir():
                    await env.download_file(f"/pilot/{name}/{f.name}", folder / f.name)
        finally:
            await env.stop(delete=True)


async def rollout(slot, task, act, sample, *, max_turns, context_limit, timeout=3600):
    """One variable-length attempt. Preserve parse failures as observations."""
    messages = [{"role": "system", "content": tools.SYSTEM},
                {"role": "user", "content": (task / "actor/instructions.md").read_text()}]
    started = time.monotonic()
    steps, turns = [], []
    reason = "turn_limit"
    status = TrajectoryStatus.FAILED
    for i in range(max_turns):
        if time.monotonic() - started >= timeout:
            status, reason = TrajectoryStatus.TIMED_OUT, "timeout"
            break
        before = time.monotonic()
        try:
            turn, text = sample(messages, i, slot.turn_seed(i))
        except ValueError as exc:
            if not turns or "Prompt exceeds the configured budget" not in str(exc):
                raise
            reason = "context_limit"
            break
        if turn.turn_index != i or not turn.completion_length or turn.total_token_count > context_limit:
            raise ValueError("Invalid sampled turn or context overflow")
        turns.append(turn)
        steps.append({"text": text, "generation_seconds": time.monotonic() - before})
        messages.append({"role": "assistant", "content": text})
        try:
            action = json.loads(text)
        except (ValueError, RecursionError):
            action = None
        if turn.finish_reason == "length":
            observation = {"error": "Generation reached the token limit. Send a shorter JSON action."}
        elif action == {"tool": "finish"}:
            status, reason = TrajectoryStatus.COMPLETED, "finish"
            break
        elif not isinstance(action, dict):
            observation = {"error": "Return one JSON object with a tool name and arguments."}
        else:
            observation = await act(action)
        turn.tool_result = json.dumps(observation, ensure_ascii=False, separators=(",", ":"))
        messages.append({"role": "user", "content": "Tool result\n" + turn.tool_result})
    return Trajectory(
        rollout_id=slot.slot_id, task_id=slot.template_id, group_id=slot.group_id,
        policy_version=slot.policy_version, environment_seed=slot.environment_seed,
        sampling_seed=slot.sampling_seed, status=status, turns=turns,
        metadata={"initial_state_hash": slot.initial_state_hash, "verifier_version": slot.verifier_version,
                  "termination": reason, "steps": steps, "elapsed_seconds": time.monotonic() - started},
    )


def inputs(task, name):
    return task / ("actor/initial_workspace" if name == "workspace" else "private/initial_services")
