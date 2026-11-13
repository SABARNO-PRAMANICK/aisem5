# PrivacyPal — AI-Powered Digital Privacy Awareness Chatbot

A domain-specific conversational assistant that answers questions about digital
privacy, app permissions, tracking, account security, cybersecurity awareness,
personal data protection, AI privacy, and India's Digital Personal Data Protection
Act, 2023 — with a citation for every claim.

Built as a semester mini project for the AI domain, under the subject brief
"Using OpenAI Tool, Develop a Chatbot".

---

## What makes this more than a chatbot wrapper

| Concern | How it is handled |
|---|---|
| Fabricated facts | Answers are grounded in retrieved passages from a curated knowledge base, and the system prompt requires `[n]` citations |
| Fabricated links | URLs and source metadata are attached from retrieval metadata, never from generated text. Unverified URLs in the output are stripped and reported |
| Off-topic answers | Out-of-domain questions are redirected instead of answered |
| Confidently wrong answers | If evidence is missing, or the user names a provider the corpus has never seen, the bot abstains and says why |
| Weak retrieval on exact terms | Hybrid retrieval (dense vectors + BM25) fused with Reciprocal Rank Fusion, so "DPDP", "Section 33" and "1930" match as well as paraphrases |
| Prompt injection | Retrieved documents are wrapped as untrusted data; user input is screened for injection patterns |
| Credential leakage | OTPs, passwords, keys, card and ID numbers are detected and refused **before** any provider call |
| Privacy theatre | Conversations are in-memory only with a TTL, message content is not logged, and an optional zero-data-retention header is supported |

## Architecture

```
React (Vite + TypeScript + Tailwind)
   │  POST /api/chat        POST /api/chat/stream (SSE)
   ▼
FastAPI
   ├── guardrails   rate limit · length · credential detection · injection screening
   ├── sessions     in-memory, TTL, rolling summary, turn cap
   ├── retrieval    Chroma (dense) + BM25 (sparse) → RRF → trust weighting → MMR
   ├── prompts      grounded system prompt with an [n] citation contract
   ├── llm          openai SDK → OpenAI-compatible endpoint
   └── citations    [n] markers → real titles/URLs, invented URLs stripped
   ▼
ChromaDB (persistent)  +  BM25 index  ←  built by scripts/ingest.py
```

Ingestion is a separate, repeatable path:

```
data/sources.json → scripts/fetch_sources.py → data/raw/**
                              │
                 loaders (PDF · HTML · DOCX · MD · TXT)
                              ▼
                    chunker (section-aware, token windows)
                              ▼
        embeddings → ChromaDB → data/manifests/ingestion_manifest.json
```

## The model

The backend speaks the **OpenAI Chat Completions schema**, so the provider is a
configuration detail rather than a code dependency.

```env
LLM_BASE_URL=https://api.commandcode.ai/provider/v1
LLM_MODEL=deepseek/deepseek-v4.1-flash
COMMAND_CODE_API_KEY=<your key>
```

Swapping to `https://api.openai.com/v1` with an OpenAI model is a three-variable
change. The Provider API serves chat completions but **not** embeddings, so
embeddings run locally with `fastembed` and `BAAI/bge-small-en-v1.5` (CPU, ONNX,
no PyTorch, no cost). An OpenAI embeddings implementation exists behind
`EMBEDDING_PROVIDER=openai`.

> **Note on the configured model.** `deepseek/deepseek-v4.1-flash` is a reasoning
> model: it spends part of the `max_tokens` budget on internal reasoning before
> emitting visible text. `LLM_MAX_OUTPUT_TOKENS` is therefore set to 2500, not 800 —
> at 800 the answer was cut off mid-sentence with `finish_reason: "length"`. The
> response reports `truncated` and `finish_reason` so this can never fail silently.
> A full styled answer takes roughly 8–10 seconds, which is why the UI streams.

## Quickstart

```bash
cp .env.example .env          # add your API key
make setup                    # Python venv + frontend dependencies
make check                    # verify key, endpoint, model, index
make fetch                    # download and verify sources
make ingest                   # extract, chunk, embed, index
make dev                      # API :8000 + UI :5173
```

Open http://localhost:5173.

Every other target is listed by `make`.

### Offline or credit-free operation

```bash
LLM_MODE=cache make dev
```

`cache` mode replays answers recorded in `tests/fixtures/llm_cache`. Record real
ones with your key first:

```bash
python scripts/record_fixtures.py          # uses the live model
python scripts/record_fixtures.py --force  # re-record after changing the prompt
```

The cache key covers the question *and* the retrieved evidence, so an answer can
never be replayed against different source material.

## Knowledge base

41 documents, ~720 chunks. Eight categories: `laws`, `cyber`, `accounts`,
`platforms`, `browser-web`, `ai-privacy`, `data-protection`, `incidents`,
plus `concepts`.

