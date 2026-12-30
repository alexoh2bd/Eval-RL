"""Do a Handbook or Harvey task yourself, flag what is unclear, then compare your work with the rubric.

    uv run python -m desk.serve            # then open http://127.0.0.1:8770

Handbook tasks run in their own Docker image and every action is a real MCP tool call, so the saved
state is exactly what the grader reads. Harvey tasks need no container: you write the deliverable as
markdown and pandoc turns it into the .docx. Each session is saved under jobs/desk/ in the Harbor
trial layout, so `datasets/handbook-train/verify.py --trial <session>` grades it too.
"""

from __future__ import annotations

import argparse
import email
import email.policy
import hashlib
import json
import mimetypes
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import tomllib
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from openpyxl import load_workbook

from desk import container

REPO = Path(__file__).resolve().parent.parent
DATASETS = REPO / "datasets"
ROOTS = {"handbook-train": DATASETS / "handbook-train", "handbook-v1.1": DATASETS / "handbook-v1.1/tasks",
         "harvey-labs-16": DATASETS / "harvey-labs-16"}
JOBS = REPO / "jobs/desk"
PAGE = Path(__file__).with_name("desk.html")
SEEDS = {"google_mail": "inbox.json", "slack": "slack.json", "jira": "jira_state.json",
         "google_calendar": "calendar_data.json", "shopify": "shopify_data.json"}
ID_KEYS = ("email_id", "id", "key", "ts")
LABEL_KEYS = ("subject", "summary", "text", "name", "title")
NOISE = {"updated", "next_email_id"}  # bumped by every write; they hide the real change
MAX_BODY = 2_000_000


# ---------------------------------------------------------------- tasks

def list_tasks() -> dict[str, Path]:
    found = {}
    for root, base in ROOTS.items():
        for task in sorted(base.iterdir()) if base.is_dir() else []:
            if (task / "instruction.md").is_file() and (task / "task.toml").is_file():
                found[f"{root}/{task.name}"] = task
    return found


def task_kind(task: Path) -> str:
    return "harvey" if (task / "tests/deliverables.txt").is_file() else "handbook"


def rubric(task: Path) -> list[dict]:
    """Criteria in rubric order: {name, description, group}."""
    if task_kind(task) == "harvey":
        out = []
        for path in sorted(task.glob("tests/*/quality.toml")):
            for row in tomllib.loads(path.read_text()).get("criterion", []):
                out.append({"name": row.get("id") or row["name"], "description": row["description"],
                            "group": path.parent.name})
        return out
    text = (task / "tests/judge.toml").read_text()
    # build.py writes each criterion's legacy id and type in the comment line above its name
    notes = {name: (lid, kind) for kind, lid, name in
             re.findall(r'criterion_type = "([^"]*)"; legacy_id = "([^"]*)"\n\s*name = "([^"]+)"', text)}
    return [{"name": row["name"], "description": row["description"],
             "group": " · ".join(filter(None, notes.get(row["name"], ())))}
            for row in tomllib.loads(text).get("criterion", [])]


def offline_grade(task: Path, workspace: Path, services: Path) -> dict[str, int] | None:
    """verify.py's deterministic checks, for handbook-train tasks that have them; else None."""
    if task.parent != ROOTS["handbook-train"] or not (task.parent / "_regression" / task.name / "checks.json").is_file():
        return None
    sys.path.insert(0, str(task.parent))
    import verify  # datasets/handbook-train/verify.py

    return verify.grade_dirs(task, workspace, services)


# ---------------------------------------------------------------- state and diff

MISSING = object()


def _empty(value) -> bool:
    return value is MISSING or value is None or value == [] or value == {}


def _label(record, fallback: str) -> str:
    if isinstance(record, dict):
        for key in LABEL_KEYS:
            if isinstance(record.get(key), str) and record[key].strip():
                return record[key].strip()[:80]
        if isinstance(record.get("fields"), dict):
            return _label(record["fields"], fallback)
    return fallback


def _keyed(items: list):
    """A list of records keyed by its id field, or None if the items have no shared id."""
    for key in ID_KEYS:
        if items and all(isinstance(item, dict) and key in item for item in items):
            return {str(item[key]): item for item in items}
    return None


