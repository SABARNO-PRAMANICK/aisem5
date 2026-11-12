# Architecture

## Request path

```mermaid
flowchart TD
    A["React UI"] -->|"POST /api/chat/stream"| B["FastAPI router"]
    B --> C{"Rate limit"}
    C -->|"exceeded"| C1["429 with Retry-After"]
    C -->|"ok"| D{"Message checks"}

    D -->|"credential detected"| D1["Refuse + recovery steps<br/>(no provider call)"]
    D -->|"injection pattern"| D2["Refuse + explain<br/>(no provider call)"]
    D -->|"too long"| D3["Ask to shorten"]
    D -->|"clean"| E["Hybrid retrieval"]

    E --> F["Chroma dense search"]
    E --> G["BM25 sparse search"]
    F --> H["RRF fusion"]
    G --> H
    H --> I["Trust weighting"]
    I --> J["MMR + per-document cap"]
    J --> K{"Evidence gate"}

    K -->|"unknown named entity"| K1["Abstain: provider not covered"]
    K -->|"no vocabulary, low score"| K2["Redirect: out of scope"]
    K -->|"in domain, no evidence"| K3["Abstain: insufficient evidence"]
    K -->|"evidence found"| L["Prompt assembly"]

    L --> M["System prompt<br/>+ evidence as untrusted data<br/>+ conversation history"]
    M --> N["LLM (OpenAI-compatible)"]
    N --> O["Citation validation"]
    O --> P["Strip unknown markers<br/>strip unverified URLs"]
    P --> Q["Answer + sources from metadata"]
    Q --> R["Session append"]
```

## Why hybrid retrieval

Two retrieval systems with different failure modes:

- **Dense (embeddings)** matches meaning. It finds "how do I lock down my phone"
  against a passage about "device security settings". It blurs exact tokens:
  "DPDP" and "DPD" sit close together, "Section 33" is not special.
- **Sparse (BM25)** matches tokens. It nails "Section 33", "HTTP 403", "1930",
  "DPDP". It fails on paraphrase and wording differences.

Reciprocal Rank Fusion combines the two rankings without needing their scores to be
comparable, which they are not. Each document contributes `1/(k + rank)` per system
and the contributions are summed.

A raw cosine score is a weak relevance signal on its own. Final ranking is
`0.6 × dense similarity + 0.4 × lexical coverage`, multiplied by a small
trust weight so a purpose-written explainer can outrank a sprawling corporate
policy page that merely shares vocabulary.

Coverage is the fraction of query terms present in the chunk, and it tolerates
inflection by matching on a five-character prefix (`deactivate`/`deactivation`,
`delete`/`deletion`). Both inputs are **absolute** — comparable across queries —
because the resulting score gates the scope and evidence decisions. A per-query
normalised score cannot do that: it makes the best of any set look excellent.

### Explicit structural references

When a question names a section — "what does section 33 say" — similarity is the
wrong tool. Dense embeddings handle statutory prose poorly, so the chunk carrying
that section may never rank. Retrieval parses the reference and:

1. promotes any candidate whose `section` metadata matches, and
2. fetches the section directly from the store when it was not a candidate at all.

This is why the citation can name "Section 33" and quote its actual text rather than
a summary that happens to mention penalties.

## Chunking

Chunks are built from blocks that share a section and page, prefixed with
`title — section` so a fragment remains interpretable out of context. Splits are
token-based (default 600 tokens, 100 overlap) and cut at a sentence boundary when
one is available in the final 40% of the window.

Statutory PDFs get special handling. Gazette layout puts `33. (1) If the Board…`
at the start of a line; the PDF loader detects that pattern, splits on it, and
labels each block `Section 33`. Without this, exact section lookups failed because
the heading was buried mid-chunk.

## Citation contract

The model is told to cite with `[n]` markers only, matching the numbered evidence
blocks. It never sees the responsibility of writing a URL.

1. Retrieved chunks are numbered 1..k and passed with their metadata.
2. The answer is scanned for markers.
3. Markers beyond the source count are removed.
4. Any URL in the answer that is not in the retrieved metadata is replaced with
   `(see cited source)` and counted in the response metadata.
5. Sources returned to the client keep their original numbering, so `[2]` always
   resolves even if the answer only used `[1]`.

## Evidence gate

Retrieval always returns *something*; the question is whether to use it. Three
distinct failure modes need three distinct responses:

| Situation | Detection | Response |
|---|---|---|
| Named provider not in the corpus | Capitalised token absent from corpus vocabulary | Abstain, explain the coverage boundary |
| Unrelated question sharing vocabulary | No domain terms in the question and relevance below threshold | Redirect to scope |
| In-domain question the corpus does not answer | Domain terms present, evidence weak | Abstain, suggest rephrasing |

Collapsing these into one similarity threshold produced bad behaviour in both
directions during development, which is why they are separate.

## Sessions

In-memory only, keyed by an opaque id, with a 60-minute TTL, a cap on concurrent
sessions, and a turn limit. Beyond the limit, older turns are folded into a rolling
summary rather than dropped silently, so a follow-up still resolves.

This is a deliberate privacy choice: the assistant teaches privacy and should not
retain conversations. There is no database of chats.

## Provider boundary

`backend/core/llm.py` is the only module that knows about a provider. It
constructs an `AsyncOpenAI` client with `base_url`, `api_key` and an optional
`x-cmd-zdr: 1` header, and normalises usage. Everything above it deals in
`messages` and text.

## Ingestion provenance

Every ingestion writes to `data/manifests/ingestion_manifest.json`: content hash,
chunk count, source path, embedding model, and the source's publisher, URL and
trust level. Re-ingestion compares hashes, so unchanged documents are skipped and
changed ones replace their chunks (stale chunk ids are deleted). The manifest is
what `/api/sources` serves and what a citation ultimately traces back to.
