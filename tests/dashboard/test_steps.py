"""Step intent classifier and rollout loading for the Steps view."""

from __future__ import annotations

import json

from dashboard.build import build
from dashboard.events import command_of
from dashboard.steps import category, load_rollout


def sh(cmd):
    return category("exec_command", {"cmd": cmd})


def test_command_of_claude_code_bash():
    assert command_of("Bash", {"command": "ls /app", "description": "list"}) == "ls /app"


def test_shell_categories():
    assert sh("rg -n foo src; sed -n '1,40p' a.py") == "explore"
    assert sh("apply_patch <<'PATCH'\n*** Begin Patch\n+x = 1 > 0\n*** End Patch\nPATCH") == "edit"
    assert sh("cat > /tmp/probe.py <<'EOF'\nprint(1)\nEOF") == "edit"
    # heredoc body is code, not shell: its '>' and 'cat' must not decide the category; it only reads
    assert sh("python3 - <<'PY'\nprint(1 > 0); cat = 2\nPY") == "explore"
    assert sh("PYTHONPATH=. python -m pytest -q tests/") == "test"
    assert sh("rg -n 'pytest' requirements.txt") == "explore"  # mentions pytest, does not run it
    assert sh("pip install --target /tmp/x numpy") == "setup"
    assert sh("curl -s https://docs.example.org/api") == "web"
    assert sh("curl -s http://app-backend:3001/health") == "run"  # in-sandbox service
    assert sh("for i in 1 2; do /tmp/check \"$i\"; done") == "run"


def test_inline_script_categories():
    # patterns taken from the production-planning / sglang / vf2 rollouts
    assert sh("cd /app/fast_networkx && python3 - <<'EOF'\np='classes.py'\ns=open(p).read()\n"
              "s=s.replace('a','b')\nopen(p,'w').write(s)\nEOF") == "edit"
    assert sh("cd /tmp/work && python3 -c \"\nimport json\nd = json.load(open('data.json'))\n"
              "print(len(d['rows']))\"") == "explore"
    assert sh("PYTHONPATH=/app python3 - <<'PY'\nimport networkx as nx, fast_networkx as f\n"
              "assert f.vf2pp_is_isomorphic(f.Graph(), f.Graph())\nPY") == "test"
    assert sh("python3 - <<'EOF'\nimport sqlite3\nc=sqlite3.connect('erp.db')\n"
              "c.execute(\"INSERT INTO t VALUES (1)\")\nEOF") == "edit"
    assert sh("python3 -c 'print(1 > 0)'") == "explore"
    assert sh("PYTHONPATH=/app/sglang/python python -c \"\nfrom sglang.srt.function_call.utils import f\nprint(f('x'))\"") == "probe"  # '>' inside -c is not a redirect
    assert sh("cd /tmp/w && python robust.py X; python - <<'EOF'\nprint(1)\nEOF") == "run"  # script run outranks a read


def test_tool_categories():
    assert category("write_stdin", {"session_id": 1, "chars": ""}) == "wait"
    assert category("Read", {"file_path": "/app/a.py"}) == "explore"
    assert category("Agent", {"prompt": "x"}) == "delegate"
    assert category("view", {"path": "/app"}) == "explore"  # copilot-cli


def _trial(tmp_path, steps, reward=0.0):
    d = tmp_path / "arm-a" / "task-x__abc"
    d.mkdir(parents=True)
    (d / "trajectory.json").write_text(json.dumps({"steps": steps}))
    (d / "trial.json").write_text(json.dumps({"verifier_result": {"rewards": {"reward": reward}}}))
    return d


def agent(sid, ctx, calls=(), msg="", results=()):
    return {"step_id": sid, "source": "agent", "message": msg, "metrics": {"prompt_tokens": ctx},
            "tool_calls": [{"tool_call_id": c, "function_name": "exec_command", "arguments": {"cmd": cmd}} for c, cmd in calls],
            "observation": {"results": [{"source_call_id": c, "content": r} for c, r in results]}}


def test_load_rollout_markers(tmp_path):
    d = _trial(tmp_path, [
        {"step_id": 1, "source": "user", "message": "Do the task."},
        agent(2, 10_000, [("a", "ls /app")], results=[("a", "Warning: truncated output (original token count: 9000)")]),
        agent(3, 200_000, [("b", "apply_patch <<'P'\nx\nP")]),
        agent(4, 15_000, [("c", "python3 run.py")]),  # prompt shrank sharply: compaction
        agent(5, 16_000, msg="**No valid plan could be posted.**"),
    ])
    r = load_rollout(d, "arm-a")
    assert [s["cat"] for s in r["steps"]] == ["explore", "edit", "run", "final"]
    assert r["n_compactions"] == 1 and r["steps"][2]["compacted"]
    assert r["n_truncated"] == 1 and r["steps"][0]["trunc"] == 9000
    assert r["final_claim"] == "blocked" and r["passed"] is False and not r["unverified_end"]
    assert r["seq"][0] == [0, 10_000, 2] and r["seq"][2][2] & 1
    assert load_rollout(d, "arm-a", detail=False)["steps"] is None


def test_empty_turns(tmp_path):
    capped = {**agent(3, 1100), "extra": {"stop_reason": "max_tokens"}}
    d = _trial(tmp_path, [agent(2, 1000), capped, agent(4, 1200, [("a", "ls")]),
                          agent(5, 1300, msg="Blocked: unable to finish."), agent(6, 1400)])
    r = load_rollout(d, "arm-a")
    assert [(s["step"], s["cat"]) for s in r["steps"]] == [(3, "message"), (4, "explore"), (5, "final")]
    assert r["steps"][0]["msg"] == "[empty turn: stop_reason=max_tokens]" and r["final_claim"] == "blocked"

def test_build_rollouts_only(tmp_path):
    _trial(tmp_path, [agent(2, 1000, msg="Done.")], reward=1.0)
    data = build([], rollout_dirs=[tmp_path / "arm-a"])
    assert data["episodes"] == [] and len(data["rollouts"]) == 1 and data["rollouts"][0]["passed"] is True


def test_build_writes_steps_for_non_embedded_arms(tmp_path):
    _trial(tmp_path, [agent(2, 1000, [("a", "ls /app")]), agent(3, 1200, msg="Done.")], reward=1.0)
    out = tmp_path / "dash-steps"
    data = build([], rollout_dirs=[tmp_path / "arm-a"], detail_arms={"other"}, steps_dir=out)
    r = data["rollouts"][0]
    assert r["steps"] is None and data["steps_dir"] == "dash-steps"
    assert [s["cat"] for s in json.loads((out / "arm-a" / f"{r['id']}.json").read_text())] == ["explore", "final"]


def test_gold_agreement_floor():
    """Hand-labeled steps from the production-planning / sglang / vf2 rollouts (dev: rules were tuned
    on it; holdout: labeled after tuning). Floors guard against regressions, not a quality claim."""
    from collections import Counter
    from pathlib import Path
    rows = json.loads((Path(__file__).parent / "fixtures" / "gold_steps.json").read_text())
    hits = Counter()
    for r in rows:
        hits[r["split"], category(r["tool"], {"cmd": r["cmd"]}, r["out"]) == r["gold"]] += 1
    rate = {s: hits[s, True] / (hits[s, True] + hits[s, False]) for s in ("dev", "holdout")}
    assert rate["dev"] >= 0.85 and rate["holdout"] >= 0.65, rate
