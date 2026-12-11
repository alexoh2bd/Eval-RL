import json
from pathlib import Path

import pytest

from retrieval import ingest_pinecone
from retrieval.chunking import (
    CHARS_PER_TOKEN,
    chunk_corpus,
    chunk_document,
    chunk_text,
    estimate_tokens,
    iter_corpus_files,
    render_json_text,
)

FIXTURE = Path(__file__).parent / "fixtures" / "corpus"


def lines(n, width=40):
    return "\n".join(f"line {i:04d} " + "x" * width for i in range(n))


def test_chunks_respect_size_limit():
    text = lines(200)
    max_chars = int(100 * CHARS_PER_TOKEN)
    chunks = chunk_text(text, chunk_tokens=100, overlap_tokens=20)
    assert len(chunks) > 1
    assert all(len(c) <= max_chars for c in chunks)


def test_chunks_cover_every_line_in_order():
    text = lines(150)
    chunks = chunk_text(text, chunk_tokens=100, overlap_tokens=20)
    seen = []
    for c in chunks:
        for line in c.splitlines():
            if not seen or line > seen[-1]:
                seen.append(line)
    assert seen == text.splitlines()


def test_overlap_repeats_trailing_lines():
    chunks = chunk_text(lines(100), chunk_tokens=100, overlap_tokens=30)
    for prev, nxt in zip(chunks, chunks[1:]):
        assert nxt.splitlines()[0] in prev.splitlines()
    no_overlap = chunk_text(lines(100), chunk_tokens=100, overlap_tokens=0)
    for prev, nxt in zip(no_overlap, no_overlap[1:]):
        assert nxt.splitlines()[0] not in prev.splitlines()


def test_long_line_is_hard_split():
    chunks = chunk_text("y" * 5000, chunk_tokens=100, overlap_tokens=10)
    assert "".join(chunks) == "y" * 5000
    assert all(len(c) <= 400 for c in chunks)


def test_invalid_settings():
    with pytest.raises(ValueError):
        chunk_text("a", chunk_tokens=0)
    with pytest.raises(ValueError):
        chunk_text("a", chunk_tokens=10, overlap_tokens=10)


def test_ids_are_deterministic_and_content_addressed():
    a = chunk_document("inputs/a.json", lines(80), 100, 20)
    b = chunk_document("inputs/a.json", lines(80), 100, 20)
    assert [c.id for c in a] == [c.id for c in b]
    assert len({c.id for c in a}) == len(a)
    other_source = chunk_document("inputs/b.json", lines(80), 100, 20)
    assert not {c.id for c in a} & {c.id for c in other_source}
    edited = chunk_document("inputs/a.json", lines(80).replace("line 0000", "line ZZZZ"), 100, 20)
    assert edited[0].id != a[0].id
    assert edited[-1].id == a[-1].id  # untouched tail keeps its id


def test_json_and_jsonl_are_flattened():
    text = render_json_text(json.dumps({"steps": [{"source": "user", "message": "hi there"}]}), ".json")
    assert text == "steps.source: user\nsteps.message: hi there"
    jl = render_json_text('{"role": "user", "content": "a"}\n{"role": "assistant", "content": "b"}\n', ".jsonl")
    assert jl.splitlines() == ["role: user", "content: a", "role: assistant", "content: b"]
    assert render_json_text("not json {", ".json") == "not json {"


def test_corpus_walk_skips_checksums_and_is_sorted():
    files = [p.relative_to(FIXTURE).as_posix() for p in iter_corpus_files(FIXTURE)]
    assert files == ["inputs/t0001.json", "inputs/t0002.jsonl"]
    chunks = list(chunk_corpus(FIXTURE))
    assert {c.source for c in chunks} == set(files)
    assert any("Verifier result" in c.text for c in chunks)
    assert all(c.n_tokens_est == estimate_tokens(c.text) for c in chunks)
    record = chunks[0].to_record()
    assert set(record) == {"_id", "chunk_text", "source", "ordinal"}


def test_ingest_dry_run(capsys, tmp_path):
    dump = tmp_path / "chunks.jsonl"
    assert ingest_pinecone.main(["--corpus", str(FIXTURE), "--dry-run", "--dump-chunks", str(dump)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True
    assert out["n_files"] == 2 and out["n_chunks"] >= 2
    assert out["namespace"] == "corpus-c400-o50"
    assert len(dump.read_text().splitlines()) == out["n_chunks"]
    # same settings -> same chunk set digest (idempotent ids)
    ingest_pinecone.main(["--corpus", str(FIXTURE), "--dry-run"])
    assert json.loads(capsys.readouterr().out)["chunk_set_digest"] == out["chunk_set_digest"]
