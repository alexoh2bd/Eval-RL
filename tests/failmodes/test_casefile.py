from failmodes.casefile import bare_name, candidates, identifiers
from failmodes.casefile import test_source as source_of


def test_bare_name():
    assert bare_name("test_outputs.py::TestW::test_tow_within_limit") == "test_tow_within_limit"
    assert bare_name("test_state.py::test_x[qwen3]") == "test_x"
    assert bare_name("random_key_recovery:2") == "random_key_recovery"
    assert bare_name("run_id") == "run_id"


def test_test_source_prefix_fallbacks():
    idx = {"_artifact_contract": "A", "test_speed": "S"}
    assert source_of(idx, "artifact_contract") == "A"
    assert source_of(idx, "t.py::C::speed") == "S"
    assert source_of(idx, "nope") is None


def step(n, msg="", reasoning="", calls=(), stop=None):
    return {"step": n, "msg": msg, "reasoning": reasoning, "stop_reason": stop,
            "calls": [{"tool": "bash", "cmd": c, "out": "", "cat": cat} for cat, c in calls]}


def test_candidates_rules():
    steps = [step(1, calls=[("explore", "ls /app")]),
             step(2, reasoning="I'll go with rank instead of quantity_rank", calls=[("edit", "cat > /app/plan.py")]),
             step(3, calls=[("test", "python check.py")]),
             step(4, stop="max_tokens"),
             step(5, msg="Done."),
             step(6)]
    ids = identifiers(["def test_q():\n    assert plan.quantity_rank == 'priority_vector'\n"], ["test_q"])
    assert "quantity_rank" in ids
    pick = {steps[i]["step"]: why for i, why in candidates(steps, ids, {"plan.py"}).items()}
    assert pick[5] == ["final_message"]
    assert pick[4] == ["stop_reason:max_tokens"]
    assert pick[2][0].startswith("first_edit:plan.py") and any(w.startswith("decision_language") for w in pick[2])
    assert "last_check" in pick[3]
