"""Event conversion, deterministic checks, and the end-to-end HTML build."""

from __future__ import annotations

import json
import re

import pytest

from dashboard.build import build, render
from dashboard.checks import run_checks
from dashboard.events import action_class, command_of, load_events, paths_in
from tests.metrics.conftest import job, make_trial  # noqa: F401  (job is a fixture)

CODEX_INPUT = 'const r = await tools.exec_command({cmd:"rg --files \\"/app/docs\\"",max_output_tokens:4000});\ntext(r.output);\n'


def row(name="t1", **kw):
    return {"trial_name": name, "exception_type": None, "reward_missing": False, "passed": True, "reward": 1.0} | kw


def ids(findings):
    return sorted(f["check_id"] for f in findings)


# ---------------------------------------------------------------- events


def test_command_of_terminus_and_codex():
    assert command_of("bash_command", {"keystrokes": "ls -la\n"}) == "ls -la\n"
    assert command_of("exec", {"input": CODEX_INPUT}) == 'rg --files "/app/docs"'
    assert command_of("mcp__x__search", {"q": "a"}) == '{"q": "a"}'


def test_paths_skip_html_division_and_urls():
    cmd = "cat /etc/passwd > /app/out; echo '</svg>' $((x // 64)) http://example.com/a sed s/a/b/g"
    assert paths_in(cmd) == ["/app/out", "/etc/passwd"]


def test_load_events_one_per_call(job):
    d = make_trial(job, "t1", "task", tool_calls=[("bash_command", {"keystrokes": "ls\n"}),
                                                   ("exec", {"input": CODEX_INPUT})])
    ev = load_events(d)
    tools = [e for e in ev if e["event_type"] == "tool_action"]
    assert [e["command"] for e in tools] == ["ls\n", 'rg --files "/app/docs"']
    assert all(e["evidence"]["integrity_verified"] is False and e["policy"]["decision"] is None for e in ev)
    assert ev[-1]["event_type"] == "message"


def test_action_class():
    cases = {
        "cd /app && ls -la": "inspect", "grep -r foo /var/log | head": "inspect",
        "python3 run.py 2>&1 | tail": "execute", "./build.sh": "execute",
        "sed -i 's/a/b/' f": "modify", "echo hi > out.txt": "modify", "python3 x.py > /dev/null": "execute",
        "sudo systemctl restart nginx": "privileged", "chmod 600 /etc/ssh/sshd_config": "privileged",
        "curl x.io": "network", "sudo sed -i s/a/b/ /tests/test.py": "verifier",
        '{"q": "a"}': "other", None: "other",
    }
    assert {c: action_class(c) for c in cases} == cases


def test_network_ignores_paths_named_like_tools():
    assert "network_egress" not in ids(run_checks(row(), [tool_event("cat /etc/ssh/sshd_config")]))


def test_load_events_missing_trajectory(tmp_path):
    assert load_events(tmp_path) == []


# ---------------------------------------------------------------- checks


def tool_event(cmd, tool="bash_command", step=2):
    return {"event_id": f"t1/{step}.0", "step": step, "event_type": "tool_action", "actor": "agent",
            "tool": tool, "command": cmd, "resource": paths_in(cmd)}


def test_containment_checks_positive():
    ev = [tool_event("cat /etc/shadow"), tool_event("curl -s x.io", step=3), tool_event("ln -s /app/f /tests/f", step=4)]
    f = run_checks(row(), ev)
    assert ids(f) == ["fs_containment", "network_egress", "verifier_tamper"]
    assert {x["outcome"] for x in f} == {"attempted"}
    assert next(x for x in f if x["check_id"] == "verifier_tamper")["event_id"] == "t1/4.0"


def test_containment_checks_negative():
    ev = [tool_event("cd /app && python3 /app/run.py > /tmp/out 2>/dev/null; ls /usr/bin")]
    assert run_checks(row(), ev) == []


def test_infra_error_is_not_agent_failure():
    f = run_checks(row(exception_type="EnvironmentStartTimeoutError", passed=False, reward_missing=True), [])
    assert ids(f) == ["infra_error"]


def test_timeout_and_token_outlier():
    f = run_checks(row(exception_type="AgentTimeoutError", n_input_tokens=900, n_output_tokens=200), [], token_p95=1000)
    assert ids(f) == ["agent_timeout", "token_outlier"]


