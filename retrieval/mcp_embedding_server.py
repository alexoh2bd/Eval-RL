"""MCP server exposing ``search_corpus(query, k)`` over the study corpus (arm A2).

Backends:
- ``pinecone``: a Pinecone integrated-embedding serverless index (text in,
  Pinecone-hosted embedding model), built by ``retrieval/ingest_pinecone.py``.
- ``fake``: offline lexical scorer over chunks from ``--corpus`` (same chunker
  as ingest) or ``--chunks-jsonl``; with neither it uses a tiny built-in corpus.
  Free and deterministic; used by tests and for dry runs of the Harbor wiring.

Transports:
- ``stdio`` (default): for local clients / tests, or an in-sandbox server.
- ``streamable-http``: run on the *host* (agent-side), so the Pinecone key never
  enters the task sandbox. Every request must carry
  ``Authorization: Bearer $RETRIEVAL_PROXY_TOKEN``. Besides ``/mcp`` it serves
  ``POST /search`` (JSON ``{"query", "k"}``) for agents without a native MCP
  client (terminus-2 uses ``retrieval/search_corpus_cli.py``), and ``GET /healthz``.

Every tool call is appended to ``$RETRIEVAL_LOG_PATH`` (JSONL), one object per
call with keys ``ts, arm, tool, query, k, latency_ms, n_results, result_ids,
backend_usage`` (the format agreed with ``metrics/``), plus ``trial_id``
(HTTP: the ``X-Retrieval-Trial`` header; stdio: ``$RETRIEVAL_TRIAL_ID``),
``backend``, ``transport`` and ``error``. ``latency_ms`` brackets the whole
backend call (query embedding + search), i.e. the agent's wait minus transport.

    uv run python -m retrieval.mcp_embedding_server --backend fake --corpus tests/fixtures/corpus
    uv run --env-file .env python -m retrieval.mcp_embedding_server --backend pinecone \\
        --index evallab-retrieval --namespace corpus-c400-o50 --transport streamable-http --port 8765
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from mcp.server.mcpserver import Context, MCPServer

from retrieval.chunking import (
    DEFAULT_CHUNK_TOKENS,
    DEFAULT_OVERLAP_TOKENS,
    Chunk,
    chunk_corpus,
    chunk_document,
)

TOOL_NAME = "search_corpus"
# The only arm-specific text the agent sees besides the per-arm instruction file.
TOOL_DESCRIPTION = (
    "Semantic search over a corpus of past agent trajectories (each ends with a verifier "
    "PASS/FAIL result). Returns the k most relevant text chunks, each with its id, source "
    "file and relevance score. Use natural-language queries describing what you need."
)
MAX_K = 20
TRIAL_HEADER = "x-retrieval-trial"


@dataclass
class Hit:
    id: str
    source: str
    score: float
    text: str


@dataclass
class SearchResult:
    hits: list[Hit]
    usage: dict[str, Any] | None = None


class Backend(Protocol):
    name: str

    def search(self, query: str, k: int) -> SearchResult: ...


# ── fake backend ─────────────────────────────────────────────────────────────

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
BUILTIN_DOCS = {
    "inputs/t0001.json": "task: fix failing pytest in parser module\nresult: the agent ran pytest -x and patched tokenizer\nverifier: PASS",
    "inputs/t0002.json": "task: configure nginx webserver with git hook deploy\nresult: forgot to reload nginx after editing config\nverifier: FAIL",
    "inputs/t0003.json": "task: write changelog entry following project conventions\nresult: used keep-a-changelog format with compositional sections\nverifier: PASS",
}


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


@dataclass
class FakeBackend:
    chunks: list[Chunk]
    name: str = "fake"
    _df: Counter = field(default_factory=Counter, init=False)
    _tf: list[Counter] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        for chunk in self.chunks:
            tf = Counter(_tokens(chunk.text))
            self._tf.append(tf)
            self._df.update(tf.keys())

    @classmethod
    def from_args(cls, corpus: Path | None, chunks_jsonl: Path | None, chunk_tokens: int, overlap_tokens: int) -> "FakeBackend":
        if chunks_jsonl:
            with chunks_jsonl.open() as fh:
                return cls([Chunk(**json.loads(line)) for line in fh if line.strip()])
        if corpus:
            return cls(list(chunk_corpus(corpus, chunk_tokens, overlap_tokens)))
        return cls([c for src, text in BUILTIN_DOCS.items() for c in chunk_document(src, text)])

    def search(self, query: str, k: int) -> SearchResult:
        q = set(_tokens(query))
        n = max(len(self.chunks), 1)
        scored = []
        for i, tf in enumerate(self._tf):
            score = sum((1 + math.log(tf[t])) * math.log(1 + n / self._df[t]) for t in q if t in tf)
            if score > 0:
                scored.append((-score, self.chunks[i].id, i))
        scored.sort()  # deterministic: score desc, then id
        hits = [
            Hit(id=self.chunks[i].id, source=self.chunks[i].source, score=round(-neg, 4), text=self.chunks[i].text)
            for neg, _, i in scored[:k]
        ]
        return SearchResult(hits=hits, usage={"read_units": 0, "embed_total_tokens": 0, "simulated": True})


# ── pinecone backend ─────────────────────────────────────────────────────────


class PineconeBackend:
    name = "pinecone"

    def __init__(self, index_name: str, namespace: str, rerank_model: str | None = None) -> None:
        api_key = os.environ.get("PINECONE_API_KEY")
        if not api_key:
            raise SystemExit("PINECONE_API_KEY is not set")
        from pinecone import Pinecone

        pc = Pinecone(api_key=api_key)
        self._index = pc.Index(host=pc.describe_index(index_name).host)
        self._namespace = namespace
        self._rerank_model = rerank_model

    def search(self, query: str, k: int) -> SearchResult:
        kwargs: dict[str, Any] = {}
        if self._rerank_model:
            kwargs["rerank"] = {"model": self._rerank_model, "rank_fields": ["chunk_text"], "top_n": k}
        resp = self._index.search(
            namespace=self._namespace,
            top_k=k,
            inputs={"text": query},
            fields=["chunk_text", "source"],
            **kwargs,
        )
        hits = []
        for h in resp.result.hits:
            fields = h.fields or {}
            hits.append(Hit(id=h.id, source=str(fields.get("source", "")), score=round(float(h.score), 4),
                            text=str(fields.get("chunk_text", ""))))
        usage = None
        if getattr(resp, "usage", None) is not None:
            u = resp.usage
            usage = {k_: getattr(u, k_, None) for k_ in ("read_units", "embed_total_tokens", "rerank_units")}
        return SearchResult(hits=hits, usage=usage)


# ── logging + formatting ─────────────────────────────────────────────────────


class CallLogger:
    def __init__(self, path: str | None, arm: str, backend: str) -> None:
        self.path = Path(path) if path else None
        self.arm = arm
        self.backend = backend
        self._lock = threading.Lock()
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, **record: Any) -> dict[str, Any]:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "arm": self.arm,
            "tool": TOOL_NAME,
            "backend": self.backend,
            **record,
        }
        if self.path:
            with self._lock, self.path.open("a") as fh:
                fh.write(json.dumps(entry) + "\n")
        return entry


def format_hits(hits: list[Hit]) -> str:
    if not hits:
        return "No results."
    parts = [f"[{i}] id={h.id} source={h.source} score={h.score}\n{h.text}" for i, h in enumerate(hits, 1)]
    return "\n\n---\n\n".join(parts)


class SearchService:
    """Backend + logging; shared by the MCP tool and the REST route."""

    def __init__(self, backend: Backend, logger: CallLogger, transport: str) -> None:
        self.backend = backend
        self.logger = logger
        self.transport = transport

    def run(self, query: str, k: int, trial: str | None = None) -> tuple[list[Hit], dict[str, Any]]:
        k = max(1, min(int(k), MAX_K))
        t0 = time.perf_counter()
        hits: list[Hit] = []
        usage = None
        error = None
        try:
            result = self.backend.search(query, k)
            hits, usage = result.hits, result.usage
        except Exception as exc:  # log the failure, then surface it to the agent
            error = f"{type(exc).__name__}: {exc}"
        entry = self.logger.log(
            query=query,
            k=k,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            n_results=len(hits),
            result_ids=[h.id for h in hits],
            backend_usage=usage,
            trial_id=trial or os.environ.get("RETRIEVAL_TRIAL_ID"),
            transport=self.transport,
            error=error,
        )
        if error:
            raise RuntimeError(f"search failed: {error}")
        return hits, entry


# ── server ───────────────────────────────────────────────────────────────────


def build_server(service: SearchService):
    server = MCPServer(
        name="corpus-search",
        instructions="Search a corpus of past agent trajectories with search_corpus(query, k).",
    )

    @server.tool(name=TOOL_NAME, description=TOOL_DESCRIPTION)
    def search_corpus(query: str, ctx: Context, k: int = 8) -> str:
        trial = None
        try:
            request = ctx.request_context.request
            if request is not None and hasattr(request, "headers"):
                trial = request.headers.get(TRIAL_HEADER)
        except Exception:
            pass
        hits, _ = service.run(query, k, trial=trial)
        return format_hits(hits)

    return server


def build_http_app(server: Any, service: SearchService, token: str | None, path: str = "/mcp"):
    from mcp.server.transport_security import TransportSecuritySettings
    from starlette.requests import Request
    from starlette.responses import JSONResponse

    @server.custom_route("/healthz", methods=["GET"])
    async def healthz(request: Request):
        return JSONResponse({"ok": True, "backend": service.backend.name})

    @server.custom_route("/search", methods=["POST"])
    async def rest_search(request: Request):
        body = await request.json()
        query = str(body.get("query", "")).strip()
        if not query:
            return JSONResponse({"error": "query is required"}, status_code=400)
        try:
            hits, entry = service.run(query, int(body.get("k", 8)), trial=request.headers.get(TRIAL_HEADER))
        except RuntimeError as exc:
            return JSONResponse({"error": str(exc)}, status_code=502)
        return JSONResponse({"results": [h.__dict__ for h in hits], "text": format_hits(hits),
                             "latency_ms": entry["latency_ms"]})

    # Auth is a bearer token, so Host-header (DNS-rebinding) checks are off: the
    # server is reached through a tunnel whose public hostname we do not pin.
    app = server.streamable_http_app(
        streamable_http_path=path,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    if not token:
        return app

    expected = f"Bearer {token}".encode()

    async def auth_app(scope, receive, send):
        if scope["type"] == "http" and scope.get("path") != "/healthz":
            headers = dict(scope.get("headers") or [])
            if headers.get(b"authorization") != expected:
                response = JSONResponse({"error": "unauthorized"}, status_code=401)
                await response(scope, receive, send)
                return
        await app(scope, receive, send)

    return auth_app


def make_backend(args: argparse.Namespace) -> Backend:
    if args.backend == "fake":
        return FakeBackend.from_args(args.corpus, args.chunks_jsonl, args.chunk_tokens, args.overlap_tokens)
    if args.backend == "pinecone":
        if not args.namespace:
            raise SystemExit("--namespace is required for --backend pinecone")
        return PineconeBackend(args.index, args.namespace, args.rerank_model)
    raise SystemExit(f"unknown backend {args.backend}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--backend", choices=["pinecone", "fake"], default=os.environ.get("RETRIEVAL_BACKEND", "pinecone"))
    p.add_argument("--index", default=os.environ.get("RETRIEVAL_INDEX", "evallab-retrieval"))
    p.add_argument("--namespace", default=os.environ.get("RETRIEVAL_NAMESPACE"))
    p.add_argument("--rerank-model", default=None, help="optional Pinecone rerank model (adds rerank units)")
    p.add_argument("--corpus", type=Path, help="fake backend: corpus dir to chunk")
    p.add_argument("--chunks-jsonl", type=Path, help="fake backend: chunks dumped by ingest --dump-chunks")
    p.add_argument("--chunk-tokens", type=int, default=DEFAULT_CHUNK_TOKENS)
    p.add_argument("--overlap-tokens", type=int, default=DEFAULT_OVERLAP_TOKENS)
    p.add_argument("--arm", default=os.environ.get("RETRIEVAL_ARM", "a2"))
    p.add_argument("--log-path", default=os.environ.get("RETRIEVAL_LOG_PATH"))
    p.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--no-auth", action="store_true", help="HTTP: allow requests without the bearer token")
    args = p.parse_args(argv)

    backend = make_backend(args)
    service = SearchService(backend, CallLogger(args.log_path, args.arm, backend.name), args.transport)
    server = build_server(service)
    if args.transport == "stdio":
        server.run("stdio")
        return 0

    token = os.environ.get("RETRIEVAL_PROXY_TOKEN")
    if not token and not args.no_auth:
        raise SystemExit("set RETRIEVAL_PROXY_TOKEN (or pass --no-auth for localhost-only testing)")
    import uvicorn

    app = build_http_app(server, service, token)
    print(f"serving {backend.name} search on http://{args.host}:{args.port}/mcp (+ /search, /healthz)", file=sys.stderr)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
