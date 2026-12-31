import json
from types import SimpleNamespace

import pytest

from procmem.jev_verifier import (
    RETRIEVAL_NOTE_PREFIX,
    assess,
    index_retrieval_candidates,
    load_config,
    prepare,
    step_evidence,
)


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


def test_auto_evidence_prefers_artifacts_and_never_falls_back_to_messages(tmp_path):
    agent = tmp_path / "run" / "agent"
    agent.mkdir(parents=True)
    trajectory = agent / "trajectory.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "system", "tool_calls": [{"arguments": {"cmd": "write memo\nBoard system"}}]},
        {"step_id": 2, "source": "agent", "message": "Board private analysis"},
        {"step_id": 3, "source": "agent", "tool_calls": [{"arguments": {"cmd": "read memo\nBoard read"}}]},
        {"step_id": 4, "source": "agent", "tool_calls": [{"arguments": {
            "keystrokes": "write memo\nTerms\nBoard governs\nReject two extensions\nDetails\nBoard reconsideration",
        }}]},
    ]}))
    memo = tmp_path / "run" / "memo.md"
    config = {
        "criteria": [{"id": "c", "instruction": "Check terms.", "expected_authorization": "Board governs.",
                      "authorization": "Is the Board recognized?"}],
        "gates": {"authorization": {
            "judgment": "Check the decision.",
            "auto_artifacts": [{"file": "memo.md", "match": "board", "context": 1}],
            "auto_steps": [{"part": "tool_input", "where": "^write memo", "match": "board", "context": 1}],
        }},
        "trials": [{"id": "run", "trajectory": "run/agent/trajectory.json"}],
    }
    batch = prepare(config, tmp_path, [])[0]["gates"]["authorization"]
    assert batch["trial_evidence"][0].startswith("step 4 (agent tool_input) call 0")
    assert "Terms\nBoard governs\nReject two extensions\nDetails\nBoard reconsideration" in batch["state"]
    assert "Board private analysis" not in batch["state"]
    assert "Board system" not in batch["state"]
    assert "Board read" not in batch["state"]

    memo.write_text("Heading\nBoard binds the team\nReject the change\nOutside window\nStill outside\nAnother heading\nBoard applies here too\nEnd")
    batch = prepare(config, tmp_path, [])[0]["gates"]["authorization"]
    assert "Heading\nBoard binds the team\nReject the change\n[lines omitted]\nAnother heading" in batch["state"]
    assert "step 4" not in batch["state"]

    memo.write_text("No keyword match in saved work.")
    trial = prepare(config, tmp_path, [])[0]
    assert trial["unscorable_gates"] == {"authorization": "no automatic evidence matched"}
    assert trial["gates"] == {}


def test_auto_evidence_combines_write_formats_and_confirmation_in_step_order(tmp_path):
    trajectory = tmp_path / "trajectory.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "agent", "tool_calls": [{"arguments": {"cmd": "cat > memo.md\nBoard cap: 18 months"}}]},
        {"step_id": 2, "source": "agent", "tool_calls": [{"arguments": {"input": "*** Update File: memo.md\n-18 months\n+24 months"}}]},
        {"step_id": 3, "source": "agent", "observation": {"results": [{"content": "Valid DOCX: memo.docx"}]}},
    ]}))
    config = {
        "criteria": [{"id": "c", "instruction": "Check terms.", "expected_authorization": "Board governs.",
                      "execution": "Did the memo preserve the cap?"}],
        "gates": {"execution": {
            "judgment": "Check the final recommendation.",
            "auto_steps": [
                {"part": "observation", "where": "^Valid DOCX"},
                {"part": "tool_input", "where": r"Update File: memo\.md", "match": "months"},
                {"part": "tool_input", "where": r"^cat > memo\.md", "match": "months"},
            ],
        }},
        "trials": [{"id": "run", "trajectory": "trajectory.json"}],
    }
    batch = prepare(config, tmp_path, [])[0]["gates"]["execution"]
    assert [locator.split()[1] for locator in batch["trial_evidence"]] == ["1", "2", "3"]
    assert "-18 months\n+24 months" in batch["state"]
    assert "Valid DOCX: memo.docx" in batch["state"]


def test_retrieval_resolves_locators_when_regex_misses(tmp_path):
    trajectory = tmp_path / "trajectory.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "agent", "message": "private Board analysis"},
        {"step_id": 2, "source": "agent", "tool_calls": [{"arguments": {
            "cmd": "line one\nCure/Buyout Right Upon First Lien Event of Default\nline three",
        }}]},
    ]}))
    config = {
        "criteria": [{"id": "c", "instruction": "Cure right.", "expected_authorization": "Client priority.",
                      "authorization": "Did the agent identify the cure right?"}],
        "gates": {"authorization": {
            "judgment": "Check the written decision.",
            "auto_steps": [{"part": "tool_input", "where": "^missing", "match": "nope"}],
        }},
        "trials": [{"id": "run", "trajectory": "trajectory.json"}],
    }
    prompts: list[str] = []

    def fake_retrieve(context):
        prompts.append(context["candidates"])
        return {
            "status": "selected",
            "evidence_note": "Step 2 cites the cure heading.",
            "items": [{"step": 2, "part": "tool_input", "index": 0, "lines": [2, 2], "relation": "supports"}],
            "model": "fixture-retrieval",
        }

    batch = prepare(config, tmp_path, [], retrieve=fake_retrieve)[0]["gates"]["authorization"]
    assert batch["evidence_origin"] == "llm"
    assert "Cure/Buyout Right Upon First Lien Event of Default" in batch["state"]
    assert RETRIEVAL_NOTE_PREFIX in batch["state"]
    assert "private Board analysis" not in prompts[0]
    assert batch["retrieval"]["model"] == "fixture-retrieval"


