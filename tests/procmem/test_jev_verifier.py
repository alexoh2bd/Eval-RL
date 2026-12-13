from types import SimpleNamespace

import pytest

from procmem.jev_verifier import assess, load_config, prepare, step_evidence


def test_line_selector_reads_legacy_observation_blocks():
    steps = {
        4: {
            "source": "agent",
            "observation": {
                "results": [{
                    "content": repr([
                        {"type": "input_text", "text": "first\nsecond"},
                        {"type": "input_text", "text": "third"},
                    ]),
                }],
            },
        },
    }
    location, text = step_evidence(steps, {"step": 4, "part": "observation", "lines": [2, 3]})
    assert location == "step 4 (agent observation) result 0:2-3"
    assert text == "second\nthird"


def test_baselines_stay_out_of_judge_inputs_and_usage_is_retained(tmp_path):
    (tmp_path / "trajectory.json").write_text(
        '{"steps":[{"step_id":1,"source":"agent","message":"draft text"}]}'
    )
    (tmp_path / "grades.json").write_text(
        '{"dimension":{"criteria":[{"id":"c","value":1}]}}'
    )
    config = {
        "gates": {"execution": {"judgment": "Check the draft."}},
        "criteria": [{
            "id": "c",
            "instruction": "Draft the note.",
            "expected_authorization": "In force.",
            "execution": "Was it drafted?",
        }],
        "trials": [{
            "id": "trial",
            "trajectory": "trajectory.json",
            "rubric_report": "grades.json",
            "human_labels": {"c": {"execution": "passed", "note": "private calibration note"}},
            "execution": {"steps": [{"step": 1, "part": "message"}]},
        }],
    }
    prepared = prepare(config, tmp_path, [])

    def ask(state, questions):
        assert "private calibration note" not in state
        assert "grades.json" not in state
        assert set(questions) == {"c"}
        return SimpleNamespace(
            model="fixture-model",
            answers={"c": SimpleNamespace(type="noul", noul=0.94)},
            usage=SimpleNamespace(input_tokens=25, output_tokens=3),
            raw_http_response=SimpleNamespace(
                request=SimpleNamespace(url=SimpleNamespace(host="api.typesafe.ai")),
                status_code=200,
                headers={"x-request-id": "fixture-request"},
            ),
        )

    result = assess(prepared, ask)[0]
    assert prepared[0]["baseline"]["rubric"] == {"c": "passed"}
    assert result["criteria"][0]["execution"]["agrees_with_human"] is True
    request = result["requests"]["execution"]
    assert (request["input_tokens"], request["output_tokens"]) == (25, 3)
    assert request["api_host"] == "api.typesafe.ai"
    assert request["http_status"] == 200
    assert request["request_id"] == "fixture-request"


def test_tool_input_reads_terminus_keystrokes():
    steps = {3: {"source": "agent", "tool_calls": [{"arguments": {"keystrokes": "cat > memo <<'X'\nbody\nX\n", "duration": 1}}]}}
    _, text = step_evidence(steps, {"step": 3, "part": "tool_input", "lines": [2, 2]})
    assert text == "body"


def test_load_config_reads_trials_file(tmp_path):
    (tmp_path / "trials.toml").write_text('[[trials]]\nid = "t1"\n')
    (tmp_path / "c.toml").write_text('trials_file = "trials.toml"\n')
    assert load_config(tmp_path / "c.toml")["trials"] == [{"id": "t1"}]
    (tmp_path / "c.toml").write_text('trials_file = "trials.toml"\n[[trials]]\nid = "t2"\n')
    with pytest.raises(ValueError, match="not both"):
        load_config(tmp_path / "c.toml")
