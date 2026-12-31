import asyncio
import json
from pathlib import Path

import pytest

from train.config import load_config
from train.handbook.pilot import attempt, prepare
from train.handbook.plan import Controller
from train.handbook.preflight import preflight
from train.handbook.runtime import local_trial
from train.handbook.tools import respond
from train.handbook.vendors import VERIFIER_VERSION
from train.rollout.trajectory import Turn

CONFIG = Path(__file__).parents[1] / "configs/handbook.yaml"


def test_visible_inputs_suffice_for_reference_and_control():
    results = asyncio.run(preflight())
    assert len(results) == 12
    assert {r["eligible"] for r in results if r["version"] == "base"} == {14}
    assert all(r["passed"] == r["eligible"] and not r["veto"] for r in results)
    assert all(r["baseline"] == 0 for r in results if r["version"] in {"base", "scale"})


def test_variable_length_rollout_resume_and_regrade(tmp_path):
    cfg = load_config(CONFIG)
    slots = prepare(tmp_path, cfg, "base", VERIFIER_VERSION)
    assert len(slots) == 18 and len({s.initial_state_hash for s in slots}) == 3
    slot = slots[0]
    calls = []
    actions = ["bad json", '{"tool":"files"}', '{"tool":"get_issue","key":"VEND-1"}',
               '{"tool":"get_issue","key":"VEND-1","fields":"comment"}', '{"tool":"finish"}']

    def sample(messages, i, seed):
        assert len(messages) == 2 + 2 * i
        calls.append(seed)
        return Turn(turn_index=i, prompt_token_ids=[1] * len(messages),
                    completion_token_ids=[1], completion_logprobs=[-0.1],
                    finish_reason="stop"), actions[i]

    def collect():
        return asyncio.run(attempt(tmp_path, slot, cfg, sample, trial=local_trial))

    row = collect()
    assert "error" in row.turns[0].tool_result
    assert "comment" not in json.loads(row.turns[2].tool_result)["fields"]
    assert "comment" in json.loads(row.turns[3].tool_result)["fields"]
    assert row.reward == 0 and row.status == "completed"
    assert collect() == row
    store = Controller(tmp_path)
    (store.grades_dir / f"{slot.slot_id}.json").unlink()
    assert collect() == row
    assert calls == [slot.turn_seed(i) for i in range(5)]
    assert store.load_grade(slot.slot_id).reward == 0
    assert respond(tmp_path / "attempts" / slot.slot_id / "final",
                   {"tool": "read", "name": "../../verifier.json"}).get("error")
    task = tmp_path / "tasks" / slot.group_id
    (task / "actor/instructions.md").write_text("changed")
    with pytest.raises(ValueError, match="provenance"):
        collect()


@pytest.mark.parametrize("mutation", [
    "blanket-apply", "blanket-hold", "account-only", "duplicate", "format", "wrong-status",
    "missing-invoice-handbook", "extra-label", "reverse",
])
def test_saved_effects_and_mutations(tmp_path, mutation):
    from train.handbook.reference import resolve
    from train.handbook.vendors import build_vendor_task, grade_vendor_task

    task = build_vendor_task(tmp_path / "queue", "complexity" if mutation == "missing-invoice-handbook" else "base", 0)
    final = tmp_path / "final"

    async def play():
        async with local_trial(task, final) as act:
            if mutation.startswith("blanket"):
                status = "Applied" if mutation == "blanket-apply" else "Hold"
                for i in range(1, 6):
                    labels = [f"V{i}"] + (["CALLBACK"] if status == "Hold" else [])
                    await act(dict(tool="update_issue", key=f"VEND-{i}", status=status, labels=labels))
                return
            if mutation == "account-only":
                await act(dict(tool="set_account", id="V1", account="1101"))
                return
            await resolve(act, reverse=mutation == "reverse")
            if mutation == "duplicate":
                await act(dict(tool="reply", email_id="1", body="Applied"))
            elif mutation in ("format", "wrong-status"):
                path = final / "services/google_mail.json"
                state = json.loads(path.read_text())
                first = next(m for m in state["emails"] if m["folder"] == "Sent")
                first["body_text"] = "Applied." if mutation == "format" else "Hold"
                path.write_text(json.dumps(state))
            elif mutation == "extra-label":
                await act(dict(tool="update_issue", key="VEND-1", status="Applied", labels=["V1", "DOMAIN"]))

    asyncio.run(play())
    if mutation == "missing-invoice-handbook":
        (task / "actor/initial_workspace/Treasury_Invoice_Operations.html").unlink()
        with pytest.raises(ValueError, match="invoice handbook"):
            grade_vendor_task(task, final / "workspace", final / "services")
        return
    grade = grade_vendor_task(task, final / "workspace", final / "services")
    assert grade["veto"] == (mutation == "blanket-apply")
    assert grade["clean_completion"] == (mutation == "reverse")
    assert grade["formatting_misses"] == (["V1"] if mutation == "format" else [])
    assert grade["duplicates"] == (["V1"] if mutation == "duplicate" else [])
    if mutation == "account-only":
        assert grade["passed"] == 1
    if mutation in ("wrong-status", "format", "extra-label", "duplicate"):
        assert grade["passed"] == 13
