"""Hybrid retrieval: dense (Chroma) + sparse (BM25), fused with RRF.

Why hybrid: privacy questions contain exact tokens that embeddings blur —
"DPDP", "Section 33", "HTTP 403", "1930". BM25 catches those; the embedding
model catches paraphrase. Reciprocal Rank Fusion combines them without needing
score calibration between the two systems.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from backend.config import get_settings
from backend.core import vectorstore
from backend.core.embeddings import get_embedding_provider

TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9._:/+-]*")

STOPWORDS = frozenset(
    """a an and are as at be been but by can could did do does for from had has have how i if in
    into is it its me my no not of on or our shall should so than that the their them then there
    these they this to was we were what when where which who why will with would you your""".split()
)

# Purpose-written explainers answer a question far better than a sprawling corporate
# policy page that merely shares vocabulary. This is a mild multiplier, not a
# substitute for relevance: a badly-matching curated chunk still loses.
TRUST_WEIGHT = {
    "curated": 1.06,
    "official": 1.04,
    "authoritative": 1.02,
    "unknown": 1.0,
}


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_PATTERN.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


@dataclass
class RetrievedChunk:
    id: str
    text: str
    metadata: dict[str, Any]
    vector_similarity: float | None = None
    bm25_score: float | None = None
    lexical_coverage: float = 0.0
    rrf_score: float = 0.0
    relevance: float = 0.0

    @property
    def document_id(self) -> str:
        return str(self.metadata.get("document_id", ""))

    @property
    def title(self) -> str:
        return str(self.metadata.get("title", self.document_id))


@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk] = field(default_factory=list)
    query: str = ""
    top_relevance: float = 0.0
    has_evidence: bool = False
    candidates: int = 0

    def evidence_block(self) -> str:
        blocks = []
        for index, chunk in enumerate(self.chunks, start=1):
            meta = chunk.metadata
            header = [f"[{index}] {meta.get('title', 'Unknown source')}"]
            if meta.get("publisher"):
                header.append(f"— {meta['publisher']}")
            locator = []
            if meta.get("category"):
                locator.append(str(meta["category"]))
            if meta.get("section"):
                locator.append(f"section: {meta['section']}")
            if meta.get("page"):
                locator.append(f"page {meta['page']}")
            if locator:
                header.append(f"({', '.join(locator)})")
            url_line = f"URL: {meta['url']}" if meta.get("url") else "URL: (curated, no URL)"
            blocks.append("\n".join([" ".join(header), url_line, f"Text: {chunk.text}"]))
        return "\n\n".join(blocks)

    def sources(self) -> list[dict[str, Any]]:
        out = []
        for index, chunk in enumerate(self.chunks, start=1):
            meta = chunk.metadata
            out.append(
                {
                    "n": index,
                    "id": chunk.document_id,
                    "title": meta.get("title", chunk.document_id),
                    "publisher": meta.get("publisher"),
                    "url": meta.get("url"),
                    "category": meta.get("category"),
                    "section": meta.get("section"),
                    "page": meta.get("page"),
                    "trust_level": meta.get("trust_level"),
                    "last_verified": meta.get("last_verified"),
                }
            )
        return out


class BM25Index:
    def __init__(self) -> None:
        self._ids: list[str] = []
        self._texts: list[str] = []
        self._metadatas: list[dict[str, Any]] = []
        self._tokens: list[list[str]] = []
        self._bm25 = None

    def _ensure(self) -> None:
        rows = vectorstore.all_documents()
        if self._bm25 is not None and len(rows) == len(self._ids):
            return
        from rank_bm25 import BM25Okapi

        self._ids = [row["id"] for row in rows]
        self._texts = [row["text"] for row in rows]
        self._metadatas = [row["metadata"] for row in rows]
        self._tokens = [tokenize(text) for text in self._texts]
        self._bm25 = BM25Okapi(self._tokens) if self._tokens else None

    def search(self, query_tokens: list[str], limit: int) -> list[tuple[str, float]]:
        self._ensure()
        if not self._bm25 or not query_tokens:
            return []
        scores = self._bm25.get_scores(query_tokens)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:limit]
        return [(self._ids[i], float(scores[i])) for i in ranked if scores[i] > 0]

    def row(self, chunk_id: str) -> tuple[str, dict[str, Any]] | None:
        self._ensure()
        try:
            index = self._ids.index(chunk_id)
        except ValueError:
            return None
        return self._texts[index], self._metadatas[index]

    def vocabulary(self) -> set[str]:
        """Every token that appears anywhere in the corpus."""
        self._ensure()
        return {token for tokens in self._tokens for token in tokens}


@lru_cache(maxsize=1)
def get_bm25() -> BM25Index:
    return BM25Index()


# Minimum common prefix for two words to count as the same term. English
# derivational variants share a long prefix: delete/deletion (5), deactivate/
# deactivation (9), track/tracking (5), secure/security (5). Five characters keeps
# those matches while avoiding accidental collisions such as access/account (3).
STEM_PREFIX = 5


def _terms_match(query_token: str, text_token: str) -> bool:
    if query_token == text_token:
        return True
    shorter = min(len(query_token), len(text_token))
    if shorter < STEM_PREFIX:
        return False
    return query_token[:STEM_PREFIX] == text_token[:STEM_PREFIX]


def _lexical_coverage(query_tokens: list[str], text: str) -> float:
    """Fraction of query terms present in the chunk, tolerating inflection.

    Exact matching alone under-counted: a user asks about "deactivate" while the
    document says "deactivation", so the chunk that actually answers the question
    scored 0.33 coverage and ranked below irrelevant ones. Prefix matching recovers
    the obvious morphological variants without pulling in a full stemming dependency.
    """
    if not query_tokens:
        return 0.0
    text_tokens = set(tokenize(text))
    matched = 0
    for token in query_tokens:
        if token in text_tokens or any(_terms_match(token, other) for other in text_tokens):
            matched += 1
    return matched / len(query_tokens)


def _jaccard(a: str, b: str) -> float:
    left, right = set(tokenize(a)), set(tokenize(b))
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


# Capitalised tokens that are ordinary English, platform names we cover, or
# question words. Anything else capitalised mid-sentence is treated as a named
# entity the user expects us to know about.
ENTITY_ALLOWLIST = frozenset(
    """i the a an and or but if then this that these those what which who whom whose when where
    why how is are was were be been being do does did have has had can could should would will
    may might must not no yes please tell explain give show me my our your their its it he she
    they we you there here also just about into from with without for on in at to of by as per
    internet web online digital privacy security data account app apps phone mobile android ios
    iphone google apple microsoft meta facebook instagram whatsapp chrome firefox safari edge
    india indian dpdp certin cisa nist gdpr act rules section chapter regulation policy notice
    iphone ipad mac macos windows linux browser cookies password passwords otp mfa vpn https
    file files photo photos camera microphone location email sim sms url website site page
    january february march april may june july august september october november december
    monday tuesday wednesday thursday friday saturday sunday""".split()
)

PROPER_NOUN = re.compile(r"\b[A-Z][A-Za-z0-9]*(?:[A-Z][A-Za-z0-9]*)*\b")

# "section 33", "s. 33", "sec 33" — an explicit structural reference. When a user
# names a section, the passage carrying that section must be in the evidence even if
# its embedding is unremarkable, which is exactly the case for dense statutory prose.
SECTION_REFERENCE = re.compile(r"\b(?:section|sec\.?|s\.)\s*(\d{1,3})\b", re.IGNORECASE)


def unknown_entities(query: str) -> list[str]:
    """Named entities in the query that never appear in the knowledge base.

    A question about a company or product the corpus has never seen cannot be
    answered from evidence, even when the surrounding words match a topic well.
    """
    vocabulary = get_bm25().vocabulary()
    if not vocabulary:
        return []

    candidates: list[str] = []
    for match in PROPER_NOUN.finditer(query):
        token = match.group(0)
        if len(token) < 3:
            continue
        lowered = token.lower()
        if lowered in ENTITY_ALLOWLIST:
            continue
        # Skip the first word of the sentence: it is capitalised by grammar.
        if match.start() == 0:
            continue
        candidates.append(token)

    missing = []
    for token in dict.fromkeys(candidates):
        lowered = token.lower()
        if lowered in vocabulary:
            continue
        # Split CamelCase and digits so "XYZBank" yields ["xyz", "bank"], and require
        # every part to be known before treating the name as covered.
        parts = [p.lower() for p in re.findall(r"[A-Z]+(?![a-z])|[A-Z][a-z]+|\d+", token)]
        if parts and all(part in vocabulary for part in parts):
            continue
        missing.append(token)
    return missing


def retrieve(
    query: str,
    *,
    top_k: int | None = None,
    final_k: int | None = None,
    min_score: float | None = None,
    per_document_cap: int = 2,
) -> RetrievalResult:
    settings = get_settings()
    top_k = top_k or settings.retrieval_top_k
    final_k = final_k or settings.retrieval_final_k
    min_score = settings.retrieval_min_score if min_score is None else min_score

    query = query.strip()
    if not query:
        return RetrievalResult(query=query)

    query_tokens = tokenize(query)
    provider = get_embedding_provider()
    query_vector = provider.embed_query(query)

    vector_hits = vectorstore.query(query_vector, n_results=max(top_k, final_k))
    bm25_hits = get_bm25().search(query_tokens, limit=top_k)

    merged: dict[str, RetrievedChunk] = {}
    vector_rank: dict[str, int] = {}
    bm25_rank: dict[str, int] = {}

    for rank, hit in enumerate(vector_hits):
        chunk = RetrievedChunk(
            id=hit["id"],
            text=hit["text"],
            metadata=hit["metadata"],
            vector_similarity=hit["similarity"],
        )
        merged[chunk.id] = chunk
        vector_rank[chunk.id] = rank

    bm25 = get_bm25()
    for rank, (chunk_id, score) in enumerate(bm25_hits):
        bm25_rank[chunk_id] = rank
        if chunk_id in merged:
            merged[chunk_id].bm25_score = score
            continue
        row = bm25.row(chunk_id)
        if row is None:
            continue
        text, metadata = row
        merged[chunk_id] = RetrievedChunk(
            id=chunk_id, text=text, metadata=metadata, bm25_score=score
        )

    if not merged:
        return RetrievalResult(query=query)

    k = settings.retrieval_rrf_k
    referenced_sections = {
        f"Section {number}" for number in SECTION_REFERENCE.findall(query)
    }

    for chunk in merged.values():
        rrf = 0.0
        if chunk.id in vector_rank:
            rrf += 1.0 / (k + vector_rank[chunk.id] + 1)
        if chunk.id in bm25_rank:
            rrf += 1.0 / (k + bm25_rank[chunk.id] + 1)
        chunk.rrf_score = rrf

        # Relevance must be an ABSOLUTE signal, because it gates scope and evidence.
        # A per-query normalised BM25 score (score / best_score_in_this_query) always
        # gives the top hit 1.0 whether or not anything was on topic -- that inflated
        # "best gaming laptop" to 0.73 and defeated the scope gate. Lexical coverage
        # (the fraction of query terms actually present) is comparable across queries,
        # and BM25 remains a candidate generator plus an RRF ranking input.
        chunk.lexical_coverage = _lexical_coverage(query_tokens, chunk.text)

        # A chunk missing from the dense top-k has vector_similarity = None: it was
        # not retrieved, which is not zero similarity. Counting it as zero for the
        # score is deliberate and safe because it must still earn its place through
        # lexical coverage -- that is how an exact-term match ("1930") surfaces even
        # when the embedding model found nothing.
        vector_score = chunk.vector_similarity or 0.0
        base = 0.6 * vector_score + 0.4 * chunk.lexical_coverage
        weight = TRUST_WEIGHT.get(str(chunk.metadata.get("trust_level", "unknown")), 1.0)
        chunk.relevance = min(1.0, base * weight)

        # A chunk matching a section the user named explicitly is promoted, because
        # statutory prose embeds poorly but a structural reference is unambiguous.
        if referenced_sections and str(chunk.metadata.get("section", "")) in referenced_sections:
            chunk.relevance = max(chunk.relevance, 0.9)

    # If a named section never became a candidate (dense and sparse both missed it),
    # fetch it directly. Retrieval cannot rely on similarity for an exact reference.
    covered = {str(c.metadata.get("section", "")) for c in merged.values()}
    for section in referenced_sections - covered:
        for row in vectorstore.get_where({"section": section}):
            if row["id"] in merged:
                continue
            merged[row["id"]] = RetrievedChunk(
                id=row["id"],
                text=row["text"],
                metadata=row["metadata"],
                lexical_coverage=_lexical_coverage(query_tokens, row["text"]),
                relevance=0.9,
            )

    ranked = sorted(
        merged.values(), key=lambda c: (c.relevance, c.rrf_score), reverse=True
    )

    selected: list[RetrievedChunk] = []
    per_doc: dict[str, int] = {}
    for chunk in ranked:
        if chunk.relevance < min_score and len(selected) >= final_k:
            continue
        if per_doc.get(chunk.document_id, 0) >= per_document_cap:
            continue
        if any(_jaccard(chunk.text, other.text) > 0.85 for other in selected):
            continue
        selected.append(chunk)
        per_doc[chunk.document_id] = per_doc.get(chunk.document_id, 0) + 1
        if len(selected) >= final_k:
            break

    top_relevance = max((c.relevance for c in ranked), default=0.0)
    best_vector = max((c.vector_similarity or 0.0 for c in ranked), default=0.0)
    has_evidence = len(selected) > 0 and (
        top_relevance >= min_score or best_vector >= min_score
    )

    return RetrievalResult(
        chunks=selected,
        query=query,
        top_relevance=round(top_relevance, 4),
        has_evidence=has_evidence,
        candidates=len(merged),
    )
