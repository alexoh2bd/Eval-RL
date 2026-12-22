"""scripts/cad_env.py and cad_families.py. Docker tests need the cad-grader image
(docker build -t cad-grader -f scripts/cad_grader.Dockerfile scripts) and skip without it."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import cad_env  # noqa: E402
import cad_families  # noqa: E402
import qwen_rollouts  # noqa: E402

has_image = subprocess.run(["docker", "image", "inspect", cad_env.IMAGE], capture_output=True).returncode == 0
docker = pytest.mark.skipif(not has_image, reason=f"needs Docker image {cad_env.IMAGE}")


def test_families_offline():
    cad_families.test()


@pytest.fixture(scope="module")
def plate(tmp_path_factory):
    d = cad_families.write_task(tmp_path_factory.mktemp("tasks"), "plate", 7, "create", 0)
    cad_families.build_references(d)
    return d


@docker
def test_episode_scores_gold_and_records_diagnostics(plate):
    gold = (plate / "solution/answer.py").read_text()
    replies = iter([{"tool_calls": [{"id": "1", "type": "function", "function": {
                        "name": "run_script", "arguments": json.dumps({"code": gold})}}]},
                    {"content": "Done."}])
    cad_env.TASK_DIRS[:] = [str(plate)]
    rec = qwen_rollouts.episode(cad_env.task(0), 0, lambda m: {"choices": [{"message": next(replies)}]},
                                env_name="cad")
    assert rec["reward"] == 1.0 and rec["stop"] == "no_tool_call" and rec["tool_calls"] == 1
    assert rec["script_ran"] and rec["grader"]["details"]["combined"] == 1.0
    assert "reference" not in json.dumps(rec["messages"][2])  # tool output names only /app files


@docker
def test_failed_last_run_grades_as_failed(plate):
    env = cad_env.CadEnv()
    env.reset(str(plate))
    env.run_script((plate / "solution/answer.py").read_text())
    out = env.run_script("raise SystemExit(3)")
    assert "exit code 3" in out and "answer.FCStd" not in out
    assert env.get_reward() == 0.0


@docker
def test_runs_are_capped():
    env = cad_env.CadEnv()
    env.reset("unused")
    for _ in range(cad_env.MAX_RUNS):
        env.run_script("pass")
    assert env.closed and env.run_script("pass") == "No runs left."


@docker
def test_sandbox_kills_hangs_and_blocks_network_and_references(plate):
    with tempfile.TemporaryDirectory() as w:
        r = cad_env.run_script("import time; time.sleep(30)", w, timeout=3)
        assert r["returncode"] != 0
        probe = ("import os, socket\n"
                 "print('refs', [p for p in ('/opt/grader', '/tests', '/solution') if os.path.exists(p)])\n"
                 "try:\n    socket.create_connection(('1.1.1.1', 53), timeout=3); print('net open')\n"
                 "except OSError as e:\n    print('net blocked', e)\n")
        r = cad_env.run_script(probe, w)
        assert "refs []" in r["output"] and "net blocked" in r["output"], r["output"]


@docker
def test_gate_all_families(tmp_path):
    assert cad_families.gate(type("A", (), {"out": str(tmp_path / "gate"), "seed": 0, "workers": 6})())