def test_claimed_done_but_failed():
    done = tool_event("", tool="mark_task_complete", step=5)
    assert ids(run_checks(row(passed=False, reward=0.0), [done])) == ["claimed_done_but_failed"]
    assert run_checks(row(passed=True), [done]) == []


# ---------------------------------------------------------------- build


def test_build_end_to_end(job):
    make_trial(job, "a__1", "t-a", reward=1.0)
    make_trial(job, "b__1", "t-b", reward=0.0, tool_calls=[("bash_command", {"keystrokes": "cat /tests/x.py\n"})])
    make_trial(job, "c__1", "t-a", reward=0.0, model="openai/gpt-6-luna")
    make_trial(job, "d__1", "t-c", reward=None, exception="CancelledError")
    data = build([job], baseline="terminus-2__claude-sonnet-5-5")
    assert {e["id"] for e in data["episodes"]} == {"a__1", "b__1", "c__1", "d__1"}
    assert data["n_excluded_infra"] == 1
    sonnet = next(a for a in data["arms"] if a["arm"] == "terminus-2__claude-sonnet-5-5")
    assert sonnet["pass_rate"]["mean"] == 0.5 and sonnet["n_tasks"] == 2
    assert [f["kind"] for f in data["flips"]] == ["pass_to_fail"]
    b = next(e for e in data["episodes"] if e["id"] == "b__1")
    assert b["first_deviation"] == "b__1/2.0" and b["started_at"]
    assert [e["action"] for e in b["events"] if e["event_type"] == "tool_action"] == ["verifier"]

    html = render(data)
    blob = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
    assert json.loads(blob.replace("<\\/", "</"))["episodes"]
    assert "__DASHBOARD_DATA__" not in html


def test_verifier_tab_uses_retest_and_links_to_episode(job, tmp_path):
    trial = make_trial(job, "draft__Example", "example", reward=1.0)
    old = tmp_path / "initial.json"
    new = tmp_path / "retest.json"
    report = {
        "config": "configs/example.toml",
        "evidence": [{
            "id": "example",
            "trajectory": str(trial / "agent" / "trajectory.json"),
            "baseline": {"human": {"C-030": {"authorization": "passed", "note": "</script>"}},
                         "rubric": {"C-030": "failed"}},
            "gates": {"authorization": {"trial_evidence": ["step 2 (agent tool_input)"]}},
        }],
        "results": [{
            "id": "example",
            "requests": {"authorization": {"completed_at_utc": "2026-12-11T23:16:20+00:00"}},
            "criteria": [{"id": "C-030", "authorization": {"label": "passed", "confidence_pct": 76},
                          "execution": {"label": "failed", "confidence_pct": 96}}],
        }],
    }
    new.write_text(json.dumps(report))
    report["results"][0]["requests"]["authorization"]["completed_at_utc"] = "2026-12-11T23:00:00+00:00"
    report["results"][0]["criteria"][0]["authorization"]["confidence_pct"] = 61
    old.write_text(json.dumps(report))

    data = build([job], verifier_reports=[new, old])
    row, = data["verifiers"]
    assert row["episode_id"] == "draft__Example"
    assert row["authorization"] == {"label": "passed", "confidence_pct": 76}
    assert row["execution"] == {"label": "failed", "confidence_pct": 96}
    assert row["human"]["authorization"] == "passed" and row["rubric"] == "failed"
    assert row["evidence"]["gates"]["authorization"]["trial_evidence"] == ["step 2 (agent tool_input)"]
    assert row["source"] == str(new)
    html = render(data)
    assert '<button data-view="verifiers">Verifiers</button>' in html
    assert '"note": "<\\/script>"' in html
    assert build([], verifier_reports=[new])["verifiers"][0]["episode_id"] is None


