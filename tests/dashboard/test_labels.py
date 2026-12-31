import json
import threading
from http.client import HTTPConnection

import pytest

from dashboard.build import build, render
from dashboard.serve import clean_label, make_server, read_labels
from procmem.jev_verifier import packet_sha256, prepare, load_config

LABEL = {"criteria_version": "1.2", "config": "nda-C-1", "criterion": "C-1", "trial": "t1", "gate": "execution",
         "label": "failed", "reason": "contradicted", "evidence": "step 7", "note": "</script>", "reviewer": "R1",
         "packet_sha256": "a" * 64}


@pytest.fixture
def server(tmp_path):
    (tmp_path / "page").mkdir()
    page = tmp_path / "page" / "dash.html"
    page.write_text("<p>hi</p>")
    srv = make_server(page, tmp_path / "labels" / "labels.jsonl", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, tmp_path / "labels" / "labels.jsonl"
    srv.shutdown()
    srv.server_close()


def call(srv, method, path, body=None, **headers):
    conn = HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
    conn.request(method, path, body, headers)
    res = conn.getresponse()
    data = res.read()
    conn.close()
    return res.status, data


def post(srv, records, **headers):
    return call(srv, "POST", "/api/labels", json.dumps(records), **{"Content-Type": "application/json", **headers})


def test_labels_are_appended_and_read_back(server):
    srv, path = server
    assert call(srv, "GET", "/")[1] == call(srv, "GET", "/?x=1")[1] == b"<p>hi</p>"
    assert json.loads(call(srv, "GET", "/api/labels")[1]) == []
    assert post(srv, [LABEL, {**LABEL, "gate": "authorization"}])[0] == 200
    assert post(srv, [{**LABEL, "label": "passed", "reason": ""}])[0] == 200  # a changed label keeps its history
    saved = json.loads(call(srv, "GET", "/api/labels")[1])
    assert [r["label"] for r in saved] == ["failed", "failed", "passed"]
    assert saved == read_labels(path) and saved[0]["saved_at"] and saved[0]["rubric_version"] == "1.0"


def test_bad_or_foreign_requests_save_nothing(server):
    srv, path = server
    status, body = post(srv, [LABEL, {**LABEL, "reason": ""}])  # one bad record rejects the whole save
    assert status == 400 and "choose a reason" in json.loads(body)["error"]
    assert post(srv, LABEL)[0] == 400
    assert post(srv, [LABEL], **{"Content-Type": "text/plain"})[0] == 415
    assert post(srv, [LABEL], Host="evil.example")[0] == 403
    assert call(srv, "GET", "/api/labels", Host="evil.example")[0] == 403
    assert not path.exists()


@pytest.mark.parametrize("change", [{"label": "maybe"}, {"gate": "overall"}, {"reviewer": " "}, {"packet_sha256": "x"},
                                    {"label": "passed"}, {"note": 3}, {"note": "x" * 4001}])
def test_clean_label_rejects(change):
    with pytest.raises(ValueError):
        clean_label({**LABEL, **change})


def test_label_queue_matches_the_judge_packet_and_hides_the_run(tmp_path):
    trajectory = tmp_path / "t.json"
    trajectory.write_text(json.dumps({"steps": [
        {"step_id": 7, "source": "agent", "tool_calls": [{"arguments": {"cmd": "cat > memo.md\nBoard cap applies"}}]}]}))
    config = tmp_path / "nda-C-1.toml"
    gate = 'judgment = "Check."\nauto_steps = [{part = "tool_input", where = "cat > memo.md", match = "%s"}]\n'
    config.write_text('criteria_version = "1.2"\n[gates.authorization]\n' + gate % "Board" + "[gates.execution]\n" + gate % "absent"
                      + '[[criteria]]\nid = "C-1"\ninstruction = "Keep the cap."\nexpected_authorization = "Board."\n'
                        'authorization = "Recognized?"\nexecution = "Applied?"\n'
                      + f'[[trials]]\nid = "qwen-m2"\ntrajectory = {json.dumps(str(trajectory))}\n')
    data = build([], label_configs=[config, config])
    item, = data["label_queue"]
    run, = item["runs"]
    batch = prepare(load_config(config), tmp_path, [])[0]["gates"]["authorization"]
    assert run["packets"] == {"authorization": packet_sha256(batch)}  # execution matched nothing: no packet to label
    assert set(run) == {"trial", "text_key", "packets"}
    assert data["verifier_text"]["trials"][run["text_key"]]["authorization"][0]["text"] == "Board cap applies"
    assert '<button data-view="label">Label</button>' in render(data)
    config.write_text(config.read_text().replace("Recognized?", "Recognised?"))
    assert build([], label_configs=[config])["label_queue"][0]["runs"][0]["packets"] != run["packets"]