Sources are recorded in `data/sources.json` with publisher, URL, category,
jurisdiction, trust level and verification notes. Official material includes the
DPDP Act 2023, the Government's DPDP Rules 2025 explainer, five CERT-In awareness
booklets, CISA phishing guidance, NIST SP 800-63B, FIDO passkeys, MDN web
references, and platform privacy documentation.

Thirteen documents under `data/curated/` are written for this project and marked
`trust_level: curated`. They cover concepts that official pages explain poorly or
from a legal-drafting angle: what permissions actually grant, what can still be
inferred without location, fingerprinting, the limits of private browsing, first
ten minutes after an OTP leak, and a plain-language DPDP summary.

`make fetch` reports anything that has moved rather than failing silently — two
original URLs were already dead when this was built, and the manifest records why
they were replaced.

## Evaluation

`make eval` runs 100 questions across 13 categories, including out-of-domain
questions, missing-evidence questions, prompt injection, credential handling, and
follow-ups. It writes a scored CSV and a Markdown summary to `reports/`.

Results with real model generation (100 live calls):

```
Overall            100/100 (100.0%)
Retrieval hit@5     90/90  (100.0%)
Dropped citations   0
Truncated answers   0
Refused in-domain   0
Retrieval p50/p95   138 ms / 203 ms
Generation p50/p95  7.3 s / 10.8 s
```

`make eval` without `--live` computes the same retrieval, scope, abstention and
injection metrics with generation stubbed, so regressions can be checked without
spending credits. Running both matters: the live pass found a citation-stripper bug
that the stubbed pass could not reproduce.

Answer correctness still needs human scoring in the CSV — the rubric is in
`tests/eval/rubric.md`, and `docs/evaluation.md` explains what the automatic
metrics do and do not prove.

A structured first pass is recorded in `reports/review_*.md`: mean **4.81/5**,
median 5.0, distribution 84×5, 13×4, 3×3, 0×2, 0×1. It is explicitly labelled as an
assistant review, not human verification — re-score the low rows and say who reviewed
them before quoting a number.

### Scoring answers against the rubric

```bash
make eval-live                                   # generate answers
# write reports/review_scores.json: {"q001": {"score": 5, "note": "..."}, ...}
make review                                      # annotate the CSV + summary
```

`scripts/apply_review.py` fills `answer_score` and `notes`, writes a per-category
summary and lists the lowest-scoring answers so a reviewer checks those first. Its
output is labelled as a first-pass review, never as human verification — state who
reviewed the answers when you quote an accuracy figure.

## API

```
POST   /api/chat                     buffered JSON answer
POST   /api/chat/stream              SSE: session → sources → token* → done
GET    /api/health                   provider + index status
GET    /api/config                   scope, suggestions, notices
GET    /api/sources                  knowledge-base inventory
DELETE /api/session/{id}             clear a conversation
POST   /api/feedback                 anonymous rating (no free text stored)
```

Interactive docs at http://localhost:8000/docs.

## Project layout

```
backend/
  main.py config.py schemas.py
  api/        chat · meta
  core/       llm · embeddings · vectorstore · bm25_index · retrieval
              prompts · chat_service · citations · guardrails · sessions
  ingestion/  loaders · chunker · manifest · pipeline
frontend/src/
  api/client.ts hooks/useChat.ts components/*.tsx
scripts/      check_provider · fetch_sources · ingest · query_cli
              record_fixtures · run_eval · smoke_test · backup
tests/        unit tests · eval/questions.jsonl · eval/rubric.md
docs/         architecture · methodology · evaluation · limitations
              ethics · demo-script · viva-prep · report-outline
data/         sources.json · curated/ · raw/ · processed/ · manifests/
```

## Verification

```bash
make test     # 99 unit tests
make lint     # ruff
make smoke    # end-to-end against a running API
make eval     # 100-question evaluation
make check    # provider, plan, model, index
```

## Limitations

- Educational information, not legal advice. The DPDP Act and its Rules are being
  commenced in stages, so provisions are described with that caveat.
- The knowledge base is deliberately bounded. Questions about providers it does
  not cover are refused rather than guessed.
- Local embeddings are strong for English; mixed-language questions will retrieve
  less well.
- Several official pages are JavaScript-rendered and cannot be ingested by a plain
  HTTP fetch. The manifest marks those as `manual` and the curated documents cover
  the gap.
- The application cannot access, scan, or modify any account or device, and never
  asks for credentials.

## Documentation

**`docs/RUN-AND-DEMO.md`** — how to run the app and demonstrate it, with an offline
fallback if the network fails. Start here.

`docs/report-outline.md` maps the code to the sections of a project report.
`docs/demo-script.md` is the five-scenario demonstration, and `docs/viva-prep.md`
anticipates the questions a reviewer is most likely to ask.