def diff(before, after, path: tuple = (), label: str = "") -> list[dict]:
    """Changes from before to after. Lists of records are matched by id, so a new email is one change."""
    if isinstance(before, list) and isinstance(after, list) and _keyed(before + after) is not None:
        before, after = _keyed(before) or {}, _keyed(after) or {}
    if isinstance(before, dict) and isinstance(after, dict) and isinstance(before.get("name"), str) \
            and isinstance(after.get("name"), str) and before["name"] != after["name"]:
        # a swapped reference (Jira status, priority): one change by name, not one per id and colour field
        return [{"path": list(path), "kind": "changed", "label": label, "before": before["name"], "after": after["name"]}]
    if isinstance(before, dict) and isinstance(after, dict):
        # name changes after the outermost record (an email, an issue), not a nested part like status
        is_record = any(key in after or key in before for key in ID_KEYS)
        here = label or (_label(after, "") or _label(before, "") if is_record else "")
        out = []
        for key in list(after) + [k for k in before if k not in after]:
            if key not in NOISE:
                out += diff(before.get(key, MISSING), after.get(key, MISSING), path + (str(key),), here)
        return out
    if (_empty(before) and _empty(after)) or before == after:
        return []
    kind = "added" if _empty(before) else "removed" if _empty(after) else "changed"
    record = after if kind == "added" else before
    return [{"path": list(path), "kind": kind, "label": _label(record, label),
             "before": None if before is MISSING else before, "after": None if after is MISSING else after}]


def service_state(data: Path, service: str, prefer: tuple[str, ...]) -> dict | None:
    for name in prefer:
        path = data / service / name
        if path.is_file():
            try:
                return json.loads(path.read_text())
            except json.JSONDecodeError:
                return None
    return None


def current_services(data: Path, seeded: Path) -> dict[str, dict]:
    """What the grader reads, for each service the task seeded: final.json, else initial.json, else the seed."""
    out = {}
    for service, seed in SEEDS.items():
        state = service_state(data, service, ("final.json", "initial.json", seed)) if (seeded / service).is_dir() else None
        if state is not None:
            out[service] = state
    return out


def xlsx_cells(path: Path) -> dict[str, object]:
    workbook = load_workbook(path)
    return {f"{sheet.title}!{cell.coordinate}": cell.value
            for sheet in workbook.worksheets for row in sheet.iter_rows() for cell in row if cell.value is not None}


def file_changes(initial: Path, final: Path) -> list[dict]:
    out = []
    names = sorted({p.relative_to(initial).as_posix() for p in initial.rglob("*") if p.is_file()}
                   | {p.relative_to(final).as_posix() for p in final.rglob("*") if p.is_file()})
    for name in names:
        a, b = initial / name, final / name
        if not b.exists():
            out.append({"path": ["files", name], "kind": "removed", "label": name, "before": None, "after": None})
        elif not a.exists():
            out.append({"path": ["files", name], "kind": "added", "label": name, "before": None, "after": None})
        elif a.read_bytes() != b.read_bytes():
            if name.endswith(".xlsx"):
                try:
                    cells = diff(xlsx_cells(a), xlsx_cells(b))
                except Exception:  # an unreadable workbook is still a changed file
                    cells = []
                for change in cells:
                    out.append({**change, "path": ["files", name, change["path"][0]], "label": name})
                if cells:
                    continue
            out.append({"path": ["files", name], "kind": "changed", "label": name, "before": None, "after": None})
    return out


def safe_path(root: Path, rel: str) -> Path:
    path = (root / rel).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("no such file")
    return path


# ---------------------------------------------------------------- session

