from __future__ import annotations

from backend.ingestion.chunker import chunk_document
from backend.ingestion.loaders import STATUTE_NOISE, Block, LoadedDocument, _split_statute_sections


def test_statute_sections_are_split_with_their_labels():
    page = (
        "16\nTHE GAZETTE OF INDIA EXTRAORDINARY\n"
        "32. (1) The Board may accept a voluntary undertaking in respect of any matter.\n"
        "(2) The voluntary undertaking may include an undertaking to take action.\n"
        "33. (1) If the Board determines on conclusion of an inquiry that breach is significant,\n"
        "it may, after giving the person an opportunity of being heard, impose such penalty.\n"
    )
    parts = _split_statute_sections(page)
    labels = [label for label, _ in parts]
    assert "32" in labels and "33" in labels
    thirty_three = dict(parts)["33"]
    assert "significant" in thirty_three


def test_section_running_across_pages_stays_in_one_chunk():
    """Regression: page 2 of a section has no heading, so it was dropped as untitled."""
    document = LoadedDocument(
        title="Act",
        blocks=[
            Block(
                text="[Section 33] 33. (1) If the Board determines that a breach is significant,",
                page=16,
                section="Section 33",
            ),
            Block(
                text="it may impose such monetary penalty as specified in the Schedule.",
                page=17,
                section="Section 33",
            ),
        ],
    )
    chunks = chunk_document(document, max_tokens=400, overlap_tokens=40)
    assert len(chunks) == 1, "a section split across pages should produce one chunk"
    assert "significant" in chunks[0].text
    assert "Schedule" in chunks[0].text
    assert chunks[0].section == "Section 33"


def test_documents_without_sections_still_group_by_page():
    document = LoadedDocument(
        title="Guide",
        blocks=[
            Block(
                text="First page content explains what a permission grants and why the "
                "operating system enforces it on behalf of the user.",
                page=1,
            ),
            Block(
                text="Second page content explains cookies, first-party and third-party "
                "scoping, and what clearing them does and does not remove.",
                page=2,
            ),
        ],
    )
    chunks = chunk_document(document, max_tokens=400, overlap_tokens=40)
    assert {chunk.page for chunk in chunks} == {1, 2}


def test_gazette_running_headers_are_filtered():
    assert STATUTE_NOISE.search("16 THE GAZETTE OF INDIA EXTRAORDINARY")
    assert STATUTE_NOISE.search("[PART II—")
    assert STATUTE_NOISE.search("17")
    assert not STATUTE_NOISE.search("33. (1) If the Board determines")