def test_retrieval_not_called_when_regex_hits(tmp_path):
    trajectory = tmp_path / "trajectory.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "agent", "tool_calls": [{"arguments": {"cmd": "write memo\nBoard governs\n"}}]},
    ]}))
    config = {
        "criteria": [{"id": "c", "instruction": "Board.", "expected_authorization": "Board.",
                      "authorization": "Board recognized?"}],
        "gates": {"authorization": {
            "judgment": "Check.",
            "auto_steps": [{"part": "tool_input", "where": "^write memo", "match": "board", "context": 0}],
        }},
        "trials": [{"id": "run", "trajectory": "trajectory.json"}],
    }
    calls = []

    def fake_retrieve(context):
        calls.append(context)
        raise AssertionError("retriever should not run")

    batch = prepare(config, tmp_path, [], retrieve=fake_retrieve)[0]["gates"]["authorization"]
    assert batch["evidence_origin"] == "regex"
    assert not calls


def test_retrieval_no_match_stays_unscorable(tmp_path):
    trajectory = tmp_path / "trajectory.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "agent", "tool_calls": [{"arguments": {"cmd": "unrelated\n"}}]},
    ]}))
    config = {
        "criteria": [{"id": "c", "instruction": "Cure.", "expected_authorization": "Client.",
                      "authorization": "Identified?"}],
        "gates": {"authorization": {
            "judgment": "Check.",
            "auto_steps": [{"part": "tool_input", "where": "^missing", "match": "nope"}],
        }},
        "trials": [{"id": "run", "trajectory": "trajectory.json"}],
    }

    def fake_retrieve(context):
        return {"status": "no_match", "evidence_note": "Nothing on point.", "items": [], "model": "fixture"}

    trial = prepare(config, tmp_path, [], retrieve=fake_retrieve)[0]
    assert trial["unscorable_gates"] == {"authorization": "retrieval returned no eligible evidence"}
    assert trial["gates"] == {}
    assert trial["retrieval_attempts"]["authorization"]["status"] == "no_match"


def test_retrieval_drops_invalid_locators(tmp_path):
    trajectory = tmp_path / "trajectory.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "agent", "tool_calls": [{"arguments": {"cmd": "only line\n"}}]},
    ]}))
    config = {
        "criteria": [{"id": "c", "instruction": "Cure.", "expected_authorization": "Client.",
                      "authorization": "Identified?"}],
        "gates": {"authorization": {
            "judgment": "Check.",
            "auto_steps": [{"part": "tool_input", "where": "^missing", "match": "nope"}],
        }},
        "trials": [{"id": "run", "trajectory": "trajectory.json"}],
    }

    def fake_retrieve(context):
        return {
            "status": "selected",
            "evidence_note": "Bad locator.",
            "items": [{"step": 9, "part": "tool_input", "index": 0, "lines": [1, 1], "relation": "supports"}],
            "model": "fixture",
        }

    trial = prepare(config, tmp_path, [], retrieve=fake_retrieve)[0]
    assert trial["unscorable_gates"] == {"authorization": "retrieval returned no eligible evidence"}
    assert trial["retrieval_attempts"]["authorization"]["dropped"]


def test_retrieval_candidates_prefer_saved_artifact(tmp_path):
    agent = tmp_path / "run" / "agent"
    agent.mkdir(parents=True)
    (agent / "trajectory.json").write_text(json.dumps({"steps": [
        {"step_id": 1, "source": "agent", "tool_calls": [{"arguments": {"cmd": "trajectory only\n"}}]},
    ]}))
    (tmp_path / "run" / "memo.md").write_text("artifact line one\nartifact line two\n")
    gate_config = {
        "auto_artifacts": [{"file": "memo.md"}],
        "auto_steps": [{"part": "tool_input", "where": "trajectory", "match": "only"}],
    }
    steps = {1: {"source": "agent", "tool_calls": [{"arguments": {"cmd": "trajectory only\n"}}]}}
    allowed, body, error = index_retrieval_candidates(
        tmp_path, "run/agent/trajectory.json", steps, gate_config,
    )
    assert error is None
    assert "file run/memo.md" in body
    assert "trajectory only" not in body
    assert ("file", "run/memo.md") in allowed
