# Goal · Evidence-grounded terminal GraphRAG

A local operator should be able to ask arbitrary natural-language questions
about the authorized text corpus, inspect the most relevant passages, and
receive an answer only to the extent that the sources support it. Build and
evaluate this in the terminal. No frontend work is required.

## What counts as progress

- Each factual claim must be traceable to a permitted quotation in one
  active edition. Preserve the revision, original file digest, evidence ID,
  physical page and printed label when known, or Markdown line, plus the
  exact normalized span. Reopen every cited source before answering.
- Filter access and release scope before ranking or traversal. Never use a
  neighboring passage, another release or a model's guess to fill a gap.
  Abstain explicitly on insufficient, conflicting, revoked or stale evidence.
- Measure passage retrieval, complete supporting paths, answer correctness
  and abstention separately. Compare against the same lexical and vector
  retrieval without graph expansion. Use fresh questions to measure change.

## Current evidence

[Terminal v1.3](specs/nlq-v1.3.md) accepts free-form English questions.
It combines local E5 and PostgreSQL full-text search, follows one supported
glossary relation and can return one exact line. `--passages` exposes ranked
excerpts independently. Only two synthetic Mica editions and a note are tested.

On the first independent set, the graph supplied both missing support paths.
The conservative selector still answered just 2 of 11 supported questions,
with 4 correct abstentions on 4 negatives. Broader question understanding
remains open. See the [measurements](specs/run-nlq-v1.3.md#measured-results)
and [next steps](tasks/plan.md).

## Boundaries

Keep text processing and inference local. PostgreSQL with pgvector is the
only backend. Keep the public repository synthetic. Real corpus onboarding,
production identity, shared multi-scope hosting and deployment are deferred.
The older browser experiment and fixed-question model gates are historical
references. They do not define success for the terminal application.
