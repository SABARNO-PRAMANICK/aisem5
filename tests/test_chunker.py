from __future__ import annotations

from backend.ingestion.chunker import chunk_document, count_tokens, split_text
from backend.ingestion.loaders import Block, LoadedDocument


def make_document() -> LoadedDocument:
    return LoadedDocument(
        title="Test Guide",
        blocks=[
            Block(text="Intro paragraph about permissions.", section="Intro", page=1),
            Block(text="Second paragraph in the same section.", section="Intro", page=1),
            Block(text="A new section starts here.", section="Details", page=2),
        ],
    )


def test_chunks_carry_section_and_page():
    chunks = chunk_document(make_document(), max_tokens=200, overlap_tokens=20)
    assert chunks
    assert {c.section for c in chunks} <= {"Intro", "Details"}
    assert {c.page for c in chunks} <= {1, 2}


def test_chunk_text_is_prefixed_with_title():
    chunks = chunk_document(make_document(), max_tokens=200, overlap_tokens=20)
    assert all(c.text.startswith("Test Guide") for c in chunks)


def test_chunk_respects_token_budget():
    long_text = " ".join(["privacy"] * 1200)
    document = LoadedDocument(title="Long", blocks=[Block(text=long_text, section=None, page=1)])
    chunks = chunk_document(document, max_tokens=200, overlap_tokens=40)
    assert len(chunks) > 1
    for chunk in chunks:
        assert count_tokens(chunk.text) <= 220


def test_split_text_short_input_returns_one_piece():
    pieces = split_text("short text", max_tokens=500, overlap_tokens=50)
    assert pieces == ["short text"]


def test_duplicate_chunks_are_dropped():
    block = Block(text="The same repeated paragraph about cookies.", section="Cookies", page=1)
    document = LoadedDocument(title="Dup", blocks=[block, block, block])
    chunks = chunk_document(document, max_tokens=200, overlap_tokens=20)
    assert len(chunks) == 1
