from __future__ import annotations

import pytest

from backend.core.retrieval import retrieve, tokenize

pytestmark = pytest.mark.usefixtures("index_ready")


def test_tokenizer_drops_stopwords():
    tokens = tokenize("How do I block the third-party cookies?")
    assert "cookies" in tokens
    assert "the" not in tokens
    assert "how" not in tokens


def test_location_question_retrieves_location_material():
    result = retrieve("can an app track my location if I turn off location permission")
    assert result.has_evidence
    titles = " ".join(chunk.title.lower() for chunk in result.chunks)
    assert "location" in titles or "permission" in titles
    assert result.chunks[0].relevance >= result.chunks[-1].relevance


def test_exact_legal_section_is_retrievable():
    result = retrieve("what does section 33 of the DPDP Act say")
    assert result.has_evidence
    blob = " ".join(
        f"{chunk.title} {chunk.metadata.get('section', '')}" for chunk in result.chunks
    ).lower()
    assert "dpdp" in blob or "personal data protection" in blob


def test_respects_final_k():
    result = retrieve("cookies and tracking", final_k=3)
    assert len(result.chunks) <= 3


def test_per_document_cap_limits_repetition():
    result = retrieve("cookies tracking advertising", final_k=6)
    counts: dict[str, int] = {}
    for chunk in result.chunks:
        counts[chunk.document_id] = counts.get(chunk.document_id, 0) + 1
    assert all(count <= 2 for count in counts.values())


def test_out_of_domain_query_is_routed_away_from_the_model():
    """Scope is decided in chat_service, not by a raw score cutoff in retrieval."""
    from backend.core.chat_service import prepare

    prepared = prepare(None, "solve the integral of x squared times sine of x")
    assert prepared.early_reply is not None
    assert prepared.messages == []
    assert prepared.in_scope is False


def test_unknown_named_entity_is_treated_as_missing_evidence():
    from backend.core.chat_service import prepare

    prepared = prepare(None, "What is the exact tracking behaviour of the XYZBank app?")
    assert prepared.early_reply is not None
    assert prepared.abstained is True


def test_empty_query_is_handled():
    result = retrieve("   ")
    assert result.chunks == []
    assert result.has_evidence is False


def test_relevance_is_absolute_not_per_query_normalised():
    """A keyword-only match must not be scored as if it were maximally relevant.

    Regression: relevance used a per-query normalised BM25 term, so the top hit of
    ANY query scored near 1.0. That made "what is the best gaming laptop" relevant
    at 0.73 and defeated the scope gate.
    """
    off_topic = retrieve("what is the best gaming laptop")
    on_topic = retrieve("how do I block third-party cookies")

    assert off_topic.top_relevance < 0.65, "off-topic query scored as strong evidence"
    assert on_topic.top_relevance > 0.75, "on-topic query scored too low"


def test_exact_term_match_ranks_first_for_short_query():
    """Regression: a BM25-only match was dropped because it had no dense score."""
    result = retrieve("What is the 1930 helpline?")
    assert result.chunks, "no chunks returned"
    assert result.chunks[0].document_id == "curated-phishing-and-otp-fraud"
    assert "1930" in result.chunks[0].text


def test_named_section_is_retrieved_even_when_similarity_is_weak():
    """Statutory prose embeds poorly; an explicit reference must not rely on that."""
    result = retrieve("What does section 33 of the DPDP Act say?")
    assert result.chunks, "no chunks returned"
    assert result.chunks[0].metadata.get("section") == "Section 33"
    assert "monetary penalty" in result.chunks[0].text.lower()


def test_section_reference_works_when_it_would_not_be_a_candidate():
    result = retrieve("what does section 16 say")
    sections = [c.metadata.get("section") for c in result.chunks[:3]]
    assert "Section 16" in sections


def test_section_reference_does_not_break_off_topic_gating():
    assert retrieve("what is the best gaming laptop").top_relevance < 0.65


def test_evidence_block_contains_numbered_citations():
    result = retrieve("phishing email warning signs", final_k=2)
    block = result.evidence_block()
    assert "[1]" in block
    assert "Text:" in block
    if len(result.chunks) > 1:
        assert "[2]" in block


def test_sources_carry_provenance():
    result = retrieve("how do I report cybercrime in india", final_k=3)
    sources = result.sources()
    assert sources
    for source in sources:
        assert source["n"] >= 1
        assert source["title"]
        assert "trust_level" in source
