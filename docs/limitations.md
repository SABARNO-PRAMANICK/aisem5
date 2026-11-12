# Limitations

Stated plainly, because a project that claims no limits is not credible.

## Scope

The assistant covers digital privacy, permissions, tracking, account security,
cyber awareness, data protection, AI privacy, and India's DPDP Act. It does not
answer unrelated questions, and it says so rather than quietly failing.

The knowledge base is bounded: 41 documents. A question naming a provider that is
not in it is refused rather than answered from general knowledge. This is a
deliberate trade-off — a bounded assistant that abstains is more useful in a privacy
context than one that sounds confident about an app it has never seen.

## Legal accuracy

The DPDP Act, 2023 and the DPDP Rules, 2025 are being brought into force in stages.
Some provisions may not be commenced, and the Rules set out practical detail such as
timelines. The assistant is instructed to distinguish provisions in force from
proposed ones and to say when jurisdiction matters, but **it is not a lawyer and its
output is not legal advice**. For any real situation, read the official text and
consult a professional.

The Rules explainer in the knowledge base is a Government summary, not the gazette
text. It is marked as such in the manifest.

## Knowledge base currency

Privacy documentation changes frequently — platform settings, menu names, and policy
wording. Sources carry a `last_verified` field that is currently unset, meaning
verification dates have not been recorded per document. Before quoting a specific
setting, the reader should check the linked official page.

Two limitations in fetching:

- Several official pages (MeitY document pages, Instagram Help, Mozilla Support,
  cybercrime.gov.in) are JavaScript-rendered and return no text to a plain HTTP
  fetch. They are marked `manual` in the manifest, and curated documents cover the
  topics.
- Two URLs in the original source list were already dead when the project was built.
  They were replaced and the reason is recorded rather than silently removed.

## Retrieval

Hybrid retrieval is strong but not perfect. Known weak cases:

- **Fixed context budget.** Only five chunks are passed to the model. When several
  relevant passages live in one authoritative document, the cap and the budget can
  exclude the most precise one. Concretely: the DPDP Act defines "personal data
  breach" in Section 2, but that definitions chunk ranks seventh for the question,
  so the answer was a correct practical explanation without the statutory definition
  (the model said so rather than inventing one). Raising `RETRIEVAL_FINAL_K` fixes
  this case at the cost of more context per request.
- **Page-boundary fragmentation in non-statute PDFs.** Statute sections are re-joined
  across pages; ordinary PDFs still chunk per page, so a sentence spanning a page
  break can be split.
- **Gazette formatting.** Marginal notes and running headers are filtered by font
  size for statutory PDFs. Inline column artifacts can still appear in other
  two-column government PDFs.
- Questions that require joining facts across many documents. Retrieval returns
  passages, not a synthesis across the whole corpus.
- Very short or fragmentary queries ("and on android?") rely on conversation
  context, which is capped at 8 turns plus a summary.
- Vocabulary mismatch when the user uses terminology absent from every document.
  Prefix matching (`delete`/`deletion`, `deactivate`/`deactivation`) covers common
  inflections but is not a full stemmer.
- Local embeddings (`bge-small-en-v1.5`) are English-focused. Mixed-language
  questions, including Hinglish, will retrieve less well than English ones.

## Generation

- The model can still misread a passage. Citations prove provenance, not
  interpretation; a cited sentence can be a misreading of the source.
- The model may over- or under-cite. Under-citation is partly corrected by returning
  the full source set, but a claim made without a marker is not automatically caught.
- **Reasoning tokens share the output budget.** The configured model spends part of
  its completion allowance on internal reasoning before emitting visible text. At a
  800-token budget this truncated answers mid-sentence with
  `finish_reason: "length"`; the default is now 2500, and truncation is reported in
  the response metadata (`truncated`, `finish_reason`) rather than silently passing
  as a complete answer. If you switch models, re-check this: a non-reasoning model
  needs far less headroom.
- Generation takes several seconds for a styled multi-section answer (measured
  8–10 s including retrieval), so the interface streams tokens rather than blocking.
- Answers are capped in length, so complex multi-part questions may be compressed.
- Responses are not audited for factual correctness automatically; human review is
  required, as described in `docs/evaluation.md`.

## Security and privacy posture

Implemented: credential detection before any provider call, injection screening,
rate limiting, message length limits, in-memory sessions with a TTL, no message
content in logs, and an optional zero-data-retention header.

Not implemented, and therefore not claimed:

- Authentication and per-user accounts. Sessions are opaque ids, not identities.
- Encryption at rest for the local vector store. It contains public documents, not
  user data, but it is not encrypted.
- DDoS protection or production-grade WAF. Rate limiting is per-process and
  in-memory, so it resets on restart and does not coordinate across instances.
- A formal privacy impact assessment, audit logging, or data-retention policy beyond
  in-memory sessions.
- Zero-data-retention depends on the upstream provider having a ZDR-capable route
  for the chosen model; the header fails closed rather than silently falling back,
  but the mode is off by default.

## Evaluation

The 100-question set was written by the author, covers the domain deliberately, and
is not a statistically representative sample of real user questions. The 100%
automatic result measures retrieval plumbing and safety behaviour, not answer
quality. Answer correctness requires the human rubric and is reported separately.

## Operational

- Single-process, local deployment. No horizontal scaling, queue, or caching layer.
- BM25 index is rebuilt in memory at startup from the vector store; fine at ~700
  chunks, and would need a real search engine at a much larger scale.
- No streaming resilience beyond a single request: a dropped connection loses the
  in-flight answer, though the session remains usable.
- The local toolchain is installed inside the project directory rather than
  system-wide, so a fresh clone needs `make setup` before anything runs.
