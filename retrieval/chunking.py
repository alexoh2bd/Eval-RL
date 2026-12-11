"""Deterministic corpus loading and chunking for the retrieval arms.

Shared by ``ingest_pinecone.py`` (what goes into the index) and the fake/local
backend of ``mcp_embedding_server.py`` (so offline tests search the same chunks).

Design:
- A *document* is one file under the corpus root, identified by its POSIX path
  relative to the root (``source``). FrontierMemory's corpus is
  ``inputs/<opaque>.json`` / ``.jsonl`` agent trajectories.
- JSON / JSONL files are rendered to text by flattening string leaves as
  ``key.path: value`` lines (one JSONL record after another), which embeds far
  better than raw escaped JSON. ``--raw`` (``normalize=False``) skips this.
- Chunks are built from whole lines, packed up to ``chunk_tokens`` with
  ``overlap_tokens`` of trailing context repeated at the start of the next chunk.
  A line longer than a chunk is hard-split on character boundaries.
- Token counts are an estimate: ``ceil(len(text) / CHARS_PER_TOKEN)``. No
  tokenizer dependency; good enough for budgeting and chunk sizing.
- Chunk id = ``<sha256(source)[:12]>-<ordinal>-<sha256(text)[:16]>``: stable for the
  same input and settings, changes when the text changes, so re-ingesting is
  idempotent and edits produce new ids (old ones can be pruned).
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator

CHARS_PER_TOKEN = 4.0
DEFAULT_CHUNK_TOKENS = 400
DEFAULT_OVERLAP_TOKENS = 50
TEXT_SUFFIXES = {".json", ".jsonl", ".md", ".txt", ".log", ".py", ".yaml", ".yml", ".toml", ".csv"}
SKIP_NAMES = {"SHA256SUMS", ".DS_Store"}
# JSON leaf keys that are identifiers/bookkeeping (or opaque blobs such as thinking
# signatures) and only add noise to embeddings. Matched on the last key of the path.
SKIP_JSON_KEYS = {
    "uuid", "parentUuid", "sessionId", "session_id", "requestId", "id", "step_id", "timestamp",
    "signature", "encrypted_content", "cwd", "version", "gitBranch", "userType", "isSidechain",
}


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN) if text else 0


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str  # path relative to corpus root
    ordinal: int  # 0-based chunk index within the source
    text: str
    n_tokens_est: int

    def to_record(self, text_field: str = "chunk_text") -> dict[str, Any]:
        """Pinecone integrated-embedding record (``_id`` + embedded text field + metadata)."""
        return {"_id": self.id, text_field: self.text, "source": self.source, "ordinal": self.ordinal}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _flatten(value: Any, path: str, out: list[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in SKIP_JSON_KEYS:
                continue
            _flatten(child, f"{path}.{key}" if path else str(key), out)
    elif isinstance(value, list):
        for child in value:  # list indices add noise; keep the key path only
            _flatten(child, path, out)
    elif isinstance(value, str):
        text = value.strip()
        if text:
            out.append(f"{path}: {text}" if path else text)
    elif value is not None and not isinstance(value, bool):
        # numbers are rarely useful for retrieval but cheap; keep short ones
        out.append(f"{path}: {value}" if path else str(value))


def render_json_text(raw: str, suffix: str) -> str:
    """Flatten JSON/JSONL into ``key.path: value`` lines; fall back to raw text."""
    records: list[Any] = []
    try:
        if suffix == ".jsonl":
            for line in raw.splitlines():
                if line.strip():
                    records.append(json.loads(line))
        else:
            records.append(json.loads(raw))
    except json.JSONDecodeError:
        return raw
    lines: list[str] = []
    for record in records:
        _flatten(record, "", lines)
    return "\n".join(lines)


def load_document(path: Path, normalize: bool = True) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if normalize and path.suffix in (".json", ".jsonl"):
        return render_json_text(raw, path.suffix)
    return raw


def iter_corpus_files(root: Path, suffixes: set[str] | None = None) -> list[Path]:
    """Sorted corpus files (deterministic order), skipping checksums/hidden files."""
    suffixes = TEXT_SUFFIXES if suffixes is None else suffixes
    files = [
        p
        for p in root.rglob("*")
        if p.is_file()
        and p.name not in SKIP_NAMES
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
        and (not suffixes or p.suffix in suffixes)
    ]
    return sorted(files, key=lambda p: p.relative_to(root).as_posix())


def _split_long_line(line: str, max_chars: int) -> list[str]:
    return [line[i : i + max_chars] for i in range(0, len(line), max_chars)] or [""]


def chunk_text(text: str, chunk_tokens: int = DEFAULT_CHUNK_TOKENS, overlap_tokens: int = DEFAULT_OVERLAP_TOKENS) -> list[str]:
    """Pack whole lines into chunks of ~chunk_tokens with ~overlap_tokens of overlap."""
    if chunk_tokens <= 0:
        raise ValueError("chunk_tokens must be positive")
    if not 0 <= overlap_tokens < chunk_tokens:
        raise ValueError("overlap_tokens must be >= 0 and < chunk_tokens")
    max_chars = int(chunk_tokens * CHARS_PER_TOKEN)
    overlap_chars = int(overlap_tokens * CHARS_PER_TOKEN)

    pieces: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        pieces.extend(_split_long_line(line, max_chars) if len(line) > max_chars else [line])

    chunks: list[str] = []
    current: list[str] = []
    size = 0  # chars incl. joining newlines
    for piece in pieces:
        added = len(piece) + (1 if current else 0)
        if current and size + added > max_chars:
            chunks.append("\n".join(current))
            # carry trailing lines (whole lines) up to overlap_chars into the next chunk
            carry: list[str] = []
            carry_size = 0
            for prev in reversed(current):
                extra = len(prev) + (1 if carry else 0)
                if carry_size + extra > overlap_chars:
                    break
                carry.insert(0, prev)
                carry_size += extra
            # never let the carry alone fill the chunk
            if carry and carry_size + len(piece) + 1 > max_chars:
                carry, carry_size = [], 0
            current, size = carry, carry_size
            added = len(piece) + (1 if current else 0)
        current.append(piece)
        size += added
    if current:
        chunks.append("\n".join(current))
    return chunks


def chunk_document(
    source: str, text: str, chunk_tokens: int = DEFAULT_CHUNK_TOKENS, overlap_tokens: int = DEFAULT_OVERLAP_TOKENS
) -> list[Chunk]:
    src_hash = sha256_hex(source)[:12]
    return [
        Chunk(
            id=f"{src_hash}-{i:05d}-{sha256_hex(piece)[:16]}",
            source=source,
            ordinal=i,
            text=piece,
            n_tokens_est=estimate_tokens(piece),
        )
        for i, piece in enumerate(chunk_text(text, chunk_tokens, overlap_tokens))
    ]


def chunk_corpus(
    root: Path,
    chunk_tokens: int = DEFAULT_CHUNK_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
    normalize: bool = True,
    suffixes: set[str] | None = None,
) -> Iterator[Chunk]:
    root = root.resolve()
    for path in iter_corpus_files(root, suffixes):
        source = path.relative_to(root).as_posix()
        yield from chunk_document(source, load_document(path, normalize), chunk_tokens, overlap_tokens)


def batched(items: Iterable[Any], size: int) -> Iterator[list[Any]]:
    batch: list[Any] = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch
