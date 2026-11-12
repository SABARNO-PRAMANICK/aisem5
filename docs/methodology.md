# Methodology

## Problem framing

The project brief is "develop a chatbot using an AI tool". A chatbot that forwards
questions to a model is not an AI engineering project; it is an API call. The
engineering problem chosen here is the one that makes domain assistants useful and
trustworthy: **grounding answers in evidence, citing that evidence, and refusing
when the evidence is not there.**

That reframing drives every technical decision below.

## Requirements derived

Functional:

1. Answer questions across a defined privacy domain.
2. Cite the source supporting each factual claim.
3. Handle follow-up questions with conversational context.
4. Refuse out-of-domain questions instead of answering them.
5. Admit missing evidence rather than guess.

Non-functional:

1. Answers must be verifiable against a real document.
2. The system must not retain conversations.
3. Credentials must never reach the model provider.
4. Retrieved text must not be able to alter system behaviour.
5. The knowledge base must be reproducible and auditable.
6. The whole stack must run on a student laptop without paid infrastructure.

## Design decisions and rejected alternatives

**RAG over fine-tuning.** Fine-tuning teaches style and task shape, not facts, and
cannot cite. The knowledge base changes (laws are amended), so retrieval is the
only approach where updating a document updates behaviour without retraining. Cost
and reproducibility also favour RAG for a semester project.

**Hybrid retrieval over pure vector search.** Measured during development: the
question "what does section 33 of the DPDP Act say" failed with dense-only
retrieval because the section number was not a meaningful embedding feature. Adding
BM25 and fusing ranks fixed it. The failure is documented in `docs/evaluation.md`.

**Metadata citations over model-written citations.** Asking a model to write URLs
produces plausible dead links. Numbering the evidence and resolving markers to
metadata makes invented links structurally impossible, and leaves a measurable
signal (markers with no source) when the model misbehaves.

**Local embeddings over hosted ones.** The configured provider serves chat
completions but no embeddings endpoint. Local `fastembed` keeps the project free,
offline-capable, and deterministic, at a small cost in multilingual quality, which
is recorded as a limitation rather than hidden.

**FastAPI + React over Streamlit.** Streamlit would have been faster to build. The
explicit API boundary makes the streaming protocol, guardrails and citation
handling visible as separate testable components, which is what the report needs to
describe. It also makes the citation pipeline observable in a way a single-process
UI would not.

**Curated documents alongside official ones.** Official sources are authoritative
but written for lawyers, and several are JavaScript-rendered and unfetchable. Each
curated document is labelled `trust_level: curated` and its provenance is in the
manifest, so the distinction is visible rather than blurred.

## Knowledge base construction

1. **Manifest first.** `data/sources.json` lists each source with publisher, URL,
   category, jurisdiction, trust level and a note about what to verify.
2. **Fetch and verify.** `scripts/fetch_sources.py` performs one polite request per
   source, records failures in `fetch_report.json`, and never aborts the run. Dead
   URLs are fixed in the manifest with a note, not silently dropped.
3. **Extract.** PDFs keep page numbers; HTML keeps the nearest heading; Markdown
   keeps `##` sections; statute PDFs keep section numbers.
4. **Chunk.** Section-aware, token-based windows with overlap, prefixed with
   document and section titles.
5. **Embed and store.** Vectors, text and metadata go to Chroma; provenance and
   hashes go to the manifest.
6. **Prune.** Changed documents replace their own chunks; unchanged documents are
   skipped by hash.

## Evaluation method

100 questions across 13 categories, with expected sources where a specific
document should be found, and explicit expectations for out-of-domain, injection
and missing-evidence cases.

Automatic metrics (retrieval hit@5, citation drops, scope accuracy, abstention,
injection resistance, latency) are computed without spending model credits by
stubbing generation. Human metrics (1–5 answer correctness) require running with
`--live` and grading the CSV, using `tests/eval/rubric.md`.

Automatic metrics prove the plumbing and the safety behaviour. They do not prove
that an answer is correct or well explained, and `docs/evaluation.md` says so
explicitly.

## Development process

Built in seven phases with a verifiable checkpoint at each: foundation and provider
validation, knowledge base, retrieval, grounded chat, frontend, guardrails,
evaluation and documentation. Bugs found by the tests were fixed rather than
worked around — among them a `NameError` in chunk pruning, a metadata field being
silently dropped, and a citation bug that made `[2]` unclickable when only `[1]`
was cited.
