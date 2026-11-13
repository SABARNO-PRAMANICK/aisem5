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
Retrieval p50/p95   ~140 ms / ~200 ms
Generation p50/p95  7.3 s / 10.8 s
```

Every category at 100%. These figures are after the fixes in items 7–13 below;
earlier runs reported dropped citations, wrongly-refused questions, and truncated
answers.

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

### 10. Statutory sections were truncated at page breaks

**Symptom:** asked what Section 33 says, the system answered honestly that it only
had a fragment: the text stopped at "it may, after giving the …".

**Cause:** the PDF loader labelled sections per page. Section 33 begins near the
bottom of page 16 and finishes on page 17, where the continuation lines have no
heading. Page 17's text therefore became an untitled block, and the section was
cited from half a sentence.

**Fix (three parts):**

1. **Carry the section label across pages**, so continuation text inherits the
   section it belongs to.
2. **Group chunks by section rather than by (section, page)** when a section exists,
   so a statutory section is never split by a page boundary. Documents without
   sections still group by page, so ordinary citations stay page-accurate.
3. **Drop gazette marginalia and running headers.** The page sets body text at ~10 pt
   and side notes at ~8 pt; plain extraction interleaves them, producing
   "it may, after giving the Orders passed by Appellate Tribunal to be executable as
   decree." Filtering spans below 9 pt, plus the repeated "GAZETTE OF INDIA" header
   lines, restored readable statutory text.

Section 33 now reads correctly from subsection (1) through the penalty factors.

**Follow-on gap:** after that fix the section text was correct but still not
*retrieved* — dense similarity for statutory prose is weak, so the repaired chunk
ranked below a general "penalties" summary and the model again reported that the
text was unavailable. Retrieval now parses an explicit reference ("section 33",
"s. 33") and promotes the matching chunk, fetching it directly by metadata when it
never became a candidate. Tested against Section 8 and Section 16 as well.

**Root cause lesson:** fixing the data does not fix retrieval. A correct chunk that
cannot be found is indistinguishable from a missing one.

### 11. The fabricated-source guard stripped a correctly quoted URL

**Symptom:** an answer about preserving evidence cited
`https://www.cybercrime.gov.in`, and it was replaced with "(see cited source)",
leaving the reader without the portal link.

**Cause:** the guard allowed only URLs present in the *source metadata* — the
`url` field of the retrieved documents. That URL appears inside the body of the
CERT-In handbook, not as its metadata, so a grounded, correct citation was removed.

**Fix:** a URL is now accepted if it matches retrieved source metadata **or** appears
in the retrieved evidence text. The guard still removes genuinely invented links.

**Root cause lesson:** "not in my metadata" is not the same as "invented". A guard
that only checks one representation will delete true positives, and users notice a
mangled answer more than they notice a plausible fabricated link.

### 12. A test label was written from a document title, not its content

**Symptom:** after the retrieval changes, "how do I block third-party cookies in
Chrome?" failed against its expected source `chrome-privacy-settings`.

**Cause:** the expectation had been set from the document's *title*. Reading the
chunks showed the page is about Chrome connection **error messages**
("Your connection is not private", "Connect to network") and contains no cookie
settings at all. The label was wrong, not the retrieval.

**Fix:** the expectation now names `curated-cookies-and-trackers`, `mdn-cookies` and
`chrome-incognito-help`, which do answer the question.

**Root cause lesson:** a test fixture is an assertion about the world and must be
verified against content. Labelling by title is how a suite starts rewarding the
wrong behaviour.

### 13. Follow-up questions were refused as out of scope

**Symptom:** found while rehearsing the demo. Asking "Does the DPDP Act give me the
right to delete my data?" and then "How do I actually ask for that?" produced the
out-of-scope redirect on the second turn.

**Cause:** scope is decided from the message's own vocabulary, and the follow-up
contains no privacy terms at all — no "data", no "DPDP". Judged in isolation it looks
off-topic. The smoke test only asserted the answer was *non-empty*, and a refusal is
non-empty, so the check passed.

**Fix:** detect a genuine anaphoric follow-up (short, and referring back: "that",
"it", "what about", "and on"), then expand the retrieval query with the previous turn
and treat the conversation as establishing scope. A new-task veto prevents the
opposite error — "write me a poem about this" contains an anaphor but is not a
follow-up. Two regression tests assert both directions, plus an end-to-end check that
an off-topic message is still refused mid-session.

**Root cause lesson:** a smoke test that accepts any non-empty response cannot tell an
answer from a refusal. Assert on the property you care about, not on presence.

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

### Answer quality (assistant first pass)

Automatic metrics cannot judge whether an explanation is clear or correct. A
structured first pass was recorded with `scripts/apply_review.py`:

```
Reviewed            100/100
Mean                4.81 / 5
Median              5.0 / 5
Distribution        5: 84 · 4: 13 · 3: 3 · 2: 0 · 1: 0
Weakest categories  platform 4.40 · permissions 4.50 · concepts 4.75
```

> **This is a first pass written by the assistant, not human verification.** It
> exists so a reviewer confirms or overrides 13 specific rows instead of starting
> from 100 blank ones. Before quoting any accuracy figure, re-score the lowest rows
> yourself and state in the report who reviewed the answers.

The three 3s are the ones worth a person's attention:

- **q007** — honest that the statutory definition was missing, but the Act does
  define "personal data breach" in Section 2. The chunk ranks seventh against a
  five-chunk budget.
- **q020, q021** — both open by declining to give steps, then explain the principle.
  The disclaimer is correct but arrives before the answer, which reads worse than the
  content deserves.

Thirteen 4s are almost all the same pattern: a correct, cited answer that cannot give
platform-specific menu paths because the corpus holds policy documents rather than
app walkthroughs.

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
