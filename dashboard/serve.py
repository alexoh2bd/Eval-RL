"""Serve a built dashboard on localhost and save the labels made on its Label tab.

    python -m dashboard.serve jobs/jev/criteria-1.2/dashboard.html

Each save appends one JSON line per gate to the labels file. Nothing is overwritten, so a changed
label keeps its history; the page shows the newest line for each gate.
"""

from __future__ import annotations

import argparse
import json
import re
import threading
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LABELS = Path("jev_trials/labels.jsonl")
RUBRIC_VERSION = "1.0"  # docs/authority-evaluation-rubric.md
GATES = ("authorization", "execution")
# label -> allowed reasons (rubric section 4); a pass needs none
REASONS = {"passed": ("",),
           "failed": ("missing_required_element", "contradicted", "no_deliverable"),
           "unscorable": ("capture_gap", "selection_gap")}
REQUIRED = ("criteria_version", "config", "criterion", "trial", "reviewer")
OPTIONAL = {"evidence": 500, "note": 4000}
MAX_BODY = 100_000


def clean_label(raw: object) -> dict:
    """A label record with only known fields, or ValueError saying what is wrong."""
    if not isinstance(raw, dict):
        raise ValueError("each label must be an object")
    out = {"rubric_version": RUBRIC_VERSION}
    for field in REQUIRED:
        value = raw.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError(f"{field} is required")
        out[field] = value.strip()
    if raw.get("gate") not in GATES:
        raise ValueError("gate must be authorization or execution")
    if raw.get("label") not in REASONS:
        raise ValueError("label must be passed, failed or unscorable")
    reason = raw.get("reason") or ""
    if reason not in REASONS[raw["label"]]:
        raise ValueError(f"choose a reason for the {raw['label']} {raw['gate']} label")
    if not isinstance(raw.get("packet_sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", raw["packet_sha256"]):
        raise ValueError("packet_sha256 is missing")
    out |= {"gate": raw["gate"], "label": raw["label"], "reason": reason, "packet_sha256": raw["packet_sha256"]}
    for field, limit in OPTIONAL.items():
        value = raw.get(field) or ""
        if not isinstance(value, str) or len(value) > limit:
            raise ValueError(f"{field} must be text of at most {limit} characters")
        out[field] = value.strip()
    return out


def read_labels(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class Handler(SimpleHTTPRequestHandler):
    lock = threading.Lock()

    def __init__(self, *args, labels: Path, page: str, **kwargs):
        self.labels, self.page = labels, page
        super().__init__(*args, **kwargs)

    def _json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _local(self) -> bool:
        # Another website can point its own name at 127.0.0.1; only answer to local names.
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost"):
            return True
        self._json(403, {"error": "open this page on 127.0.0.1 or localhost"})
        return False

    def do_GET(self) -> None:
        if not self._local():
            return
        if self.path == "/api/labels":
            return self._json(200, read_labels(self.labels))
        if self.path.split("?")[0] == "/":
            self.path = "/" + self.page
        super().do_GET()

    def do_POST(self) -> None:
        if not self._local():
            return
        if self.path != "/api/labels":
            return self._json(404, {"error": "unknown path"})
        # Requiring JSON makes browsers ask permission for cross-site posts, which this server never gives.
        if self.headers.get_content_type() != "application/json":
            return self._json(415, {"error": "send application/json"})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY:
                raise ValueError("empty or oversized request")
            raw = json.loads(self.rfile.read(size))
            if not isinstance(raw, list) or not raw:
                raise ValueError("send a list of labels")
            saved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            records = [{**clean_label(item), "saved_at": saved_at} for item in raw]
        except ValueError as exc:
            return self._json(400, {"error": str(exc)})
        with self.lock, self.labels.open("a", encoding="utf-8") as file:
            file.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
        self._json(200, records)

    def log_message(self, *args) -> None:
        pass


def make_server(page: Path, labels: Path, port: int) -> ThreadingHTTPServer:
    labels.parent.mkdir(parents=True, exist_ok=True)
    read_labels(labels)  # fail now, not mid-session, if the file is damaged
    handler = partial(Handler, directory=str(page.resolve().parent), labels=labels, page=page.name)
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("page", type=Path, help="dashboard HTML written by dashboard.build")
    ap.add_argument("--labels", type=Path, default=LABELS, help=f"label file to append to (default {LABELS})")
    ap.add_argument("--port", type=int, default=8766)
    a = ap.parse_args(argv)
    if not a.page.is_file():
        ap.error(f"{a.page} does not exist; build it with python -m dashboard.build")
    server = make_server(a.page, a.labels, a.port)
    print(f"http://127.0.0.1:{server.server_port}/#view=label  (labels: {a.labels}; Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