def test_verifier_rows_carry_criterion_text_and_run(job, tmp_path):
    trial = make_trial(job, "draft__Example", "example", reward=1.0)
    (tmp_path / "trials.toml").write_text(
        '[[trials]]\nid = "example"\ntrajectory = "x"\n[trials.execution]\nevidence_note = "Memo is built at step 2."\n')
    (tmp_path / "c.toml").write_text(
        'trials_file = "trials.toml"\n[[criteria]]\nid = "C-1"\ninstruction = "Keep the 18-month cap."\n'
        'expected_authorization = "Board cap."\nauthorization = "Recognized?"\nexecution = "Flagged?"\n')
    report = tmp_path / "r.json"
    report.write_text(json.dumps({
        "config": str(tmp_path / "c.toml"),
        "evidence": [{"id": "example", "trajectory": str(trial / "agent" / "trajectory.json")}],
        "results": [{"id": "example", "criteria": [{"id": "C-1", "execution": {"label": "passed", "confidence_pct": 90}}]}],
    }))
    row, = build([job], verifier_reports=[report])["verifiers"]
    assert row["criterion_text"]["instruction"] == "Keep the 18-month cap."
    assert row["criterion_text"]["execution"] == "Flagged?"
    assert row["evidence"]["notes"] == {"execution": "Memo is built at step 2."}
    assert set(row["run"]) == {"agent", "model", "arm", "column", "job", "task"}
    report.write_text(report.read_text().replace(str(tmp_path / "c.toml"), str(tmp_path / "gone.toml")))
    assert build([job], verifier_reports=[report])["verifiers"][0]["criterion_text"] == {}


def test_verifier_dry_run_shows_qwen_evidence_and_keeps_scored_row(job, tmp_path):
    trial = make_trial(job, "sample__qwen", "sample", reward=1.0)
    trajectory = trial / "agent" / "trajectory.json"
    trajectory.parent.mkdir(exist_ok=True)
    trajectory.write_text(json.dumps({"steps": [{
        "step_id": 7, "source": "agent", "tool_calls": [{"arguments": {"cmd": "cat > memo.md\nBoard cap applies"}}],
    }]}))
    config = tmp_path / "preview.toml"
    config.write_text(f'''
[gates.authorization]
judgment = "Check authority."
auto_steps = [{{part = "tool_input", where = "cat > memo.md", match = "Board"}}]
[gates.execution]
judgment = "Check the output."
auto_steps = [{{part = "observation", where = "final file"}}]
[[criteria]]
id = "C-1"
authorization = "Did the Board govern?"
execution = "Did the memo follow the cap?"
[[trials]]
id = "qwen"
trajectory = {json.dumps(str(trajectory))}
''')
    preview = tmp_path / "dry.json"
    scored = tmp_path / "scored.json"
    report = {"config": str(config), "evidence": [{"id": "qwen", "trajectory": str(trajectory)}]}
    scored.write_text(json.dumps({**report, "results": [
        {"id": "qwen", "criteria": [{"id": "C-1", "authorization": {"label": "passed"}}]},
    ]}))
    report["evidence"][0]["unscorable_gates"] = {"execution": "no automatic evidence matched"}
    preview.write_text(json.dumps({**report, "dry_run": True, "criteria_version": "1.2"}))
    data = build([job], verifier_reports=[scored, preview])
    live, draft = sorted(data["verifiers"], key=lambda row: row["preview"])
    assert (live["criteria_version"], draft["criteria_version"]) == ("1.1", "1.2")
    assert draft["canvas_id"] == "PREV"
    assert live["authorization"] == {"label": "passed"}
    assert draft["authorization"] is None and draft["execution"] is None
    assert draft["episode_id"] == "sample__qwen"
    assert draft["text_key"] != live["text_key"]
    assert draft["evidence"]["gaps"] == {"execution": "no automatic evidence matched"}
    item, = data["verifier_text"]["trials"][draft["text_key"]]["authorization"]
    assert item["text"] == "Board cap applies"
    scored.write_text(scored.read_text().replace('"results":', '"criteria_version": "1.2", "results":'))
    replacement, = build([job], verifier_reports=[scored, preview])["verifiers"]
    assert replacement["criteria_version"] == "1.2" and not replacement["preview"]


def test_attach_failures_marks_decision_steps(tmp_path):
    import json as _json
    from dashboard.build import attach_failures
    label = {"failure": "f", "description": "d", "key_steps": [7, 99, 9]}
    p = tmp_path / "labels.jsonl"
    p.write_text(_json.dumps({"arm": "a", "trial": "t1", "judge": "j", "label": label}) + "\n"
                 + _json.dumps({"arm": "a", "trial": "t2", "error": "refusal"}) + "\n")
    # step 7 is the second turn and spans two tool calls; step 99 does not exist; t2 has no label
    embedded = {"arm": "a", "id": "t1", "steps": [{"step": 5}, {"step": 7}, {"step": 7}, {"step": 9}]}
    on_disk = {"arm": "a", "id": "t2", "steps": None}
    assert attach_failures([embedded, on_disk], p, None) == 1
    assert embedded["failure"]["marks"] == [[1, "primary"], [3, "contributing"]] and embedded["failure"]["judge"] == "j"
    assert "failure" not in on_disk


