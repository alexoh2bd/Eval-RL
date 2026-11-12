"""Chunk a corpus directory and upsert it into a Pinecone integrated-embedding index.

Integrated embedding means Pinecone hosts the embedding model: we upsert text
records (``upsert_records``) and query with text (``search``), so the A2 arm's
embedding model is a Pinecone-side constant, like Nexus in A3.

Idempotent: chunk ids are content hashes (see ``chunking.py``). By default the
script fetches which ids already exist in the namespace and upserts only the
missing ones. A local manifest records every id written, so ``--prune`` can
delete ids that a previous ingest wrote but the current corpus/settings no
longer produce.

Examples (cost-free):

    uv run python -m retrieval.ingest_pinecone --corpus datasets/frontiermemory/corpus --dry-run

Real ingest (creates/uses a serverless index; costs write units + embed tokens):

    uv run --env-file .env python -m retrieval.ingest_pinecone \\
        --corpus datasets/frontiermemory/corpus --index evallab-retrieval \\
        --namespace fm-joint674-c400-o50 --create-index

The API key is read from ``PINECONE_API_KEY`` only; it is never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from retrieval.chunking import (
    DEFAULT_CHUNK_TOKENS,
    DEFAULT_OVERLAP_TOKENS,
    Chunk,
    batched,
    chunk_corpus,
    sha256_hex,
)

DEFAULT_MODEL = "llama-text-embed-v2"  # Pinecone-hosted; 2048-token input limit
TEXT_FIELD = "chunk_text"
UPSERT_BATCH = 96  # integrated-embedding upsert_records batch limit
FETCH_BATCH = 200
MANIFEST_DIR = Path(__file__).parent / "manifests"


def default_namespace(corpus: Path, chunk_tokens: int, overlap_tokens: int) -> str:
    return f"{corpus.resolve().name}-c{chunk_tokens}-o{overlap_tokens}"


def summarize(chunks: list[Chunk]) -> dict[str, Any]:
    tokens = [c.n_tokens_est for c in chunks]
    sources = {c.source for c in chunks}
    return {
        "n_files": len(sources),
        "n_chunks": len(chunks),
        "tokens_est_total": sum(tokens),
        "tokens_est_mean": round(statistics.mean(tokens), 1) if tokens else 0,
        "tokens_est_max": max(tokens) if tokens else 0,
        "chunks_per_file_max": max((sum(1 for c in chunks if c.source == s) for s in sources), default=0)
        if len(sources) < 5000
        else None,
        "upsert_batches": -(-len(chunks) // UPSERT_BATCH),
        "chunk_set_digest": sha256_hex("\n".join(c.id for c in chunks)),
    }


def manifest_path(index: str, namespace: str) -> Path:
    return MANIFEST_DIR / f"{index}__{namespace}.json"


def existing_ids(index: Any, namespace: str, ids: list[str]) -> set[str]:
    found: set[str] = set()
    for batch in batched(ids, FETCH_BATCH):
        resp = index.fetch(ids=batch, namespace=namespace)
        vectors = getattr(resp, "vectors", None) or {}
        found.update(vectors.keys())
    return found


def get_index(pc: Any, name: str, args: argparse.Namespace) -> Any:
    if not pc.has_index(name):
        if not args.create_index:
            raise SystemExit(f"index {name!r} does not exist; pass --create-index to create it")
        print(f"creating serverless index {name!r} ({args.cloud}/{args.region}, model={args.model})", file=sys.stderr)
        pc.create_index_for_model(
            name=name,
            cloud=args.cloud,
            region=args.region,
            embed={"model": args.model, "field_map": {"text": TEXT_FIELD}},
            tags={"project": "evallab", "purpose": "retrieval-arms"},
        )
    desc = pc.describe_index(name)
    embed = getattr(desc, "embed", None)
    if embed is None:
        raise SystemExit(f"index {name!r} has no integrated embedding; recreate it with --create-index")
    return pc.Index(host=desc.host)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--corpus", type=Path, required=True, help="corpus root directory")
    p.add_argument("--index", default="evallab-retrieval")
    p.add_argument("--namespace", help="default: <corpus dir name>-c<chunk>-o<overlap>")
    p.add_argument("--chunk-tokens", type=int, default=DEFAULT_CHUNK_TOKENS)
    p.add_argument("--overlap-tokens", type=int, default=DEFAULT_OVERLAP_TOKENS)
    p.add_argument("--raw", action="store_true", help="do not flatten JSON/JSONL to key: value text")
    p.add_argument("--dry-run", action="store_true", help="only report chunk counts / token estimates")
    p.add_argument("--dump-chunks", type=Path, help="write chunks as JSONL (for inspection / fake backend)")
    p.add_argument("--create-index", action="store_true", help="create the index if missing")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--cloud", default="aws")
    p.add_argument("--region", default="us-east-1")
    p.add_argument("--no-skip-existing", action="store_true", help="upsert every chunk even if its id exists")
    p.add_argument("--prune", action="store_true", help="delete ids from the previous manifest not in this run")
    args = p.parse_args(argv)

    if not args.corpus.is_dir():
        raise SystemExit(f"corpus dir not found: {args.corpus}")
    namespace = args.namespace or default_namespace(args.corpus, args.chunk_tokens, args.overlap_tokens)

    t0 = time.monotonic()
    chunks = list(chunk_corpus(args.corpus, args.chunk_tokens, args.overlap_tokens, normalize=not args.raw))
    summary = {
        "corpus": str(args.corpus),
        "index": args.index,
        "namespace": namespace,
        "chunk_tokens": args.chunk_tokens,
        "overlap_tokens": args.overlap_tokens,
        "normalize_json": not args.raw,
        "embed_model": args.model,
        **summarize(chunks),
        "chunking_sec": round(time.monotonic() - t0, 2),
    }
    if args.dump_chunks:
        args.dump_chunks.parent.mkdir(parents=True, exist_ok=True)
        with args.dump_chunks.open("w") as fh:
            for c in chunks:
                fh.write(json.dumps(c.to_dict()) + "\n")
    if args.dry_run:
        print(json.dumps({"dry_run": True, **summary}, indent=2))
        return 0
    if not chunks:
        raise SystemExit("no chunks produced; nothing to ingest")

    api_key = os.environ.get("PINECONE_API_KEY")
    if not api_key:
        raise SystemExit("PINECONE_API_KEY is not set (use `uv run --env-file .env ...`)")
    from pinecone import Pinecone

    pc = Pinecone(api_key=api_key)
    index = get_index(pc, args.index, args)

    ids = [c.id for c in chunks]
    have = set() if args.no_skip_existing else existing_ids(index, namespace, ids)
    todo = [c for c in chunks if c.id not in have]
    print(f"{len(have)} of {len(chunks)} chunks already present; upserting {len(todo)}", file=sys.stderr)
    written = 0
    for batch in batched(todo, UPSERT_BATCH):
        for attempt in range(5):
            try:
                index.upsert_records(namespace=namespace, records=[c.to_record(TEXT_FIELD) for c in batch])
                break
            except Exception as exc:  # rate limits: back off and retry
                if attempt == 4:
                    raise
                wait = 2**attempt
                print(f"upsert failed ({type(exc).__name__}); retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
        written += len(batch)
        print(f"  upserted {written}/{len(todo)}", file=sys.stderr)

    pruned = 0
    mpath = manifest_path(args.index, namespace)
    if args.prune and mpath.exists():
        stale = sorted(set(json.loads(mpath.read_text())["ids"]) - set(ids))
        for batch in batched(stale, 1000):
            index.delete(ids=batch, namespace=namespace)
        pruned = len(stale)
    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps({**summary, "ids": ids, "written_at": time.time()}, indent=1))
    print(json.dumps({**summary, "upserted": written, "already_present": len(have), "pruned": pruned,
                      "manifest": str(mpath), "total_sec": round(time.monotonic() - t0, 2)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