class Session:
    """One task attempt. Handbook: a running container. Harvey: a folder of documents and drafts."""

    def __init__(self, task_id: str, task: Path):
        self.task_id, self.task, self.kind = task_id, task, task_kind(task)
        self.dir = JOBS / f"{task.name}__{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.art = self.dir / "artifacts"
        self.cid = self.url = None
        self.tools: list[dict] = []
        self.started = time.time()
        self.submitted: dict | None = None
        self.lock = threading.Lock()
        self.art.mkdir(parents=True)
        (self.dir / "config.json").write_text(json.dumps({"task": {"path": str(task)}, "desk": True}, indent=2))
        if self.kind == "harvey":
            shutil.copytree(task / "environment/documents", self.art / "app/documents")
            self.deliverables = (task / "tests/deliverables.txt").read_text().split()
            (self.dir / "drafts").mkdir()
            return
        self.cid, self.url = container.start(task)
        try:
            container.copy_out(self.cid, "/initial_workspace", self.art / "initial_workspace")
            container.copy_out(self.cid, "/initial_data", self.art / "initial_data")
            self.snapshot()
            self.tools = container.list_tools(self.url)
        except Exception:
            self.close()
            raise

    @property
    def files_root(self) -> Path:
        return self.art / ("app" if self.kind == "harvey" else "workdir")

    def snapshot(self) -> None:
        container.copy_out(self.cid, "/workdir", self.art / "workdir")
        container.copy_out(self.cid, "/data", self.art / "data")

    def close(self) -> None:
        if self.cid:
            container.stop(self.cid)
            self.cid = None

    def state(self) -> dict:
        files = sorted(p.relative_to(self.files_root).as_posix() for p in self.files_root.rglob("*") if p.is_file())
        out = {"task": self.task_id, "kind": self.kind, "dir": str(self.dir.relative_to(REPO)),
               "elapsed": int(time.time() - self.started), "files": files, "submitted": self.submitted,
               # lets the page keep a file pane open across tool calls until that file's bytes change
               "stamps": {f: hashlib.md5((self.files_root / f).read_bytes()).hexdigest()[:12] for f in files},
               "instruction": (self.task / "instruction.md").read_text(),
               "system_prompt": (self.task / "system_prompt.md").read_text() if (self.task / "system_prompt.md").is_file() else "",
               "audit": json.loads((self.dir / "audit.json").read_text()) if (self.dir / "audit.json").is_file() else {}}
        if self.kind == "harvey":
            out["deliverables"] = [{"name": name, "markdown": self.draft(name).read_text() if self.draft(name).is_file() else ""}
                                   for name in self.deliverables]
            return out
        data = self.art / "data"
        services = current_services(data, self.art / "initial_data")
        changes = file_changes(self.art / "initial_workspace", self.art / "workdir")
        for service, state in services.items():
            baseline = service_state(data, service, ("initial.json", SEEDS[service])) or {}
            changes += [{**c, "path": [service, *c["path"]]} for c in diff(baseline, state)]
        out.update(services=services, changes=changes, tools=self.tools,
                   actions=[json.loads(line) for line in (self.dir / "actions.jsonl").open()] if (self.dir / "actions.jsonl").is_file() else [])
        return out

    def draft(self, name: str) -> Path:
        return self.dir / "drafts" / f"{name}.md"

    def call(self, tool: str, args: dict) -> dict:
        if self.kind != "handbook" or self.submitted:
            raise ValueError("this session takes no more actions")
        if tool not in {t["name"] for t in self.tools}:
            raise ValueError(f"unknown tool {tool}")
        with self.lock:
            is_error, text = container.call_tool(self.url, tool, args)
            with (self.dir / "actions.jsonl").open("a") as log:
                log.write(json.dumps({"at": int(time.time() - self.started), "tool": tool, "args": args,
                                      "is_error": is_error, "result": text[:20000]}) + "\n")
            self.snapshot()
        return {"is_error": is_error, "result": text}

    def save_deliverable(self, name: str, markdown: str) -> None:
        if self.kind != "harvey" or self.submitted or name not in self.deliverables:
            raise ValueError("unknown deliverable")
        self.draft(name).write_text(markdown)
        done = subprocess.run(["pandoc", "-f", "markdown", "-o", str(self.art / "app" / name)],
                              input=markdown, capture_output=True, text=True)
        if done.returncode:
            raise ValueError(f"pandoc: {done.stderr.strip()[:400]}")

    def save_audit(self, audit: dict) -> None:
        elapsed = self.submitted["elapsed_sec"] if self.submitted else int(time.time() - self.started)
        audit = {**audit, "task": self.task_id, "elapsed_sec": elapsed}
        (self.dir / "audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False))

    def submit(self) -> dict:
        with self.lock:
            if self.submitted:
                return self.submitted
            criteria = rubric(self.task)
            graded = None
            if self.kind == "handbook":
                self.snapshot()
                self.close()
                graded = offline_grade(self.task, self.art / "workdir", self.art / "data")
            if graded:
                for row in criteria:
                    row["passed"] = bool(graded.get(row["name"]))
            self.submitted = {"criteria": criteria, "auto": bool(graded), "elapsed_sec": int(time.time() - self.started),
                              "score": [sum(r["passed"] for r in criteria), len(criteria)] if graded else None}
            (self.dir / "grade.json").write_text(json.dumps(self.submitted, indent=2))
            return self.submitted


# ---------------------------------------------------------------- rendering

def render_file(path: Path) -> tuple[str, bytes]:
    """(content type, body) for a pane. Office files and mail become something a browser can show."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        workbook = load_workbook(path)
        sheets = [{"name": s.title, "rows": [[None if c is None else c if isinstance(c, (int, float, bool)) else str(c)
                                               for c in row] for row in s.iter_rows(values_only=True)]}
                  for s in workbook.worksheets]
        return "application/json", json.dumps({"sheets": sheets}).encode()
    if suffix == ".docx":
        done = subprocess.run(["pandoc", str(path), "-t", "html", "--track-changes=all"], capture_output=True)
        return "text/html; charset=utf-8", b"<meta charset=utf-8><style>body{font:15px/1.5 system-ui;max-width:52em;margin:1.5em auto;padding:0 1em}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:2px 6px}.insertion{background:#d4f7d4}.deletion{background:#f7d4d4;text-decoration:line-through}</style>" + (done.stdout or done.stderr)
    if suffix == ".eml":
        msg = email.message_from_bytes(path.read_bytes(), policy=email.policy.default)
        body = msg.get_body(preferencelist=("plain", "html"))
        head = "\n".join(f"{k}: {msg[k]}" for k in ("From", "To", "Cc", "Date", "Subject") if msg[k])
        attachments = [part.get_filename() for part in msg.iter_attachments() if part.get_filename()]
        text = head + ("\nAttachments: " + ", ".join(attachments) if attachments else "") + "\n\n" + (body.get_content() if body else "")
        return "text/plain; charset=utf-8", text.encode()
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if kind.startswith("text/") or suffix in (".json", ".md", ".csv", ".log"):
        kind = ("text/html" if suffix in (".html", ".htm") else "text/plain") + "; charset=utf-8"
    return kind, path.read_bytes()


# ---------------------------------------------------------------- http

class Handler(BaseHTTPRequestHandler):
    tasks: dict[str, Path] = {}
    session: Session | None = None
    start_lock = threading.Lock()

    def _send(self, status: int, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if kind.startswith("text/html") and self.path.startswith("/api/"):
            self.send_header("Content-Security-Policy", "sandbox")  # task HTML is data: no scripts, no origin
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload) -> None:
        self._send(status, "application/json; charset=utf-8", json.dumps(payload, default=str).encode())

    def _local(self) -> bool:
        # Another website can point its own name at 127.0.0.1; only answer to local names.
        if (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost"):
            return True
        self._json(403, {"error": "open this page on 127.0.0.1 or localhost"})
        return False

    def do_GET(self) -> None:
        if not self._local():
            return
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/":
                return self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
            if url.path == "/api/tasks":
                return self._json(200, [{"id": k, "kind": task_kind(v)} for k, v in self.tasks.items()])
            session = Handler.session
            if session is None:
                return self._json(409, {"error": "start a task first"})
            if url.path == "/api/state":
                return self._json(200, session.state())
            if url.path == "/api/file":
                path = safe_path(session.files_root, query.get("path", ""))
                if query.get("raw"):  # for the browser's own viewers: pdf, images, html
                    return self._send(200, mimetypes.guess_type(path.name)[0] or "application/octet-stream", path.read_bytes())
                return self._send(200, *render_file(path))
            return self._json(404, {"error": "unknown path"})
        except ValueError as exc:
            return self._json(400, {"error": str(exc)})
        except Exception as exc:  # a broken file should show an error in its pane, not drop the connection
            return self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

    def do_POST(self) -> None:
        if not self._local():
            return
        # Requiring JSON makes browsers ask permission for cross-site posts, which this server never gives.
        if self.headers.get_content_type() != "application/json":
            return self._json(415, {"error": "send application/json"})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY:
                raise ValueError("empty or oversized request")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("send a JSON object")
            path = urlparse(self.path).path
            if path == "/api/session":
                task = self.tasks.get(body.get("task"))
                if task is None:
                    raise ValueError("unknown task")
                if not self.start_lock.acquire(blocking=False):
                    raise ValueError("a task is already starting")
                try:
                    if Handler.session:
                        Handler.session.close()
                    Handler.session = Session(body["task"], task)
                finally:
                    self.start_lock.release()
                return self._json(200, Handler.session.state())
            session = Handler.session
            if session is None:
                return self._json(409, {"error": "start a task first"})
            if path == "/api/call":
                if not isinstance(body.get("tool"), str) or not isinstance(body.get("args"), dict):
                    raise ValueError("send tool and args")
                return self._json(200, session.call(body["tool"], body["args"]))
            if path == "/api/deliverable":
                session.save_deliverable(str(body.get("name")), str(body.get("markdown", "")))
                return self._json(200, {"ok": True})
            if path == "/api/audit":
                session.save_audit(body)
                return self._json(200, {"ok": True})
            if path == "/api/submit":
                return self._json(200, session.submit())
            return self._json(404, {"error": "unknown path"})
        except (ValueError, json.JSONDecodeError) as exc:
            return self._json(400, {"error": str(exc)})
        except RuntimeError as exc:  # docker or the MCP proxy failed; the page shows why
            return self._json(502, {"error": str(exc)})
        except Exception as exc:
            return self._json(500, {"error": f"{type(exc).__name__}: {exc}"})

    def log_message(self, *args) -> None:
        pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8770)
    a = ap.parse_args(argv)
    Handler.tasks = list_tasks()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # a plain kill must still remove the task container
    print(f"http://127.0.0.1:{server.server_port}  ({len(Handler.tasks)} tasks; sessions in {JOBS.relative_to(REPO)}; Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if Handler.session:
            Handler.session.close()  # never leave a task container running
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
