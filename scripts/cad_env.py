"""FreeCAD task environment for scripts/qwen_rollouts.py (rollouts and TRL training).

The model has one tool, run_script(code): write /app/answer.py and run it with
FreeCAD's Python in a container with no network and no access to references.
After the episode, the task's own cad-bench verifier (tests/test.sh) grades the
files from the last run in a second container. Reward is the verifier score only.

Needs Docker and the image from scripts/cad_grader.Dockerfile (env CAD_IMAGE, default cad-grader).
Task folders: datasets/cad-train/* (scripts/cad_families.py) or datasets/cad-bench/* (text tasks only).
"""
import json
import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

IMAGE = os.environ.get("CAD_IMAGE", "cad-grader")
MAX_RUNS = 3
OUTPUT_CHARS = 3000
TASK_DIRS = []  # set by qwen_rollouts.py --tasks-dir; task(i) indexes into it
TOOL_NOTE = ("\n\nYou act through the run_script tool: it saves your code as /app/answer.py and runs it with "
             f"FreeCAD's Python, returning the exit code, output and files in /app. You have {MAX_RUNS} runs. "
             "The files left by your last run are graded. Reply without a tool call when you are done.")


def text_tasks(root):
    """Task folders with a text-only spec (skips cad-bench image-to-CAD tasks)."""
    out = []
    for d in sorted(Path(root).iterdir()):
        spec = d / "tests/grader/spec.json"
        if spec.exists() and json.loads(spec.read_text()).get("mode") != "image_to_cad":
            out.append(str(d))
    return out


def task(i):
    d = Path(TASK_DIRS[i])
    return {"task_id": str(d), "prompt": [{"role": "user", "content": (d / "instruction.md").read_text() + TOOL_NOTE}]}


def docker_run(args, timeout):
    """docker run --rm with a hard wall-clock limit; returns (exit code, combined output)."""
    name = f"cad-{uuid.uuid4().hex[:12]}"
    cmd = ["docker", "run", "--rm", "--name", name, "--network", "none", "--memory", "3g", "--cpus", "1",
           "--pids-limit", "256", "-e", "HOME=/tmp", *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 30)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        return 124, f"{e.stdout or ''}{e.stderr or ''}\n[killed after {timeout} s]"


def run_script(code, workdir, timeout=60):
    """Run code as <workdir>/answer.py in the sandbox. Old outputs are removed first, so a failed run grades as failed."""
    work = Path(workdir).resolve()
    for f in work.glob("*.FCStd"):
        f.unlink()
    (work / "answer.py").write_text(code)
    rc, out = docker_run(["-v", f"{work}:/app", "-w", "/app", IMAGE,
                          "timeout", "-s", "KILL", str(timeout), "python", "/app/answer.py"], timeout)
    files = sorted(p.name for p in work.iterdir())
    return {"returncode": rc, "output": out, "files": files}


def grade(task_dir, workdir):
    """The task's own verifier, in a separate container. Returns reward and the validator's details."""
    d, work = Path(task_dir).resolve(), Path(workdir).resolve()
    with tempfile.TemporaryDirectory() as logs:
        app = Path(logs) / "app"  # a copy, so the verifier cannot touch the agent's files
        shutil.copytree(work, app, ignore=shutil.ignore_patterns("*.pyc", "__pycache__"))
        rc, out = docker_run(["-v", f"{d / 'tests'}:/tests:ro", "-v", f"{d / 'tests/grader'}:/opt/grader:ro",
                              "-v", f"{app}:/app", "-v", f"{logs}:/logs", IMAGE, "bash", "/tests/test.sh"], 600)
        reward_file = Path(logs) / "verifier/reward.json"
        if not reward_file.exists():  # verifier itself failed: an infrastructure error, not a zero reward
            return {"reward": None, "reason": f"verifier exit {rc}: {out[-1500:]}"}
        details = Path(logs) / "verifier/reward_details.json"
        details = json.loads(details.read_text()) if details.exists() else {}
        return {"reward": json.loads(reward_file.read_text())["reward"], "reason": details.get("reason", ""),
                "details": details}


class CadEnv:
    def reset(self, task_id, **kwargs) -> None:
        self.task_dir = str(task_id)
        self.work = tempfile.mkdtemp(prefix="cad-")
        self.runs = 0
        self.result = None
        self.closed = False
        self.ran_ok = False

    def run_script(self, code: str) -> str:
        """Save code as /app/answer.py and run it with FreeCAD's Python.

        Args:
            code: The complete Python source of answer.py.
        """
        if self.closed:
            return "No runs left."
        self.runs += 1
        self.closed = self.runs >= MAX_RUNS
        r = run_script(code, self.work)
        self.ran_ok = r["returncode"] == 0
        out = r["output"] if len(r["output"]) <= OUTPUT_CHARS else "...\n" + r["output"][-OUTPUT_CHARS:]
        return (f"exit code {r['returncode']}\nfiles in /app: {', '.join(r['files'])}\noutput:\n{out}"
                + ("\nNo runs left." if self.closed else ""))

    def get_reward(self) -> float:
        if self.result is None:
            self.result = grade(self.task_dir, self.work)
            shutil.rmtree(self.work, ignore_errors=True)
        if self.result["reward"] is None:
            raise RuntimeError(f"Verifier failed for {self.task_dir}: {self.result['reason']}")
        return float(self.result["reward"])


TOOLS = [{"type": "function", "function": {
    "name": "run_script", "description": "Save code as /app/answer.py and run it with FreeCAD's Python.",
    "parameters": {"type": "object", "properties": {"code": {"type": "string",
                   "description": "The complete Python source of answer.py."}},
                   "required": ["code"], "additionalProperties": False}}}]
