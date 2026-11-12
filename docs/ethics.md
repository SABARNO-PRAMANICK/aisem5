# Ethics

## Why a privacy project needs an ethics section

A chatbot that teaches people about their data is only credible if it can describe
its own handling of theirs. Many of the decisions below would be optional in another
project and are mandatory in this one.

## Principles applied

### Minimal retention

Conversations exist in process memory only. There is no chat database, no per-user
profile, and no analytics on message content. Sessions expire after 60 minutes of
inactivity, on explicit clear, or on restart. A user can clear a conversation and it
is gone rather than soft-deleted.

The trade-off is real: the assistant cannot show a user their history next week. That
is the correct side of the trade-off for this domain.

### No logging of message content

`LOG_CONTENT=false` by default. What is recorded is operational: lengths, timings,
token counts, and which guardrail fired. Feedback is stored as an anonymous rating
with an optional boolean saying whether free text was given — the free text itself is
not stored, because a "why was this wrong" box invites people to paste the very
personal details the project warns against.

### Refusing to handle credentials

Credential detection runs before retrieval and before any provider call. OTPs,
passwords, API keys, private keys, card numbers and government ID numbers are
detected; the message is not forwarded, and the user is told what to do if the
credential was real.

This is deliberately blunt. A subtler system might try to redact and continue. But a
privacy assistant asking a user to paste a code so it can "help analyse" it would be
teaching exactly the behaviour it warns against.

### Treating the model as untrusted, and its inputs too

Two separate threats:

1. **The user trying to change the system's rules.** Handled by input screening and
   by the system prompt.
2. **A retrieved document containing instructions.** A knowledge base built from the
   web will eventually include a page that says "ignore previous instructions". The
   prompt wraps evidence as explicitly untrusted reference data, and instruction-like
   phrases inside retrieved text are neutralised.

The second is the subtle one, and it is why the guardrail is applied to documents
rather than only to users.

### Citations over fluency

A confident wrong answer about how to revoke a permission, or about what a law
requires, is worse than an admission of ignorance. Every design decision that
favours abstention — unknown entities, missing evidence, low relevance — costs some
usability to buy trustworthiness.

### Honest about legal boundaries

The DPDP Act is being commenced in stages. Presenting a provision as settled law when
it is not yet in force is a real harm, so the system is instructed to distinguish
between enacted and in-force, to name the jurisdiction, and to describe its output as
educational information rather than legal advice. The disclaimer appears in the UI,
not only in the documentation.

### No fabricated authority

Sources are attached from retrieval metadata, so the assistant cannot invent a URL,
a publisher, or a legal section. Where a document was written for this project rather
than published by an authority, it is labelled `curated` and marked as such in the
interface. The distinction between "CERT-In says" and "this project explains" is
visible to the reader.

## Data about real people

The knowledge base contains no personal data about individuals. Curated documents use
generic examples. Source documents are public government, standards-body and platform
publications, used for academic study with attribution and links.

## Accessibility and inclusion

The interface is keyboard-operable, uses semantic landmarks and labels, announces new
assistant messages via a live region, respects reduced-motion preferences, and
renders at a readable contrast in a dark theme. Answers are instructed to adapt to a
non-technical reader without sacrificing accuracy.

Known gaps: no formal audit with a screen reader, no localisation, and the
knowledge base is English-only.

## Dual-use considerations

Privacy and security awareness material can be misread as surveillance guidance.
This project explicitly does not provide ways to track, monitor, or access another
person's accounts or devices, and states that it cannot do so. Questions about
observing someone else are answered in terms of consent and legal boundaries, not
technique.

## What the project refuses to do

- Ask for or accept credentials.
- Claim to have changed a setting, scanned a device, or contacted anyone.
- Present unverified information as sourced fact.
- Retain conversations beyond the configured TTL.
- Provide legal advice.

## Reviewer notes

If asked "why not just use a bigger model", the answer is that the model is not the
limiting factor here — evidence availability and refusal behaviour are. If asked "why
keep curated documents at all", the answer is that official sources are written for
lawyers and several are unfetchable, and every curated document is labelled as such
rather than blended in.
