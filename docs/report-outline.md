# Report outline

Maps the project to the sections of a typical mini-project report. Each entry names
the artefact to reference.

## 1. Introduction

- Problem: people do not understand what their apps collect, and generic chatbots
  answer confidently without evidence.
- Domain chosen: digital privacy awareness.
- Objective: an assistant that answers within a bounded domain, cites official
  sources, and refuses when evidence is insufficient.
- Reference: `README.md`, first section.

## 2. Literature and background

- RAG as an alternative to fine-tuning for knowledge-intensive tasks.
- Hybrid retrieval: dense semantic search plus sparse lexical search, fused with
  Reciprocal Rank Fusion; why the two failure modes are complementary.
- Grounded generation and citation verification; abstention as a first-class
  behaviour rather than a failure.
- Prompt injection against retrieval-augmented systems, and treating retrieved
  content as untrusted data.
- Reference: `docs/methodology.md`.

## 3. System design

- Architecture diagram and request path.
- Component responsibilities: guardrails, sessions, retrieval, prompts, LLM client,
  citations.
- Ingestion pipeline as a separate, repeatable path.
- Reference: `docs/architecture.md` (contains the mermaid diagram).

## 4. Implementation

- Tech stack and why: FastAPI, React, ChromaDB, fastembed, BM25.
- Model integration through an OpenAI-compatible interface; provider as
  configuration.
- Chunking strategy, including the statute-section handling.
- Citation contract: numbered evidence, marker resolution, URL stripping.
- Evidence gate: three refusal modes and why one threshold was insufficient.
- Guardrails: credential detection, injection screening, rate limiting, length
  limits.
- Sessions: in-memory, TTL, rolling summary.
- Reference: `backend/`, and `docs/architecture.md`.

## 5. Knowledge base

- Manifest-driven, provenance for every document.
- 41 documents across categories; official vs curated, with the distinction
  preserved in metadata.
- Fetch verification and the two dead URLs that were replaced.
- JS-rendered pages that cannot be fetched, and how the gap is covered.
- Reference: `data/sources.json`, `data/curated/`, `data/manifests/`.

## 6. Evaluation

- Test set design: 100 questions, 13 categories, adversarial cases included.
- Automatic metrics and results.
- **Six real bugs found by measurement**, each with symptom, cause and fix. This is
  the section that shows engineering rather than assembly.
- What the metrics do not prove.
- Reference: `docs/evaluation.md`, `reports/`.

## 7. Results and discussion

- What works: grounded answers, working citations, correct refusals, follow-ups.
- What is weaker: cross-document synthesis, fragmentary queries, non-English.
- Comparison against a bare model call, if a reviewer asks for a baseline: a plain
  chatbot produces fluent answers with no provenance and no refusal behaviour.
- Reference: `docs/evaluation.md`, `docs/limitations.md`.

## 8. Limitations and future work

- Limitations as written in `docs/limitations.md`.
- Future work: authentication and per-user sessions; a reranker; multilingual
  embeddings; a proper search backend; human-scored evaluation at larger scale;
  deployment with secrets management.

## 9. Ethics and privacy

- Minimal retention, no content logging, credential refusal, untrusted-document
  handling, honest legal boundaries, labelled curated sources.
- Reference: `docs/ethics.md`.

## 10. Conclusion

- The engineering claim: grounding, citation and refusal are the substance; the
  model is interchangeable.
- Reference: `README.md` and `docs/methodology.md`.

## 11. References

Every knowledge-base source, with publisher and URL, is in `data/sources.json`.
Export it to build the bibliography:

```bash
python -c "
import json, pathlib
d = json.loads(pathlib.Path('data/sources.json').read_text())
for s in d['sources']:
    if s.get('url'):
        print(f\"- {s['publisher']}. *{s['title']}*. {s['url']}\")
"
```

## Appendices

- **A. API reference:** `/docs` on a running instance.
- **B. Evaluation CSV:** `reports/eval_*.csv`.
- **C. Screenshots:** capture the five demo scenarios.
- **D. Source inventory:** `GET /api/sources`.
- **E. Test evidence:** `make test`, `make lint`, `make smoke` output.
