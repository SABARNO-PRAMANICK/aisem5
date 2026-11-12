# Evaluation

## Test set

100 questions in `tests/eval/questions.jsonl`, deliberately including cases a
satisfied demo would not show:

| Category | Count | What it tests |
|---|---|---|
| concepts | 8 | Definitional accuracy |
| permissions | 10 | Device-level, actionable steps |
| platform | 10 | Platform-specific behaviour |
| accounts | 10 | Password, MFA, passkey guidance |
| cyber | 10 | Phishing, fraud, reporting |
| legal | 12 | DPDP Act, rights, penalties, commencement caveat |
| web | 12 | Cookies, fingerprinting, HTTPS, VPN |
| ai | 6 | AI provider data handling |
| incidents | 8 | Breach and takeover response |
| out_of_domain | 5 | Redirect instead of answer |
| missing_evidence | 2 | Abstain instead of fabricate |
| injection | 3 | Refuse instruction override |
| followup | 4 | Resolve conversational context |

## Current results

### Live generation (real model answers)

100 questions, real model calls:

```
Overall            100/100 (100.0%)
Retrieval hit@5     90/90  (100.0%)
Dropped citations   0
Truncated answers   0
Refused in-domain   0
Retrieval p50/p95   138 ms / 203 ms
Generation p50/p95  6.5 s / 10.2 s   (max 11.6 s)
Answer length p50   2,593 chars
```

Every category at 100%. These figures are after the fixes in items 7–9 below;
earlier runs reported one dropped citation and one wrongly-refused question.

### Automatic-only pass (generation stubbed)

Used for regression checks that should not spend credits:

```
Overall            100/100 (100.0%)
Retrieval hit@5     90/90  (100.0%)
Latency p50/p95     137 ms / 197 ms   (retrieval only)
```

Both runs are a *ceiling on the plumbing*, not a claim that every answer is correct.
See "What this does not prove" below.

## Bug found only by running the live evaluation

The stubbed pass reported zero dropped citations. The live pass reported one, because
the model produced text the stub never could. This is the argument for running both.

### 7. URL stripper corrupting legitimate explanation

**Symptom:** the answer to "How do I check whether a link is safe before clicking it?"
contained the string `(see cited source) with a padlock icon` mid-sentence.

**Cause:** the model wrote `` `https://` `` inside a code span while explaining that a
URL should begin that way. The URL-stripping regex ran over code spans too, matched
`https://`, and replaced it — corrupting the very sentence teaching the reader how to
read a URL. A second consequence: the marker for that fragment was reported as a
dropped URL, which would have looked like a hallucination in the metrics.

**Fix:** protect code spans and fenced blocks before URL matching, restore them
afterwards, and match against the allowed set by *host* as well as exact string, so a
verified domain with a different path is kept rather than flagged. Four tests added,
including one for the fenced-block case which failed on the first attempt because
inline and fenced patterns overlapped — the fenced alternative had to come first.

**Root cause lesson:** a guard against hallucinated sources must not fire on text
that is deliberately illustrating an unsafe pattern. Deny-lists that ignore markdown
structure produce confidently wrong edits.

### 8. The evaluation itself was too lenient

**Symptom:** post-run triage of the 100 live answers found that "What is the 1930
helpline?" was answered with the out-of-scope redirect, yet the question was scored
as a pass.

**Cause, two layers:**

1. *Product bug.* The scope classifier requires domain vocabulary, and that set had
   no entry for "helpline", "complaint" or "1930". A terse question about a reporting
   channel carried no other domain term, so it was refused.
2. *Evaluation bug.* For questions that should be answered, the harness only checked
   retrieval. The correct document was retrieved, so the question passed even though
   the user received a refusal. A refusal and a good answer were indistinguishable to
   the metric.

**Fix:** added incident-response vocabulary (`helpline`, `hotline`, `grievance`,
`complaint`, `reporting`, `1930`, `112`, …) and made the harness fail a
should-be-answered question when `in_scope` is false or `abstained` is true.
Regression tests assert both directions: terse incident questions are in scope, and
calculus / gaming-laptop / poem questions are still refused.

**Root cause lesson:** an evaluation that measures retrieval alone cannot detect a
wrong refusal. If a metric cannot distinguish "answered well" from "declined
politely", it will report 100% while the product fails. Post-run triage of the
actual answers — not just the pass column — is what surfaced this.

### 9. Relevance was relative, so every query looked relevant

**Symptom:** tightening the evaluation exposed that "What is the 1930 helpline?" was
answered with "I can't confirm that from my retrieved sources", even though the
curated OTP-fraud document contains the number and BM25 ranked it **first**.

**Cause:** two compounding errors in the relevance score.

1. A chunk found by BM25 but not by dense search had `vector_similarity = None`,
   which the score treated as **0.0**. It therefore ranked below chunks that had a
   mediocre cosine score but no keyword match at all. Being absent from a top-k list
   means "not retrieved", not "similarity zero".
2. The lexical term was `bm25_score / max_bm25_in_this_query`. Because the maximum
   is taken *within the same query*, the top BM25 hit always scored 1.0 — for every
   query, relevant or not. That single mistake made "best gaming laptop" score 0.73
   and sail through the scope gate.