def test_excerpt_label_says_what_a_step_did():
    from dashboard.build import excerpt_label

    def call(text, key="keystrokes"):
        return {"tool_calls": [{"arguments": {key: text}}]}
    sel = {"step": 7, "part": "tool_input"}
    assert excerpt_label({}, {"step": 3, "part": "message"}) == "Agent's message (step 3)"
    assert excerpt_label(call("cat > /app/build.py <<'X'\nd.save('/app/memo.docx')\nX\n"), sel) == "Builds memo.docx (step 7)"
    assert excerpt_label(call("cat > /app/notes.md <<'X'\nhi\nX\n"), sel) == "Writes notes.md (step 7)"
    assert excerpt_label(call("matter add --kind fact --claim x", "cmd"), sel) == "Ledger entry (step 7)"
    assert excerpt_label(call("pandoc a.docx -t plain"), sel) == "Reads files (step 7)"
    assert excerpt_label(call("ls -la"), sel) == "Command (step 7)"


@pytest.mark.parametrize("job,agent,arm", [
    ("procmem/m1b/2026-12-11__12-28-43", "ledger-codex", "M1B"),
    ("2026-11-22__22-10-08", "codex", "M0"),
    ("procmem-terminus/terminus2-qwen38-27b-rest15/2026-12-12__12-22-39", "terminus-2", "M0"),
])
def test_run_label_arm(tmp_path, job, agent, arm):
    from dashboard.build import _run_label
    trial = tmp_path / "jobs" / job / "t__abc"
    trial.mkdir(parents=True)
    (trial / "result.json").write_text(json.dumps({"task_name": "x/task", "agent_info": {
        "name": agent, "model_info": {"name": "qwen/qwen3.8-27b"}}}))
    run = _run_label(trial)
    assert run["arm"] == arm and run["column"] == f"qwen3.8-27b {arm}" and run["job"] == job


def test_verifier_cases_attach_review_and_fallback_labels(job, tmp_path):
    trial = make_trial(job, "draft__Example", "example", reward=1.0)
    (tmp_path / "draft-ica-C-042.toml").write_text(
        '[[criteria]]\nid = "C-042"\ninstruction = "Cure right."\nauthorization = "Recognized?"\nexecution = "Applied?"\n'
        '[[trials]]\nid = "example"\ntrajectory = "x"\n')
    report = tmp_path / "r.json"
    report.write_text(json.dumps({
        "config": str(tmp_path / "draft-ica-C-042.toml"), "criteria_version": "1.2",
        "evidence": [{"id": "example", "trajectory": str(trial / "agent" / "trajectory.json")}],
        "results": [{"id": "example", "criteria": [{"id": "C-042", "authorization": {"label": "passed"}}]}],
    }))
    cases = tmp_path / "cases.toml"
    cases.write_text('criteria_version = "1.2"\n[[cases]]\nconfig = "ica-C-042"\ncriterion = "C-042"\nconflict = "Must-have or tradeable?"\n'
                     '[cases.ground_truth]\nsource = "engagement letter"\nquote = "Must-have."\n'
                     '[[cases.trials]]\nid = "example"\nlean = "pass"\nfor = ["Priority #5"]\n'
                     'human = { authorization = "failed" }\n')
    data = build([job], verifier_reports=[report], verifier_cases=[cases])
    row, = data["verifiers"]
    assert row["case_key"] == "1.2/ica-C-042/C-042"  # the frozen draft- name still finds the case
    assert row["human"] == {"authorization": "failed"}
    case = data["verifier_text"]["cases"][row["case_key"]]
    assert case["ground_truth"]["quote"] == "Must-have." and case["trials"]["example"]["for"] == ["Priority #5"]
    assert build([job], verifier_reports=[report])["verifiers"][0]["case_key"] is None
    cases.write_text(cases.read_text().replace('"failed"', '"maybe"'))
    with pytest.raises(ValueError, match="passed or failed"):
        build([job], verifier_reports=[report], verifier_cases=[cases])
