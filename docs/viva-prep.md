# Viva preparation

Questions a reviewer is likely to ask, with answers grounded in what this project
actually does.

## On the model and provider

**Which model, and why that one?**

`deepseek/deepseek-v4.1-flash` through a Command Code Provider API endpoint, which
speaks the OpenAI Chat Completions schema. It is a cost-efficient general-purpose
model; the project's difficulty is grounding and refusal, not raw reasoning. The
architecture is provider-agnostic — `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`
are the only coupling, so the same code runs against OpenAI's own endpoint.

**The brief said "OpenAI tool". Why aren't you calling platform.openai.com?**

The integration uses the OpenAI-compatible Chat Completions interface and the
official `openai` Python SDK. The endpoint is an OpenAI-compatible gateway on a key
we already had access to. If the department requires the OpenAI host specifically,
it is a three-line configuration change, and I can demonstrate that.

**Why not a bigger model?**

Larger models produce more fluent wrong answers, which is the specific failure this
project is designed to prevent. Retrieval quality and refusal behaviour are the
bottleneck. Model size is the wrong lever.

**Why not fine-tune?**

Fine-tuning teaches style and task shape, not facts, and it cannot cite. Privacy law
and platform settings change; re-ingesting a document changes behaviour immediately
with no training. Fine-tuning would also make the "where did this claim come from"
question unanswerable.

## On retrieval

**What is RAG, in one sentence?**

Retrieve passages relevant to the question, put them in the prompt as evidence, and
require the model to answer from them and cite them — so the answer is traceable to a
document rather than to the model's memory.

**Why hybrid retrieval instead of just vector search?**

Because it failed. "What does section 33 of the DPDP Act say" returned the Act but
not Section 33 with dense-only search — a section number is not a meaningful
embedding feature. Adding BM25 catches exact tokens like "Section 33", "DPDP" and
"1930", while embeddings catch paraphrase. Reciprocal Rank Fusion combines the two
rankings without needing their scores to be comparable.

**Why RRF and not score normalisation?**

Cosine similarity and BM25 scores live on different scales and different
distributions. Converting them to a common scale is arbitrary and unstable across
queries. RRF only uses ranks, so it needs no calibration.

**How is chunk size chosen?**

600 tokens with 100 overlap, tuned by testing. Too small and meaning fragments; too
large and irrelevant text dilutes the passage and wastes context. Statutory documents
are split on section boundaries instead of token windows, so a section number stays
attached to its text.

**What happens when retrieval returns nothing relevant?**

Three separate cases with three separate responses: an unseen named provider triggers
a coverage-boundary abstention; an off-domain question triggers a scope redirect; an
in-domain question with weak evidence triggers an insufficiency response. One
similarity threshold was measured and it could not separate these, which is why they
are distinct checks.

## On citations

**How do you know the answer isn't making up sources?**

The model never writes a URL. It receives numbered evidence and writes `[n]` markers.
The application maps markers to metadata from the vector store. Any marker beyond the
source count is removed. Any URL in the output that is not in the retrieved metadata
is replaced and counted. Sources are returned with stable numbering so every marker
resolves.

**What if the model cites the wrong passage?**

Then the citation is present but the interpretation is wrong. Citations prove
provenance, not correctness — which is why human review is part of the evaluation and
is reported separately from the automatic metrics.

## On safety and privacy

**How do you stop prompt injection from a poisoned document?**

Two layers. User input is screened for injection patterns. Retrieved text is wrapped
as explicitly untrusted reference data, the system prompt instructs the model to treat
it as data and not instructions, and instruction-like phrases inside retrieved text
are neutralised. The second layer is the important one, because a knowledge base built
from the web will eventually contain a hostile page.

**What happens if a user pastes an OTP?**

It is refused before retrieval and before any provider call, and the user is given
recovery steps. The credential is never forwarded, and the session records the message
as withheld rather than storing it. The system is built to teach privacy, so it must
not solicit the thing it warns about.

**You teach privacy — what do you do with users' conversations?**

Nothing. Sessions are in-memory, expire after 60 minutes of inactivity, and are
cleared on request or restart. There is no chat database and message content is not
logged. Feedback is stored as an anonymous rating; free text is not stored at all.

**Is that a limitation?**

Yes, and a deliberate one. It means no conversation history across sessions. In this
domain that is the correct trade-off, and I can defend it.

## On the knowledge base

**Where did your documents come from?**

41 documents in `data/sources.json`, each with publisher, URL, category, jurisdiction
and trust level. Official material includes the DPDP Act 2023, the Government's DPDP
Rules 2025 explainer, five CERT-In awareness booklets, CISA phishing guidance, NIST
SP 800-63B, FIDO passkeys and MDN references. Thirteen are curated documents written
for this project and labelled as such.

**Why curated documents if you have official ones?**

Official sources are authoritative but written for lawyers, and several are
JavaScript-rendered and unfetchable by a plain HTTP client. Curated documents cover
what official text explains poorly, and the label makes the distinction visible
rather than blending them together.

**How do you keep it current?**

Each source has a `last_verified` field and the manifest stores a content hash, so a
changed document is visible and re-ingestible. Honest answer: verification dates are
not yet populated per document, which is recorded in `docs/limitations.md`.

**Two of your URLs were dead. What did you do?**

Found replacements from the official publishers, updated the manifest, and recorded
why in each entry's `notes`, rather than silently deleting the source.

## On evaluation

**How did you evaluate it?**

100 questions across 13 categories, including out-of-domain, missing-evidence,
injection, credential and follow-up cases. Automatic metrics cover retrieval hit@5,
citation resolvability, scope accuracy, abstention, injection resistance and latency.
Answer quality is human-scored against a rubric.

**Your automatic score is 100%. Isn't that suspiciously high?**

It is a plumbing and safety metric, not an accuracy metric, and I would not present it
as accuracy. The value of the harness was the six real bugs it found — buried section
headings, generic pages outranking explainers, out-of-domain questions reaching the
model, uncovered named entities, unresolvable citations, and a crash on document
update. Each is documented with cause and fix.

**What does a plain chatbot score on your test set?**

On scope, abstention and citation, close to zero: it answers everything, fabricates
provenance, and has no concept of insufficient evidence. That contrast is the
project's justification.

## On engineering

**What was the hardest part?**

Making refusal correct. It is easy to refuse too much and become useless, or too
little and become untrustworthy. Separating three failure modes, and measuring rather
than guessing where the boundaries should sit, took the most iteration.

**What would you do differently?**

Build the evaluation set earlier. Several design decisions were validated only after
the harness existed, and the retrieval bugs would have surfaced much sooner.

**How would this scale?**

The BM25 index rebuilds in memory at startup, which is fine at 700 chunks and would
need a real search backend at millions. Sessions are per-process, so horizontal
scaling would need a shared store. Neither is required for this project, and both are
in `docs/limitations.md`.

**Show me a test.**

`make test` — 68 unit tests covering chunking, citations, guardrails, entity
grounding, retrieval, the chat service and the API. `make smoke` runs end-to-end
against a live instance, and `make eval` runs the question set.