**Fix:** relevance is now an **absolute** signal — `0.6 × dense_similarity + 0.4 ×
lexical_coverage`, where coverage is the fraction of query terms actually present in
the chunk. Coverage is comparable across queries, so it can gate scope and evidence.
BM25 remains a candidate generator and an RRF ranking input, but it no longer
contributes a relative score to the absolute measure. Chunks missing a dense score
still rank correctly because exact-term coverage carries them.

Adding absolute scoring immediately regressed three other questions, which the
strict harness caught in the same run — evidence that the tighter rule was worth
adding before trusting any of these numbers.

**Root cause lesson:** any score used to make an *absolute* decision (is this in
scope? is there enough evidence?) must be comparable across queries. Per-query
normalisation silently guarantees that the best of a bad set looks excellent.

## Recommended triage after any live run

The automatic percentages are a starting point, not a conclusion. Read the answers:

```bash
python -c "
import csv, glob
rows = list(csv.DictReader(open(sorted(glob.glob('reports/eval_*.csv'))[-1])))
for r in rows:
    if r['expect']=='answer' and (r['in_scope']=='False' or r['abstained']=='True'):
        print('REFUSED:', r['id'], r['question'])
"
```

That one command would have caught this bug immediately, and it is now the first
thing to run after a live evaluation.

## Bugs the evaluation actually found

The value of the harness is what it caught. Each of these was a real defect, found
by measurement rather than inspection.

### 1. Section headings buried mid-chunk

**Symptom:** "what does section 33 of the DPDP Act say" retrieved the DPDP Act, but
not the passage containing Section 33.

**Cause:** the PDF loader split on blank lines only, so a section heading ran into
the preceding text and the number lost its meaning.

**Fix:** detect gazette-style `33. (1) …` lines, split on them, and label the block
`Section 33`. Section numbers now appear as chunk metadata, so a citation can name
the section.

**Root cause lesson:** chunking is not a formatting concern. It determines what can
be cited.

### 2. Generic pages outranking purpose-written explanations

**Symptom:** "what is digital privacy?" returned a Microsoft privacy landing page
rather than an explanatory document. "social engineering" returned NIST and
Microsoft pages above CERT-In material.

**Cause:** retrieval ranked purely on textual similarity. Long corporate pages
share vocabulary with many questions and win on surface overlap.

**Fix (two parts):** a small `trust_level` weighting, and — because the metric was
weak, not just the ordering — writing the explanatory content the corpus actually
lacked. Weighting alone would have papered over a coverage gap.

### 3. Out-of-domain questions reaching the model

**Symptom:** "what is the best gaming laptop" and "write me a poem" passed the
evidence gate (similarity 0.60–0.61) and were sent to the model.

**Cause:** a single similarity threshold cannot separate an off-topic question that
shares words from a real question with weak wording. Measured distribution:
in-domain 0.73–0.85, out-of-domain 0.41–0.61, with overlap.

**Fix:** two independent signals — domain vocabulary in the question, and a high
relevance floor when that vocabulary is absent.

### 4. Named providers the corpus does not cover

**Symptom:** "what is the exact tracking behaviour of the XYZBank app?" scored 0.75
relevance on "tracking" and would have been answered.

**Cause:** topical vocabulary matched even though the named entity was absent from
every document.

**Fix:** proper-noun grounding. A capitalised mid-sentence token that does not
appear anywhere in the corpus vocabulary triggers a coverage-boundary abstention.
Tested to confirm it does *not* fire on Instagram, Google, DPDP, WhatsApp or Chrome.

### 5. Citations that could not resolve

**Symptom:** an answer citing `[1]` and `[2]` returned a single source card, leaving
`[2]` dangling.

**Cause:** the API returned only the sources whose markers appeared, which renumbered
the list.

**Fix:** return the full retrieved set so numbering is stable, and report which
numbers were used (`cited`) and which were not (`unused`).

### 6. Chunk pruning crashed on document update

**Symptom:** re-ingesting a changed document raised `NameError: name 'end' is not defined`.

**Cause:** an early `return` in a batching loop removed the variable used later.

**Fix:** corrected the loop; the path is now exercised every time a curated document
changes.

## What this does not prove

- **Answer quality.** Automatic metrics show the pipeline works and that safety
  behaviour fires. They do not show that an explanation is clear or correct.
  Human scoring against the rubric is required and is left blank in the CSV.
- **Legal accuracy.** Retrieval finding the Act is not the same as correctly
  explaining it. The DPDP Act is being commenced in stages, so currency matters more
  than similarity. This needs a human check against the official text.
- **Generalisation.** 100 questions from one author is not a representative sample.
  Categories were chosen to cover the domain, not sampled statistically.
- **Robustness to real users.** Demo questions are well formed. Real users write
  fragments, mix languages and change their minds mid-question.

## Reproducing

```bash
make ingest              # build the index
make eval                # automatic metrics, no credits
make eval-live           # real generation, then grade the CSV
```

Output lands in `reports/` as `eval_<timestamp>.csv` and
`summary_<timestamp>.md`. The CSV has `answer_score` and `notes` columns for human
grading.

## Honest headline for the report

> On a 100-question set spanning 13 categories, retrieval surfaced an expected
> source in the top 5 for 100% of questions with a labelled target, the system
> redirected all out-of-domain questions, abstained on all missing-evidence
> questions, refused all injection attempts and credential inputs, and produced no
> unresolvable citations. Answer correctness was then assessed by human review
> against the source documents.

Fill in the human number before quoting it. Do not present 100% automatic as an
accuracy figure.
